#!/usr/bin/env python3
# acu_fields.py v1: windowed field statistics and the body view from a multi-step .case.
#
#   python acu_fields.py <ens_all>/<name>.1.case <case_dir> [--first 51] [--last 300] [--window 50]
#   python acu_fields.py <name>.1.case <case_dir> --first N --last N --window 1   (converged: last step,
#   statistic instantaneous, window_iterations 1, as in capsule_cube_re0100; the -ts L .case will do)
#
# The .case comes from acuTrans -dir ../ACUSIM.DIR -pb <name> -to ensight -ensopt gold -out -outv velocity,pressure -ts A
# (run in a separate folder, so that the last-step .case used by acu_plane.py is kept).
# Reads card.json from <case_dir> and writes in <case_dir>/pkg:
#   fields.json            blocks pressure, wake, probes and plane_extremes of summary.json, windows_note and the view
#   views/view_cp_body.png cp on the cube at the last step, camera of capsule_cube_re0300, fixed colour bar
# Definitions follow the reports of capsule_cube_re0300 (setup.txt), on the AcuSolve nodes:
#   cp_stagnation  highest cp on the nodes of the six faces, window_max
#   cp_min         lowest cp on the nodes of the six faces, window_min
#   cp_base        area-weighted mean of cp on the rear face (x = +D/2), iteration_mean
#   x_reattach_D   largest x of the u/U = 0 iso-surface behind the cube; recirculation_length_D = x_reattach_D - 0.5
#   probes         u/U at (2, 0, 0) D
#   plane_extremes [min, max] of cp and u/U on the full cut of each station of the card, window_min_max
# Nondimensional: x/L, u/U, cp = (p - pref)/(rho U^2/2). Read with VTK (EnSight Gold from acuTrans).
import argparse
import io
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from acu_plane import PAPER, INK, GREY, RULE, W, DPI, text_chunks, cut_plane, probe  # noqa: E402

TOL = 1e-6
H = 0.5  # half side of the cube, in D
# camera and colour bar of view_cp_body.png in capsule_cube_re0300 (render.json of its package)
CAMERA = {"focal_point": [0.07, 0.099, -0.008], "position": [37.781, -25.043, 20.107],
          "view_up": [0.0, 0.0, 1.0], "parallel_scale": 0.988, "projection": 1}
VRANGE = [-2.8, 1.1]
FACES = ["cube_xminus", "cube_xplus", "cube_yminus", "cube_yplus", "cube_zminus", "cube_zplus"]
PROBE = ("LLM_u_over_U_axis_x2D", (2.0, 0.0, 0.0))


# ------------------------------------------------------------------ .case
def case_steps(case):
    """(filename numbers, time values) of the .case, in order."""
    txt = open(case, encoding="latin-1").read()

    def values_of(key):
        m = re.search(key + r"\s*:\s*([-+\deE.\s]+?)(?=\n\S|\Z)", txt + "\n")
        return m.group(1).split() if m else []
    nums = [int(v) for v in values_of("filename numbers")]
    times = [float(v) for v in values_of("time values")]
    if not nums and not times:
        return [], []  # single-step .case (acuTrans -ts L): no time set
    if len(nums) != len(times):
        raise SystemExit("cannot read filename numbers and time values in the .case")
    return nums, times


# ------------------------------------------------------------------ geometry of the cube (numpy, no VTK)
def cube_nodes(xyz):
    """Indices of the nodes on the faces of the cube (the solid is not meshed)."""
    import numpy as np
    return np.where(np.max(np.abs(xyz), axis=1) <= H + TOL)[0]


def cube_faces(xyz, idx):
    """Per face: (name, normal, global indices, local triangles), Delaunay in the plane of the face."""
    import numpy as np
    import matplotlib.tri as mtri
    out = []
    for k, name in enumerate(FACES):
        axis, sign = k // 2, (-1.0 if k % 2 == 0 else 1.0)
        sel = idx[np.abs(xyz[idx, axis] - sign * H) <= TOL]
        if len(sel) < 3:
            raise SystemExit("face %s: %d nodes" % (name, len(sel)))
        a, b = [i for i in range(3) if i != axis]
        tri = mtri.Triangulation(xyz[sel, a], xyz[sel, b]).triangles
        n = [0.0, 0.0, 0.0]
        n[axis] = sign
        out.append((name, np.array(n), sel, tri))
    return out


