#!/usr/bin/env python3
"""acu_mesh_cube.py v3: block-structured hexahedral mesh and AcuSolve deck for a cube in a box.

    python acu_mesh_cube.py --re 100 --preset trial --out <case_dir>
    python acu_mesh_cube.py --re 100 --preset ref --scale 1.5 --out <case_dir>   (coarser family member)
    python acu_mesh_cube.py --re 300 --preset ref --scale 1.5 --unsteady --dt 0.05 --steps 5200 --out <case_dir>

Writes <case_dir>/MESH.DIR/cube.crd, cube.cnn, cube.<surface>.srf, <case_dir>/<name>.inp and
<case_dir>/mesh.json, where <name> is the folder name of <case_dir>.

Nondimensional: cube side D = 1 centred at the origin, U = 1, rho = 1, mu = 1/Re.
Frame: x streamwise, inflow at x = -x_up, outflow at x = +x_down, symmetry planes at
y = +/- half_width and z = +/- half_width. The grid is a tensor product of three 1D node
distributions; the nodes and elements inside the cube are left out.
--scale s (v2) multiplies every length of the preset (h0, hc, h_wake, h_far) by s and raises the
growth ratio to r**s, so meshes of one preset at s = 1.5, 1, 1/1.5 form a family refined by about
1.5 per direction, for a grid convergence index (GCI) study.
--unsteady (v3) writes a transient deck instead of the steady one: ANALYSIS type = transient, a fixed
time increment --dt, stagger iterations between --min-stagger and --max-stagger per step, the cube
forces at every step (SURFACE_OUTPUT), TIME_AVERAGE_OUTPUT of order 2 every --tavg-frequency steps
(cumulative from the first step: the mean over a later window is formed from two outputs), nodal
output every --output-frequency steps and restart data every --restart-frequency steps. The mesh is
the same as in the steady deck. Initial field: uniform, u = (1, 0, 0), p = 0.
Python 3.10+, standard library only.
"""
import argparse
import json
import sys
from pathlib import Path

PRESETS = {
    # h0: spacing at the cube faces and edges; r: growth ratio; hc: cap on the cube faces;
    # h_wake: cap in the wake up to x_wake; h_far: cap elsewhere.
    "trial": {"h0": 0.04, "r": 1.25, "hc": 0.10, "h_wake": 0.20, "x_wake": 6.0, "h_far": 0.8},
    "ref": {"h0": 0.02, "r": 1.20, "hc": 0.08, "h_wake": 0.125, "x_wake": 8.0, "h_far": 0.5},
}
HALF = 0.5


def march(length, h_start, r, cap):
    """Cell sizes from h_start, growing by r up to cap, rescaled to fill length exactly."""
    sizes, h, total = [], h_start, 0.0
    while total < length - 1e-12:
        sizes.append(h)
        total += h
        h = min(h * r, cap)
    if len(sizes) > 1 and total - length > 0.5 * sizes[-1]:
        total -= sizes.pop()
    f = length / total
    return [s * f for s in sizes]


def nodes_from(x0, sizes, sign=1.0):
    out, x = [], x0
    for s in sizes:
        x += sign * s
        out.append(x)
    return out


def axis_nodes(lo, hi, p, wake):
    """1D nodes from lo to hi with the cube between -HALF and +HALF. Returns nodes, i0, i1."""
    half = march(HALF, p["h0"], p["r"], p["hc"])
    inner = nodes_from(-HALF, half)[:-1] + [0.0] + sorted(-v for v in nodes_from(-HALF, half)[:-1])
    below = nodes_from(-HALF, march(-HALF - lo, p["h0"], p["r"], p["h_far"]), -1.0)
    below[-1] = lo
    if wake:
        a = march(p["x_wake"] - HALF, p["h0"], p["r"], p["h_wake"])
        b = march(hi - p["x_wake"], a[-1], p["r"], p["h_far"])
        above = nodes_from(HALF, a)
        above[-1] = p["x_wake"]
        above += nodes_from(p["x_wake"], b)
    else:
        above = nodes_from(HALF, march(hi - HALF, p["h0"], p["r"], p["h_far"]))
    above[-1] = hi
    nodes = sorted(below) + [-HALF] + inner + [HALF] + above
    i0 = len(below)
    i1 = i0 + len(inner) + 1
    return nodes, i0, i1


