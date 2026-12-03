# acu_plane.py v1: the stations of a card.json -> planes/plane_<stem>_raw.csv + .png of the neutral package.
#
#   python acu_plane.py <name>.case <pkg> --card card.json [--solid x0 x1 y0 y1 z0 z1] [--formation "..."]
#
# For each station of the card (stem, axis, value, origin, grid, spacing, fields, image_field, range):
#   planes/plane_<stem>_raw.csv  regular grid of the station, full precision, nodes in the solid left out
#                                (geometric rule of SPEC 4.3); this is what tools/extract_capsule.py reads.
#   planes/plane_<stem>.png      1024 px, burned-in title, fixed colour bar, matplotlib viridis, no text chunks.
#   cut/plane_<stem>.csv         nodes of the exact cut through the mesh, not resampled, for diffs.
#   planes/render_planes.json    recipe of each PNG, for the render.json of the package.
# Nondimensional: x/L, u/U, cp = (p - pref)/(rho U^2/2). Read with VTK (EnSight Gold from acuTrans).
import argparse
import io
import json
import math
import os
import re

PAPER = "#F2EFE9"   # warm background, not pure white
INK = "#1E2329"   # main text
GREY = "#6B7280"    # secondary text, ticks
RULE = "#B9B3A8"   # rules
SOLID_FILL = "#A8A296"  # body: no fluid, flat colour
W, DPI = 1024, 100
TOL = 1e-6
LABEL = {"u_over_U": "u/U", "v_over_U": "v/U", "w_over_U": "w/U", "cp": "cp", "umag_over_U": "|u|/U"}
# plane normal -> (horizontal axis, vertical axis, viewed from); camera of the STAR-CCM+ reference
VIEW = {"x": (1, 2, "+x"), "y": (0, 2, "-y"), "z": (0, 1, "+z")}


def station_grid(st):
    """Nodes (x, y, z) of the station, row by row (vertical slow, horizontal fast)."""
    ie = "xyz".index(st["axis"])
    ih, iv, _ = VIEW[st["axis"]]
    (o1, o2), (n1, n2), h = st["origin"], st["grid"], float(st["spacing"])
    pts = []
    for j in range(int(n2)):
        for i in range(int(n1)):
            c = [0.0, 0.0, 0.0]
            c[ie] = float(st["value"])
            c[ih] = round(o1 + i * h, 9)
            c[iv] = round(o2 + j * h, 9)
            pts.append(tuple(c))
    return pts


def in_solid(p, box):
    """Inside the solid or on its surface within TOL (SPEC 4.3)."""
    return box is not None and all(box[2 * k] - TOL <= p[k] <= box[2 * k + 1] + TOL for k in range(3))


def num(v):
    s = "%.10g" % v
    return "0" if s == "-0" else s