def area_mean(xyz, val, face):
    """Area-weighted mean of val over the face (piecewise linear on triangles)."""
    import numpy as np
    _, n, sel, tri = face
    p = xyz[sel]
    a = 0.5 * np.linalg.norm(np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]]), axis=1)
    v = val[sel][tri].mean(axis=1)
    return float((a * v).sum() / a.sum()), float(a.sum())


# ------------------------------------------------------------------ statistics
def sd(v):
    if len(v) < 2:
        return 0.0
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def window_stats(name, v, stat, span, nwin):
    if span == 1:
        d = {name: v[-1]}
        if stat == "iteration_mean":
            d[name + "_sd"] = 0.0
        stat = "instantaneous"
    elif stat == "iteration_mean":
        d = {name: sum(v) / len(v), name + "_sd": sd(v)}
    elif stat == "window_min":
        d = {name: min(v)}
    else:
        d = {name: max(v)}
    d.update({name + "_window_iterations": span, name + "_n_windows": nwin, name + "_statistic": stat})
    return d


# ------------------------------------------------------------------ view
def camera_basis(cam):
    import numpy as np
    P, F, V = (np.array(cam[k], float) for k in ("position", "focal_point", "view_up"))
    d = (F - P) / np.linalg.norm(F - P)
    up = V - V.dot(d) * d
    up /= np.linalg.norm(up)
    right = np.cross(d, up)
    return P, F, d, up, right


def render_view(png, xyz, cp, faces, cam, vrange, t1, t2):
    """cp on the visible faces, parallel projection of the camera; style of acu_plane (paper, fixed bar)."""
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as mtri
    import matplotlib.ticker as tk
    from matplotlib import font_manager
    avail = {f.name for f in font_manager.fontManager.ttflist}
    font = next((n for n in ("Segoe UI", "Inter", "Source Sans 3", "DejaVu Sans") if n in avail), "sans-serif")
    plt.rcParams.update({"font.family": font, "axes.unicode_minus": False, "text.color": INK})
    P, F, d, up, right = camera_basis(cam)
    visible = [c for c in faces if c[1].dot(P - F) > 0]
    ps = float(cam["parallel_scale"])
    fx, fy = F.dot(right), F.dot(up)
    fw, fh = 800.0, 800.0 / 1.4
    window = (fx - 1.4 * ps, fx + 1.4 * ps, fy - ps, fy + ps)
    top, bot = 118.0, 62.0
    Hpx = int(round(top + fh + bot))
    fig = plt.figure(figsize=(W / DPI, Hpx / DPI), dpi=DPI, facecolor=PAPER)
    fig.text(46 / W, 1 - 38 / Hpx, t1, fontsize=15, fontweight="semibold", color=INK, va="center")
    fig.text(46 / W, 1 - 68 / Hpx, t2, fontsize=10.5, color=GREY, va="center")
    fig.add_artist(plt.Line2D([46 / W, 1 - 46 / W], [1 - 92 / Hpx] * 2, color=RULE, lw=0.8))
    ax = fig.add_axes([78.0 / W, bot / Hpx, fw / W, fh / Hpx], facecolor=PAPER)
    m = None
    for name, n, sel, tri in visible:
        p = xyz[sel]
        m = ax.tripcolor(mtri.Triangulation(p.dot(right), p.dot(up), tri), cp[sel], shading="gouraud",
                         cmap="viridis", vmin=vrange[0], vmax=vrange[1], rasterized=True)
    # visible edges of the cube: those of each visible face
    corners = np.array([[sx, sy, sz] for sx in (-H, H) for sy in (-H, H) for sz in (-H, H)])
    for name, n, sel, tri in visible:
        axis = int(np.argmax(np.abs(n)))
        face = corners[np.abs(corners[:, axis] - n[axis] * H) <= TOL]
        for i in range(4):
            for j in range(i + 1, 4):
                if np.sum(np.abs(face[i] - face[j]) > TOL) == 1:
                    ax.plot([face[i].dot(right), face[j].dot(right)], [face[i].dot(up), face[j].dot(up)],
                            color=INK, lw=0.6, solid_capstyle="round")
    # axis triad
    o = np.array([window[0] + 0.25 * ps, window[2] + 0.25 * ps])
    for k, axis in enumerate("xyz"):
        e = np.zeros(3)
        e[k] = 1.0
        v = np.array([e.dot(right), e.dot(up)]) * 0.22 * ps
        ax.annotate("", xy=o + v, xytext=o, arrowprops=dict(arrowstyle="-|>", color=GREY, lw=0.8))
        ax.text(*(o + 1.3 * v), axis, color=GREY, fontsize=9, ha="center", va="center")
    ax.set_xlim(window[0], window[1])
    ax.set_ylim(window[2], window[3])
    ax.set_aspect("equal")
    ax.axis("off")
    pos = ax.get_position()
    cax = fig.add_axes([pos.x1 + 30 / W, pos.y0, 12 / W, pos.height])
    cb = fig.colorbar(m, cax=cax)
    cb.outline.set_visible(False)
    cb.set_ticks([t for t in tk.MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]).tick_values(*vrange)
                  if vrange[0] - 1e-9 <= t <= vrange[1] + 1e-9])
    cb.ax.yaxis.set_major_formatter(tk.FormatStrFormatter("%g"))
    cb.ax.tick_params(length=0, labelsize=9, pad=4, colors=GREY)
    cax.set_title("cp", fontsize=10, color=INK, pad=6, loc="left")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=DPI, facecolor=PAPER, metadata={"Software": None})
    plt.close(fig)
    tmp = png + ".tmp"
    with open(tmp, "wb") as f:
        f.write(buf.getvalue())
    os.replace(tmp, png)
    return [v[0] for v in visible], Hpx