def build(p, x_up, x_down, half_width):
    X, ix0, ix1 = axis_nodes(-x_up, x_down, p, True)
    Y, iy0, iy1 = axis_nodes(-half_width, half_width, p, False)
    Z, iz0, iz1 = axis_nodes(-half_width, half_width, p, False)
    nx, ny, nz = len(X), len(Y), len(Z)

    def inside_node(i, j, k):
        return ix0 < i < ix1 and iy0 < j < iy1 and iz0 < k < iz1

    def inside_elem(i, j, k):
        return ix0 <= i < ix1 and iy0 <= j < iy1 and iz0 <= k < iz1

    nid, coords = {}, []
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                if not inside_node(i, j, k):
                    nid[(i, j, k)] = len(coords) + 1
                    coords.append((X[i], Y[j], Z[k]))

    elems, eid = [], {}
    for k in range(nz - 1):
        for j in range(ny - 1):
            for i in range(nx - 1):
                if inside_elem(i, j, k):
                    continue
                eid[(i, j, k)] = len(elems) + 1
                elems.append((nid[(i, j, k)], nid[(i + 1, j, k)], nid[(i + 1, j + 1, k)], nid[(i, j + 1, k)],
                              nid[(i, j, k + 1)], nid[(i + 1, j, k + 1)], nid[(i + 1, j + 1, k + 1)],
                              nid[(i, j + 1, k + 1)]))

    def face(axis, plane, cell, ra, rb):
        """Quads on the node plane `plane` of `axis`, owned by the cell layer `cell`."""
        quads = []
        for b in rb:
            for a in ra:
                if axis == 0:
                    e = eid[(cell, a, b)]
                    q = (nid[(plane, a, b)], nid[(plane, a + 1, b)], nid[(plane, a + 1, b + 1)], nid[(plane, a, b + 1)])
                elif axis == 1:
                    e = eid[(a, cell, b)]
                    q = (nid[(a, plane, b)], nid[(a + 1, plane, b)], nid[(a + 1, plane, b + 1)], nid[(a, plane, b + 1)])
                else:
                    e = eid[(a, b, cell)]
                    q = (nid[(a, b, plane)], nid[(a + 1, b, plane)], nid[(a + 1, b + 1, plane)], nid[(a, b + 1, plane)])
                quads.append((e, q))
        return quads

    ax, ay, az = range(nx - 1), range(ny - 1), range(nz - 1)
    cx, cy, cz = range(ix0, ix1), range(iy0, iy1), range(iz0, iz1)
    surfaces = {
        "inflow": face(0, 0, 0, ay, az),
        "outflow": face(0, nx - 1, nx - 2, ay, az),
        "lateral_yminus": face(1, 0, 0, ax, az),
        "lateral_yplus": face(1, ny - 1, ny - 2, ax, az),
        "lateral_zminus": face(2, 0, 0, ax, ay),
        "lateral_zplus": face(2, nz - 1, nz - 2, ax, ay),
        "cube_xminus": face(0, ix0, ix0 - 1, cy, cz),
        "cube_xplus": face(0, ix1, ix1, cy, cz),
        "cube_yminus": face(1, iy0, iy0 - 1, cx, cz),
        "cube_yplus": face(1, iy1, iy1, cx, cz),
        "cube_zminus": face(2, iz0, iz0 - 1, cx, cy),
        "cube_zplus": face(2, iz1, iz1, cx, cy),
    }
    return {"X": X, "Y": Y, "Z": Z, "coords": coords, "elems": elems, "surfaces": surfaces,
            "cube_cells_per_side": ix1 - ix0}