def write_raw(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("x_D,y_D,z_D," + ",".join(fields) + "\n")
        for p, vals in rows:
            f.write(",".join(num(c) for c in p) + "," + ",".join(repr(float(v)) for v in vals) + "\n")


def render(png, x, y, tri, val, vrange, field, t1, t2, xlabel, ylabel, window, body_box):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as mtri
    import matplotlib.ticker as tk
    import matplotlib.patches
    from matplotlib import font_manager
    avail = {f.name for f in font_manager.fontManager.ttflist}
    font = next((n for n in ("Segoe UI", "Inter", "Source Sans 3", "DejaVu Sans") if n in avail), "sans-serif")
    plt.rcParams.update({"font.family": font, "axes.unicode_minus": False, "text.color": INK,
                         "axes.labelcolor": GREY, "xtick.color": GREY, "ytick.color": GREY})
    x0, x1, y0, y1 = window
    asp = (y1 - y0) / (x1 - x0)
    fw = 800.0                      # px of the field area
    fh = fw * asp
    if fh > 600.0:
        fh = 600.0
        fw = fh / asp
    top, bot = 118.0, 62.0
    H = int(round(top + fh + bot))
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=PAPER)
    fig.text(46 / W, 1 - 38 / H, t1, fontsize=15, fontweight="semibold", color=INK, va="center")
    fig.text(46 / W, 1 - 68 / H, t2, fontsize=10.5, color=GREY, va="center")
    fig.add_artist(plt.Line2D([46 / W, 1 - 46 / W], [1 - 92 / H] * 2, color=RULE, lw=0.8))
    left = 78.0 + (800.0 - fw) / 2
    ax = fig.add_axes([left / W, bot / H, fw / W, fh / H], facecolor=PAPER)
    m = ax.tripcolor(mtri.Triangulation(x, y, tri), val, shading="gouraud", cmap="viridis",
                     vmin=vrange[0], vmax=vrange[1], rasterized=True)
    if body_box:
        bx0, bx1, by0, by1 = body_box
        ax.add_patch(matplotlib.patches.Rectangle((bx0, by0), bx1 - bx0, by1 - by0, facecolor=SOLID_FILL,
                                                  edgecolor="none", zorder=3))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    for s in ax.spines.values():
        s.set_color(INK)
        s.set_linewidth(0.6)
    ax.tick_params(length=3, width=0.6, labelsize=9, direction="out", pad=3)
    for a in (ax.xaxis, ax.yaxis):
        a.set_major_locator(tk.MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]))
        a.set_major_formatter(tk.FormatStrFormatter("%g"))
    ax.set_xlabel(xlabel, fontsize=9.5, labelpad=4)
    ax.set_ylabel(ylabel, fontsize=9.5, labelpad=4)
    pos = ax.get_position()
    cax = fig.add_axes([pos.x1 + 30 / W, pos.y0, 12 / W, pos.height])
    cb = fig.colorbar(m, cax=cax)
    cb.outline.set_visible(False)
    cb.set_ticks([t for t in tk.MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]).tick_values(*vrange)
                  if vrange[0] - 1e-9 <= t <= vrange[1] + 1e-9])
    cb.ax.yaxis.set_major_formatter(tk.FormatStrFormatter("%g"))
    cb.ax.tick_params(length=0, labelsize=9, pad=4)
    cax.set_title(field, fontsize=10, color=INK, pad=6, loc="left")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=DPI, facecolor=PAPER, metadata={"Software": None})
    plt.close(fig)
    tmp = png + ".tmp"
    with open(tmp, "wb") as f:
        f.write(buf.getvalue())
    os.replace(tmp, png)
    return H


def text_chunks(png):
    with open(png, "rb") as f:
        data = f.read()
    out, k = [], 8
    while k < len(data):
        ln = int.from_bytes(data[k:k + 4], "big")
        out.append(data[k + 4:k + 8].decode("latin-1"))
        k += 12 + ln
    return [c for c in out if c in ("tEXt", "zTXt", "iTXt")]


def last_step(case):
    """Last step of the .case: 'filename numbers' (acuTrans) or start number + (steps - 1) * increment."""
    txt = open(case, encoding="latin-1").read()
    m = re.search(r"filename numbers\s*:\s*([\d\s]+)", txt)
    if m and m.group(1).split():
        return int(m.group(1).split()[-1])
    g = {k: re.search(k + r"\s*:\s*(\d+)", txt) for k in ("number of steps", "filename start number",
                                                          "filename increment")}
    if not all(g.values()):
        return None
    n, s0, inc = (int(g[k].group(1)) for k in ("number of steps", "filename start number", "filename increment"))
    return s0 + (n - 1) * inc


# ------------------------------------------------------------------ VTK
def read_volume(case, block, L, U, rho, pref):
    import vtk
    r = vtk.vtkGenericEnSightReader()
    r.SetCaseFileName(case)
    r.ReadAllVariablesOn()
    r.Update()
    it = r.GetOutput().NewIterator()
    it.InitTraversal()
    vol, names = None, []
    while not it.IsDoneWithTraversal():
        nm = it.GetCurrentMetaData().Get(vtk.vtkCompositeDataSet.NAME()) or ""
        ds = it.GetCurrentDataObject()
        names.append(nm)
        is_3d = ds.GetNumberOfCells() > 0 and ds.GetCell(0).GetCellDimension() == 3
        if (block and nm == block) or (not block and is_3d and vol is None):
            vol = ds
        it.GoToNextItem()
    if vol is None:
        raise SystemExit("no volume block; blocks: %s" % ", ".join(names))
    src = vtk.vtkUnstructuredGrid()
    src.DeepCopy(vol)
    pd = src.GetPointData()
    vel, p = pd.GetArray("velocity"), pd.GetArray("pressure")
    if vel is None or p is None:
        raise SystemExit("velocity or pressure missing in the block")
    q = 0.5 * rho * U * U
    arrs = {}
    for name in ("u_over_U", "v_over_U", "w_over_U", "umag_over_U", "cp"):
        a = vtk.vtkDoubleArray()
        a.SetName(name)
        a.SetNumberOfTuples(src.GetNumberOfPoints())
        pd.AddArray(a)
        arrs[name] = a
    pts = vtk.vtkPoints()
    for i in range(src.GetNumberOfPoints()):
        u, v, w = (c / U for c in vel.GetTuple3(i))
        arrs["u_over_U"].SetValue(i, u)
        arrs["v_over_U"].SetValue(i, v)
        arrs["w_over_U"].SetValue(i, w)
        arrs["umag_over_U"].SetValue(i, math.sqrt(u * u + v * v + w * w))
        arrs["cp"].SetValue(i, (p.GetValue(i) - pref) / q)
        pts.InsertNextPoint(*(c / L for c in src.GetPoint(i)))
    src.SetPoints(pts)
    return src, names