# ------------------------------------------------------------------ VTK
def open_case(case):
    import vtk
    r = vtk.vtkGenericEnSightReader()
    r.SetCaseFileName(case)
    r.ReadAllVariablesOn()
    r.UpdateInformation()
    return r


def read_step(r, t, L, U, rho, pref):
    """Volume at time value t with u_over_U and cp as nodal arrays; returns (grid, xyz, u, cp)."""
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy, numpy_to_vtk
    if t is not None:
        r.SetTimeValue(t)
    r.Update()
    it = r.GetOutput().NewIterator()
    it.InitTraversal()
    vol = None
    while not it.IsDoneWithTraversal():
        ds = it.GetCurrentDataObject()
        if ds.GetNumberOfCells() > 0 and ds.GetCell(0).GetCellDimension() == 3:
            vol = ds
            break
        it.GoToNextItem()
    if vol is None:
        raise SystemExit("no volume block at t = %g" % t)
    g = vtk.vtkUnstructuredGrid()
    g.DeepCopy(vol)
    pd = g.GetPointData()
    vel = vtk_to_numpy(pd.GetArray("velocity")).reshape(-1, 3) / U
    cp = (vtk_to_numpy(pd.GetArray("pressure")) - pref) / (0.5 * rho * U * U)
    xyz = vtk_to_numpy(g.GetPoints().GetData()).reshape(-1, 3) / L
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(xyz.copy(), deep=1))
    g.SetPoints(pts)
    for name, arr in (("u_over_U", vel[:, 0]), ("cp", cp)):
        a = numpy_to_vtk(arr.copy(), deep=1)
        a.SetName(name)
        pd.AddArray(a)
    pd.SetActiveScalars("u_over_U")
    return g, xyz, vel[:, 0], cp


def x_reattach(g):
    """Largest x of the u/U = 0 iso-surface downstream of the rear face."""
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy
    c = vtk.vtkContourFilter()
    c.SetInputData(g)
    c.SetInputArrayToProcess(0, 0, 0, vtk.vtkDataObject.FIELD_ASSOCIATION_POINTS, "u_over_U")
    c.SetValue(0, 0.0)
    c.Update()
    o = c.GetOutput()
    if o.GetNumberOfPoints() == 0:
        return None
    x = vtk_to_numpy(o.GetPoints().GetData()).reshape(-1, 3)[:, 0]
    x = x[x > H + TOL]
    return float(x.max()) if len(x) else None