def hex_volume(c, e):
    """Volume of an axis-aligned brick from its first and seventh nodes (signed)."""
    a, g = c[e[0] - 1], c[e[6] - 1]
    return (g[0] - a[0]) * (g[1] - a[1]) * (g[2] - a[2])


def quad_area(c, q):
    a, b, d = c[q[0] - 1], c[q[1] - 1], c[q[3] - 1]
    u = [b[i] - a[i] for i in range(3)]
    v = [d[i] - a[i] for i in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5


INP_HEAD = """#==============================================================
# {name}.inp: cube of side D in a uniform stream, Re = {re:g}
# Written by acu_mesh_cube.py. Nondimensional: D = 1, U = 1, rho = 1, mu = 1/Re.
#==============================================================

ANALYSIS {{
    title                         = "Cube in a uniform stream"
    sub_title                     = "Reynolds number = {re:g}"
    mode                          = static
}}

EQUATION {{
    flow                          = navier_stokes
}}

AUTO_SOLUTION_STRATEGY {{
    max_time_steps                = {steps}
    convergence_tolerance         = {tol:g}
    relaxation_factor             = {relax:g}
}}

DENSITY_MODEL( "fluid" ) {{
    density                       = 1
}}

VISCOSITY_MODEL( "fluid" ) {{
    viscosity                     = {mu!r}
}}

MATERIAL_MODEL( "fluid" ) {{
    density_model                 = "fluid"
    viscosity_model               = "fluid"
}}

COORDINATE {{
    coordinates                   = Read( "MESH.DIR/cube.crd" )
}}

ELEMENT_SET( "fluid" ) {{
    elements                      = Read( "MESH.DIR/cube.cnn" )
    shape                         = eight_node_brick
    material_model                = "fluid"
}}
"""

BC = """
SIMPLE_BOUNDARY_CONDITION( "{s}" ) {{
    surfaces                      = Read( "MESH.DIR/cube.{s}.srf" )
    shape                         = four_node_quad
    element_set                   = "fluid"
{body}}}
"""

SO = """
SURFACE_OUTPUT( "{s}" ) {{
    surfaces                      = Read( "MESH.DIR/cube.{s}.srf" )
    shape                         = four_node_quad
    element_set                   = "fluid"
    integrated_output_frequency   = 1
}}
"""

INP_TAIL = """
NODAL_INITIAL_CONDITION( velocity ) {{
    default_values                = {{ 1, 0, 0 }}
}}

NODAL_INITIAL_CONDITION( pressure ) {{
    default_value                 = 0
}}

NODAL_OUTPUT {{
    output_frequency              = {out}
}}

RESTART_OUTPUT {{
    output_frequency              = {out}
}}
"""


def bc_body(s):
    if s == "inflow":
        lines = ["type = inflow", "inflow_type = velocity", "x_velocity = 1", "y_velocity = 0", "z_velocity = 0"]
    elif s == "outflow":
        lines = ["type = outflow", "pressure = 0"]
    elif s.startswith("lateral_"):
        lines = ["type = symmetry"]
    else:
        lines = ["type = wall"]
    return "".join("    %-29s = %s\n" % tuple(x.strip() for x in ln.split("=")) for ln in lines)


INP_HEAD_UNSTEADY = """#==============================================================
# {name}.inp: cube of side D in a uniform stream, Re = {re:g}, transient
# Written by acu_mesh_cube.py v3. Nondimensional: D = 1, U = 1, rho = 1, mu = 1/Re.
#==============================================================

ANALYSIS {{
    title                         = "Cube in a uniform stream"
    sub_title                     = "Reynolds number = {re:g}, transient"
    type                          = transient
}}

EQUATION {{
    flow                          = navier_stokes
}}

AUTO_SOLUTION_STRATEGY {{
    max_time_steps                = {steps}
    final_time                    = {final!r}
    initial_time_increment        = {dt!r}
    auto_time_increment           = off
    min_stagger_iterations        = {min_stg}
    max_stagger_iterations        = {max_stg}
}}
"""

INP_TAIL_UNSTEADY = """
NODAL_INITIAL_CONDITION( velocity ) {{
    default_values                = {{ 1, 0, 0 }}
}}

NODAL_INITIAL_CONDITION( pressure ) {{
    default_value                 = 0
}}

NODAL_OUTPUT {{
    output_frequency              = {out}
}}

TIME_AVERAGE_OUTPUT {{
    order                         = 2
    output_frequency              = {tavg}
}}

RESTART_OUTPUT {{
    output_frequency              = {rst}
    num_saved_states              = {rst_keep}
}}
"""


def write_inp(path, name, re, names, steps, tol, relax, out, u=None):
    if u:
        head = INP_HEAD_UNSTEADY.format(name=name, re=re, steps=steps, final=round(steps * u["dt"], 12), dt=u["dt"],
                                        min_stg=u["min_stagger"], max_stg=u["max_stagger"])
        head += INP_HEAD[INP_HEAD.index("DENSITY_MODEL"):].format(mu=1.0 / re)
    else:
        head = INP_HEAD.format(name=name, re=re, mu=1.0 / re, steps=steps, tol=tol, relax=relax)
    text = head
    text += "".join(BC.format(s=s, body=bc_body(s)) for s in names)
    if u:
        text += INP_TAIL_UNSTEADY.format(out=out, tavg=u["tavg_frequency"], rst=u["restart_frequency"],
                                         rst_keep=u["restart_keep"])
    else:
        text += INP_TAIL.format(out=out)
    text += "".join(SO.format(s=s) for s in names)
    text += "\nRUN\n"
    path.write_text(text, encoding="ascii", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--re", type=float, required=True)
    ap.add_argument("--preset", choices=sorted(PRESETS), default="trial")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--x-up", type=float, default=5.0, help="inflow distance from the cube centre, in D")
    ap.add_argument("--x-down", type=float, default=15.0, help="outflow distance from the cube centre, in D")
    ap.add_argument("--half-width", type=float, default=5.0, help="symmetry planes at +/- this, in D")
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--tol", type=float, default=1e-4)
    ap.add_argument("--relax", type=float, default=0.4)
    ap.add_argument("--output-frequency", type=int, default=10)
    ap.add_argument("--scale", type=float, default=1.0,
                    help="multiply the preset lengths by this and raise its growth ratio to this power (v2)")
    ap.add_argument("--unsteady", action="store_true", help="transient deck (v3)")
    ap.add_argument("--dt", type=float, default=0.05, help="fixed time increment in D/U (v3)")
    ap.add_argument("--min-stagger", type=int, default=2, help="minimum stagger iterations per step (v3)")
    ap.add_argument("--max-stagger", type=int, default=8, help="maximum stagger iterations per step (v3)")
    ap.add_argument("--tavg-frequency", type=int, default=400, help="TIME_AVERAGE_OUTPUT every n steps (v3)")
    ap.add_argument("--restart-frequency", type=int, default=400, help="RESTART_OUTPUT every n steps (v3)")
    ap.add_argument("--restart-keep", type=int, default=2, help="restart states kept (v3)")
    a = ap.parse_args(argv)
    if a.scale <= 0:
        sys.exit("--scale must be positive")
    u = None
    if a.unsteady:
        if a.dt <= 0 or a.min_stagger < 1 or a.max_stagger < a.min_stagger:
            sys.exit("--dt must be positive and 1 <= --min-stagger <= --max-stagger")
        u = {"dt": a.dt, "min_stagger": a.min_stagger, "max_stagger": a.max_stagger,
             "tavg_frequency": a.tavg_frequency, "restart_frequency": a.restart_frequency,
             "restart_keep": a.restart_keep}

    p = dict(PRESETS[a.preset])
    if a.scale != 1.0:
        for k in ("h0", "hc", "h_wake", "h_far"):
            p[k] *= a.scale
        p["r"] = p["r"] ** a.scale
    m = build(p, a.x_up, a.x_down, a.half_width)
    c, elems, surfaces = m["coords"], m["elems"], m["surfaces"]

    vols = [hex_volume(c, e) for e in elems]
    volume = sum(vols)
    expected = (a.x_up + a.x_down) * (2 * a.half_width) ** 2 - 1.0
    areas = {s: sum(quad_area(c, q) for _, q in qs) for s, qs in surfaces.items()}
    ok = min(vols) > 0 and abs(volume - expected) < 1e-9 * expected
    for s, area in areas.items():
        want = 1.0 if s.startswith("cube_") else ((2 * a.half_width) ** 2 if s in ("inflow", "outflow")
                                                  else (a.x_up + a.x_down) * 2 * a.half_width)
        ok = ok and abs(area - want) < 1e-9 * want

    name = a.out.resolve().name
    mesh = a.out / "MESH.DIR"
    mesh.mkdir(parents=True, exist_ok=True)
    with open(mesh / "cube.crd", "w", encoding="ascii", newline="\n") as f:
        for n, (x, y, z) in enumerate(c, 1):
            f.write("%d %.16e %.16e %.16e\n" % (n, x, y, z))
    with open(mesh / "cube.cnn", "w", encoding="ascii", newline="\n") as f:
        for n, e in enumerate(elems, 1):
            f.write("%d %d %d %d %d %d %d %d %d\n" % ((n,) + e))
    for s, qs in surfaces.items():
        with open(mesh / ("cube.%s.srf" % s), "w", encoding="ascii", newline="\n") as f:
            for n, (e, q) in enumerate(qs, 1):
                f.write("%d %d %d %d %d %d\n" % ((e, n) + q))
    write_inp(a.out / (name + ".inp"), name, a.re, list(surfaces), a.steps, a.tol, a.relax, a.output_frequency, u)

    spac = lambda v: [v[i + 1] - v[i] for i in range(len(v) - 1)]
    allsp = spac(m["X"]) + spac(m["Y"]) + spac(m["Z"])
    info = {
        "written_by": "acu_mesh_cube.py", "name": name, "re": a.re, "preset": a.preset, "scale": a.scale, "parameters": p,
        "domain_D": {"x": [-a.x_up, a.x_down], "y": [-a.half_width, a.half_width], "z": [-a.half_width, a.half_width]},
        "element": "eight_node_brick", "nodes": len(c), "elements": len(elems),
        "grid_nodes": [len(m["X"]), len(m["Y"]), len(m["Z"])], "cube_cells_per_side": m["cube_cells_per_side"],
        "spacing_min_D": min(allsp), "spacing_max_D": max(allsp),
        "volume_D3": volume, "surface_quads": {s: len(q) for s, q in surfaces.items()}, "checks_ok": ok,
    }
    info["run"] = ({"type": "transient", "time_step_D_over_U": a.dt, "max_time_steps": a.steps,
                    "final_time_D_over_U": round(a.steps * a.dt, 12), "initial_field": "uniform, u = (1, 0, 0), p = 0",
                    **{k: v for k, v in u.items() if k != "dt"}, "output_frequency": a.output_frequency}
                   if u else {"type": "steady", "max_time_steps": a.steps, "convergence_tolerance": a.tol,
                              "relaxation_factor": a.relax, "output_frequency": a.output_frequency})
    (a.out / "mesh.json").write_text(json.dumps(info, indent=2) + "\n", encoding="ascii", newline="\n")
    print("%s: %d nodes, %d elements, grid %s, cube %d cells per side, spacing %.4f to %.4f D, checks %s"
          % (name, len(c), len(elems), "x".join(str(n) for n in info["grid_nodes"]), m["cube_cells_per_side"],
             min(allsp), max(allsp), "OK" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