def probe(src, nodes, fields):
    import vtk
    poly = vtk.vtkPolyData()
    gp = vtk.vtkPoints()
    for c in nodes:
        gp.InsertNextPoint(c)
    poly.SetPoints(gp)
    pr = vtk.vtkProbeFilter()
    pr.SetInputData(poly)
    pr.SetSourceData(src)
    pr.SetTolerance(TOL)
    pr.Update()
    g = pr.GetOutput()
    mask = g.GetPointData().GetArray("vtkValidPointMask")
    out = []
    for k in range(len(nodes)):
        if mask.GetValue(k):
            out.append([g.GetPointData().GetArray(c).GetValue(k) + 0.0 for c in fields])
        else:
            out.append(None)
    return out


def cut_plane(src, axis, value):
    import vtk
    n, o = [0, 0, 0], [0.0, 0.0, 0.0]
    n["xyz".index(axis)] = 1
    o["xyz".index(axis)] = value
    pl = vtk.vtkPlane()
    pl.SetOrigin(o)
    pl.SetNormal(n)
    cut = vtk.vtkCutter()
    cut.SetInputData(src)
    cut.SetCutFunction(pl)
    tf = vtk.vtkTriangleFilter()
    tf.SetInputConnection(cut.GetOutputPort())
    tf.Update()
    return tf.GetOutput()


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("pkg", help="folder of the neutral package")
    ap.add_argument("--card", required=True)
    ap.add_argument("--solid", type=float, nargs=6, metavar=("x0", "x1", "y0", "y1", "z0", "z1"),
                    help="box of the body in units of L, for the geometric rule of 4.3 and the drawing")
    ap.add_argument("--block", default=None, help="EnSight part of the volume (default: the first 3D one)")
    ap.add_argument("--lref", type=float, default=1.0)
    ap.add_argument("--uref", type=float, default=1.0)
    ap.add_argument("--rho", type=float, default=1.0)
    ap.add_argument("--pref", type=float, default=0.0)
    ap.add_argument("--formation", default=None, help="default: 'instantaneous at iteration <last step of the .case>'")
    ap.add_argument("--regime", default="steady")
    ap.add_argument("--only", nargs="*", default=None, help="stems to process (default: all)")
    a = ap.parse_args()

    card = json.load(open(a.card, encoding="utf-8"))
    body = card["body"]
    L = body["length"]["symbol"]
    alias = body["alias"]
    formation = a.formation
    if formation is None:
        n = last_step(a.case)
        if n is None:
            raise SystemExit("cannot read the last step of the .case: pass --formation")
        formation = "instantaneous at iteration %d" % n
    stations = [e for e in card["stations"] if a.only is None or e["stem"] in a.only]
    os.makedirs(os.path.join(a.pkg, "planes"), exist_ok=True)
    os.makedirs(os.path.join(a.pkg, "cut"), exist_ok=True)

    src, blocks = read_volume(a.case, a.block, a.lref, a.uref, a.rho, a.pref)
    print("EnSight blocks: %s | volume: %d nodes" % (", ".join(blocks), src.GetNumberOfPoints()))
    recipes = {}
    for st in stations:
        stem, axis, val = st["stem"], st["axis"], float(st["value"])
        ih, iv, view_from = VIEW[axis]
        fields = list(st["fields"])
        nodes = station_grid(st)
        outside = [p for p in nodes if not in_solid(p, a.solid)]
        vals = probe(src, outside, fields)
        lost = sum(1 for v in vals if v is None)
        if lost:
            raise SystemExit("plane %s: %d nodes outside the mesh and outside the solid" % (stem, lost))
        rows = sorted(zip(outside, vals), key=lambda t: (t[0][iv], t[0][ih]))
        write_raw(os.path.join(a.pkg, "planes", "plane_%s_raw.csv" % stem), rows, fields)

        s = cut_plane(src, axis, val)
        if s.GetNumberOfPoints() == 0:
            raise SystemExit("plane %s = %g does not cut the mesh" % (axis, val))
        with open(os.path.join(a.pkg, "cut", "plane_%s.csv" % stem), "w", encoding="utf-8", newline="\n") as f:
            f.write("x_%s,y_%s,z_%s,%s\n" % (L, L, L, ",".join(fields)))
            for k in range(s.GetNumberOfPoints()):
                f.write(",".join("%.6g" % c for c in s.GetPoint(k)) + "," + ",".join(
                    "%.6g" % s.GetPointData().GetArray(c).GetValue(k) for c in fields) + "\n")

        field = st.get("image_field", "u_over_U")
        vrange = st["range"]
        px = [s.GetPoint(k)[ih] for k in range(s.GetNumberOfPoints())]
        py = [s.GetPoint(k)[iv] for k in range(s.GetNumberOfPoints())]
        pv = [s.GetPointData().GetArray(field).GetValue(k) for k in range(s.GetNumberOfPoints())]
        tris = [[s.GetCell(c).GetPointIds().GetId(m) for m in range(3)] for c in range(s.GetNumberOfCells())
                if s.GetCell(c).GetNumberOfPoints() == 3]
        (o1, o2), (n1, n2), h = st["origin"], st["grid"], float(st["spacing"])
        window = (o1, o1 + (n1 - 1) * h, o2, o2 + (n2 - 1) * h)
        body_box = None
        if a.solid and a.solid[2 * "xyz".index(axis)] - TOL <= val <= a.solid[2 * "xyz".index(axis) + 1] + TOL:
            body_box = (a.solid[2 * ih], a.solid[2 * ih + 1], a.solid[2 * iv], a.solid[2 * iv + 1])
        orient = "%s right, %s up" % ("xyz"[ih], "xyz"[iv])
        t1 = "%s  |  plane %s_%s = %g  |  %s, %g to %g" % (alias, axis, L, val, LABEL.get(field, field), vrange[0], vrange[1])
        t2 = "view from %s, %s  |  %s  |  %s" % (view_from, orient, a.regime, formation)
        png = os.path.join(a.pkg, "planes", "plane_%s.png" % stem)
        height = render(png, px, py, tris, pv, vrange, LABEL.get(field, field), t1, t2,
                      "%s/%s" % ("xyz"[ih], L), "%s/%s" % ("xyz"[iv], L), window, body_box)
        recipes[stem] = {"file": "planes/plane_%s.png" % stem, "renderer": "matplotlib tripcolor (gouraud)",
                         "field": field, "colorbar": {"range": vrange, "colormap": body.get("colormap", "viridis")},
                         "window": list(window), "view": "from %s, %s" % (view_from, orient), "size": [W, height],
                         "background": PAPER, "body_fill": SOLID_FILL if body_box else None}
        rf = [v for p, v in rows]
        fl = min(r[fields.index(field)] for r in rf)
        fh = max(r[fields.index(field)] for r in rf)
        print("plane %s: grid %d x %d, %d of %d nodes, %d in the body | %s real %.4g..%.4g, bar %g..%g | "
              "png 1024x%d, text chunks: %s" % (stem, n1, n2, len(rows), len(nodes), len(nodes) - len(rows),
                                                   field, fl, fh, vrange[0], vrange[1], height,
                                                   text_chunks(png) or "none"))
    with open(os.path.join(a.pkg, "planes", "render_planes.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"formation": formation, "regime": a.regime, "planes": recipes}, f, indent=2)
        f.write("\n")
    print("formation: %s" % formation)


if __name__ == "__main__":
    main()