def cut_extremes(g, axis, value, fields):
    s = cut_plane(g, axis, value)
    if s.GetNumberOfPoints() == 0:
        raise SystemExit("plane %s = %g does not cut the mesh" % (axis, value))
    out = {}
    for c in fields:
        a = s.GetPointData().GetArray(c)
        lo, hi = a.GetRange()
        out[c] = (lo, hi)
    return out


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("case", help="multi-step .case (acuTrans -ts A)")
    ap.add_argument("case_dir", help="case folder, with card.json and pkg/")
    ap.add_argument("--first", type=int, default=51, help="first step of the span (the one of forces in acu_package)")
    ap.add_argument("--last", type=int, default=None, help="last step (default: the last of the .case)")
    ap.add_argument("--window", type=int, default=50)
    ap.add_argument("--lref", type=float, default=1.0)
    ap.add_argument("--uref", type=float, default=1.0)
    ap.add_argument("--rho", type=float, default=1.0)
    ap.add_argument("--pref", type=float, default=0.0)
    ap.add_argument("--regime", default=None, help="default: the regime of pkg/planes/render_planes.json")
    a = ap.parse_args(argv)

    card = json.load(open(os.path.join(a.case_dir, "card.json"), encoding="utf-8"))
    if a.regime is None:
        rp = os.path.join(a.case_dir, "pkg", "planes", "render_planes.json")
        a.regime = json.load(open(rp, encoding="utf-8")).get("regime") if os.path.exists(rp) else None
        if not a.regime:
            raise SystemExit("no regime in %s: pass --regime as given to acu_plane.py" % rp)
    alias = card["body"]["alias"]
    nums, times = case_steps(a.case)
    if not nums:
        if not a.last:
            raise SystemExit("single-step .case: pass --last with its step number")
        nums, times = [a.last], [None]
    last = a.last or nums[-1]
    span = last - a.first + 1
    if span % a.window:
        raise SystemExit("the span %d-%d is not a multiple of %d" % (a.first, last, a.window))
    nwin = span // a.window
    samples = [(n, t) for n, t in zip(nums, times) if a.first <= n <= last]
    windows_hit = {(n - a.first) // a.window for n, _ in samples}
    if len(windows_hit) != nwin:
        raise SystemExit("windows without a sample: %s" % sorted(windows_hit))
    stations = card.get("stations", [])
    r = open_case(a.case)

    series = {"cp_stagnation": [], "cp_min": [], "cp_base": [], "x_reattach_D": [], "probe": []}
    ext = {e["stem"]: {"cp": [math.inf, -math.inf], "u_over_U": [math.inf, -math.inf]} for e in stations}
    faces = None
    for n, t in samples:
        g, xyz, u, cp = read_step(r, t, a.lref, a.uref, a.rho, a.pref)
        if faces is None:
            idx = cube_nodes(xyz)
            faces = cube_faces(xyz, idx)
            rear_area = area_mean(xyz, cp, faces[1])[1]
        series["cp_stagnation"].append(float(cp[idx].max()))
        series["cp_min"].append(float(cp[idx].min()))
        series["cp_base"].append(area_mean(xyz, cp, faces[1])[0])
        xr = x_reattach(g)
        if xr is None:
            raise SystemExit("step %d: no reversed flow behind the cube" % n)
        series["x_reattach_D"].append(xr)
        v = probe(g, [PROBE[1]], ["u_over_U"])[0]
        if v is None:
            raise SystemExit("probe %s is outside the mesh" % (PROBE[1],))
        series["probe"].append(v[0])
        for e in stations:
            for c, (lo, hi) in cut_extremes(g, e["axis"], float(e["value"]), ["cp", "u_over_U"]).items():
                ext[e["stem"]][c][0] = min(ext[e["stem"]][c][0], lo)
                ext[e["stem"]][c][1] = max(ext[e["stem"]][c][1], hi)
        print("step %d: cp_stag %.4f cp_min %.4f cp_base %.4f x_reattach %.3f u(2D) %.4f"
              % (n, series["cp_stagnation"][-1], series["cp_min"][-1], series["cp_base"][-1], xr, v[0]))

    pressure = {}
    pressure.update(window_stats("cp_stagnation", series["cp_stagnation"], "window_max", span, nwin))
    pressure.update(window_stats("cp_base", series["cp_base"], "iteration_mean", span, nwin))
    pressure.update(window_stats("cp_min", series["cp_min"], "window_min", span, nwin))
    when = "at the last iteration" if span == 1 else "at any sampled iteration"
    pressure["note"] = ("cp_base is the area average of cp on the rear face (x = +D/2, area %.4f D^2); cp_stagnation "
                        "and cp_min are the highest and lowest nodal cp on the six cube faces %s." % (rear_area, when))
    rl = [x - H for x in series["x_reattach_D"]]
    wake = {}
    wake.update(window_stats("x_reattach_D", series["x_reattach_D"], "iteration_mean", span, nwin))
    wake.update(window_stats("recirculation_length_D", rl, "iteration_mean", span, nwin))
    wake["note"] = ("x_reattach_D is the largest x of the u/U = 0 iso-surface behind the cube (linear in the "
                    "hexahedra), %s." % ("at the last iteration of a converged run" if span == 1 else
                                         "at each sampled iteration; mean of instantaneous lengths, not the "
                                         "recirculation length of the time-averaged field"))
    pv = series["probe"]
    probes = {PROBE[0]: {"value": pv[-1] if span == 1 else sum(pv) / len(pv), "sd": 0.0 if span == 1 else sd(pv),
                         "window_iterations": span, "n_windows": nwin,
                         "statistic": "instantaneous" if span == 1 else "iteration_mean", "position_D": list(PROBE[1]),
                         "report": "acu_fields.py vtkProbeFilter at the position, nodal u/U"}}
    plane_extremes = {s: {c: [float(v[0]), float(v[1])] for c, v in d.items()} for s, d in ext.items()}
    plane_extremes.update({"statistic": "instantaneous" if span == 1 else "window_min_max", "window_iterations": span, "n_windows": nwin})
    sampled = [n for n, _ in samples]
    note = ("All statistics span iterations %d-%d in %d windows of %d; forces and mass are sampled at every "
            "iteration, pressure, wake, probes and plane_extremes at the %d nodal outputs of that span "
            "(iterations %d to %d, every %d)." % (a.first, last, nwin, a.window, len(sampled), sampled[0], sampled[-1],
                                                  sampled[1] - sampled[0] if len(sampled) > 1 else 0)) if span > 1 else None

    # body view at the last step
    os.makedirs(os.path.join(a.case_dir, "pkg", "views"), exist_ok=True)
    png = os.path.join(a.case_dir, "pkg", "views", "view_cp_body.png")
    formation = "instantaneous at iteration %d" % sampled[-1]
    t1 = "%s  |  cp on body  |  %g to %g" % (alias, VRANGE[0], VRANGE[1])
    t2 = "view from (+x, -y, +z), z up  |  %s  |  %s" % (a.regime, formation)
    faces_drawn, height = render_view(png, xyz, cp, faces, CAMERA, VRANGE, t1, t2)
    parts = ", ".join(FACES)
    view = {"card": {"file": "view_cp_body.png",
                     "question": "Where does the flow push and where does it pull on the body surface?",
                     "field": "cp", "parts": parts, "range": VRANGE, "camera": CAMERA, "source": "read"},
            "render": {"file": "views/view_cp_body.png", "scene": "view_cp_body", "field": "cp", "part": parts,
                       "camera": CAMERA, "renderer": "matplotlib tripcolor (gouraud), parallel projection",
                       "faces_drawn": faces_drawn,
                       "colorbar": {"range": VRANGE, "colormap": card["body"].get("colormap", "viridis")},
                       "title": t1 + " | " + t2, "size": [W, height], "background": PAPER}}
    out = {"written_by": "acu_fields.py v1", "case": os.path.basename(a.case), "span": [a.first, last],
           "samples": sampled, "pressure": pressure, "wake": wake, "probes": probes,
           "plane_extremes": plane_extremes, "windows_note": note, "view_formation": formation, "view": view}
    with open(os.path.join(a.case_dir, "pkg", "fields.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    print("fields.json: %d samples (%d-%d), %d windows | cp_base %.4f cp_stag %.4f cp_min %.4f | x_reattach %.3f "
          "| u(2D) %.4f" % (len(sampled), sampled[0], sampled[-1], nwin, pressure["cp_base"], pressure["cp_stagnation"],
                            pressure["cp_min"], wake["x_reattach_D"], probes[PROBE[0]]["value"]))
    print("view_cp_body.png: 1024x%d, faces %s, text chunks: %s" % (height, ", ".join(faces_drawn),
                                                                        text_chunks(png) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
