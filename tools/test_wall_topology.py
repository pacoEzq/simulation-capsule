#!/usr/bin/env python3
"""Self test for wall_topology.py on synthetic fields whose critical points are
known in closed form. Run: python3 tools/test_wall_topology.py

f(x, y, z) = x^2 + 2 y^2 + 3 z^2, and the wall field is the gradient of f
projected onto each face.

  sphere   critical points of f on the unit sphere: +-x minima (attachment
           nodes), +-y saddles, +-z maxima (separation nodes). 4 - 2 = 2.
  foci     the same field turned 40 degrees about the normal: the four nodes
           become foci with the same roles, the saddles stay saddles.
  cube     f on the surface of [-1, 1]^3: 6 face centres are minima
           (attachment nodes), 8 corners maxima (separation nodes, on an edge),
           12 edge midpoints saddles (on an edge). 6 + 8 - 12 = 2.
  node     the same field given per vertex (node-based solvers) on both
           meshes: same points. And per face corners on the cube, each face
           with a large pressure normal to itself: same points, nothing
           cancelled.
  per face tau_over_max is the mean over the mesh faces at the point, over the
           largest: the same whichever way a quad is cut into triangles, and
           the same on the points that the symmetry of the cube makes equal.
  warning  stderr says when two points of opposite sign are left closer than
           twice merge_distance, and says nothing when they are not.
  largest  tau_max_at is the centre of the face with the largest friction, and
           tau_max_singular says whether that face touches a sharp edge.
  noise    sphere and cube with 5 % random noise on every face vector: same
           points after the pairs that cancel are dropped.
  theorem  random fields on both meshes: the vertex indices always add to 2.
  torus    a field along the tube with no zero: no point, characteristic 0.
  check    check_capsule.check_wall_topology passes the cube block and fails
           it with a wrong index_sum, a focus on an edge, a characteristic
           against its basis, or a consistent flag (a warning, so --strict).
           The example of SPEC 4.5.1, read from SPEC.md, passes. A statistic
           outside 4.2.2 fails, as does time_mean without its span; a
           degenerate point only warns, unless it carries a role; positions
           in c pass with merge_distance_c and fail with merge_distance_D.
"""

import contextlib
import io
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wall_topology as wt  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s %s %s" % ("ok  " if cond else "FAIL", name, detail))
    if not cond:
        FAILS.append(name)


def cube_mesh(n):
    """Surface of [-1, 1]^3, n x n quads per face, outward, shared vertices."""
    verts, index, faces = [], {}, []

    def vid(p):
        key = tuple(int(round(c * n * 2)) for c in p)
        if key not in index:
            index[key] = len(verts)
            verts.append(p)
        return index[key]

    axes = [(0, 1, 2), (1, 2, 0), (2, 0, 1)]
    g = np.linspace(-1.0, 1.0, n + 1)
    for a, b, c in axes:
        for s in (1.0, -1.0):
            ub, vb = (b, c) if s > 0 else (c, b)
            ids = np.empty((n + 1, n + 1), dtype=int)
            for i in range(n + 1):
                for j in range(n + 1):
                    p = [0.0, 0.0, 0.0]
                    p[a], p[ub], p[vb] = s, g[i], g[j]
                    ids[i, j] = vid(tuple(p))
            for i in range(n):
                for j in range(n):
                    faces.append([ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]])
    return np.asarray(verts, dtype=float), np.asarray(faces, dtype=int)


def sphere_mesh(n):
    v, f = cube_mesh(n)
    return v / np.linalg.norm(v, axis=1)[:, None], f


def face_geometry(v, f):
    c = v[f].mean(axis=1)
    nrm = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    return c, nrm / np.linalg.norm(nrm, axis=1)[:, None]


def grad_f(c):
    return np.stack([2 * c[:, 0], 4 * c[:, 1], 6 * c[:, 2]], axis=1)


def turned(vec, nrm, beta_deg):
    b = math.radians(beta_deg)
    return math.cos(b) * vec + math.sin(b) * np.cross(nrm, vec)


def kinds(block):
    out = {}
    for p in block["points"]:
        k = p["kind"] + ("/" + p["role"] if "role" in p else "") + ("/edge" if p["on_edge"] else "")
        out[k] = out.get(k, 0) + 1
    return out


def near(block, kind, role, target, tol):
    t = np.asarray(target, dtype=float)
    for p in block["points"]:
        if p["kind"] == kind and p.get("role") == role:
            if np.linalg.norm(np.array([p["x_D"], p["y_D"], p["z_D"]]) - t) <= tol:
                return True
    return False


def main():
    rng = np.random.default_rng(20261204)

    # sphere
    v, f = sphere_mesh(16)
    c, nrm = face_geometry(v, f)
    h = 2.0 / 16
    b, d = wt.wall_topology(v, f, grad_f(c))
    check("sphere: kinds", kinds(b) == {"node/attachment": 2, "saddle": 2, "node/separation": 2},
          str(kinds(b)))
    check("sphere: index sum 2, nothing cancelled", b["index_sum"] == 2 and b["cancelled_pairs"] == 0)
    ok = all(near(b, "node", "attachment", (s, 0, 0), h) for s in (1, -1)) \
        and all(near(b, "saddle", None, (0, s, 0), h) for s in (1, -1)) \
        and all(near(b, "node", "separation", (0, 0, s), h) for s in (1, -1))
    check("sphere: positions within one cell", ok)
    check("sphere: no fit disagreement", d["fit_disagreements"] == 0)

    # foci
    b, d = wt.wall_topology(v, f, turned(grad_f(c), nrm, 40.0))
    check("foci: kinds", kinds(b) == {"focus/attachment": 2, "saddle": 2, "focus/separation": 2},
          str(kinds(b)))
    check("foci: index sum 2", b["index_sum"] == 2)

    # cube
    v, f = cube_mesh(16)
    c, nrm = face_geometry(v, f)
    h = 2.0 / 16
    b, d = wt.wall_topology(v, f, grad_f(c))
    want = {"node/attachment": 6, "node/separation/edge": 8, "saddle/edge": 12}
    check("cube: kinds", kinds(b) == want, str(kinds(b)))
    check("cube: index sum 2, 20 on edges", b["index_sum"] == 2 and b["counts"]["on_edge"] == 20)
    corners = all(near(b, "node", "separation", (sx, sy, sz), h)
                  for sx in (1, -1) for sy in (1, -1) for sz in (1, -1))
    centres = all(near(b, "node", "attachment", p, h)
                  for p in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])
    mids = [(sx, sy, 0) for sx in (1, -1) for sy in (1, -1)] + \
           [(sx, 0, sz) for sx in (1, -1) for sz in (1, -1)] + \
           [(0, sy, sz) for sy in (1, -1) for sz in (1, -1)]
    saddles = all(near(b, "saddle", None, p, h) for p in mids)
    check("cube: corners, face centres and edge midpoints", corners and centres and saddles)

    # nodal sampling: the same field given at the vertices (node-based solver)
    for name, (v, f), want in (("sphere", sphere_mesh(16), {"node/attachment": 2, "saddle": 2, "node/separation": 2}),
                               ("cube", cube_mesh(16), {"node/attachment": 6, "node/separation/edge": 8, "saddle/edge": 12})):
        b, d = wt.wall_topology(v, f, grad_f(v), sampling="node")
        check("node sampling: %s kinds" % name, kinds(b) == want and b["sampling"] == "node", str(kinds(b)))

    # per-surface corners: every face carries at its corners its own field plus
    # a large component normal to that face (the pressure in a traction). Read
    # per face, the normal part vanishes and the points are those of the cube.
    v, f = cube_mesh(16)
    c, nrm = face_geometry(v, f)
    corners = [grad_f(v[fi]) + 50.0 * nrm[k] for k, fi in enumerate(f)]
    b, d = wt.wall_topology(v, f, corners, sampling="node")
    check("node per surface: cube with face-normal pressure",
          kinds(b) == {"node/attachment": 6, "node/separation/edge": 8, "saddle/edge": 12}
          and b["cancelled_pairs"] == 0, str(kinds(b)))

    # noise
    for name, (v, f) in (("sphere", sphere_mesh(16)), ("cube", cube_mesh(16))):
        c, nrm = face_geometry(v, f)
        g = grad_f(c)
        ref = kinds(wt.wall_topology(v, f, g)[0])
        scale = 0.05 * np.max(np.linalg.norm(g, axis=1))
        same = 0
        for trial in range(5):
            gn = g + scale * rng.standard_normal(g.shape)
            bn, dn = wt.wall_topology(v, f, gn)
            same += kinds(bn) == ref and bn["index_sum"] == 2
        check("noise 5 %%: %s, 5 trials" % name, same == 5, "%d of 5 unchanged" % same)

    # theorem
    for name, (v, f) in (("sphere", sphere_mesh(8)), ("cube", cube_mesh(8))):
        sums = set()
        for trial in range(10):
            bt, dt = wt.wall_topology(v, f, rng.standard_normal((len(f), 3)))
            sums.add(dt["vertex_index_sum"])
            sums.add(bt["index_sum"])
        check("theorem: random fields on the %s add to 2" % name, sums == {2}, str(sorted(sums)))

    # torus: R = 2, r = 0.7, field along the tube (no zero), characteristic 0
    nu, nv_ = 48, 24
    verts, faces = [], []
    for i in range(nu):
        for j in range(nv_):
            u, w = 2 * math.pi * i / nu, 2 * math.pi * j / nv_
            verts.append(((2 + 0.7 * math.cos(w)) * math.cos(u),
                          (2 + 0.7 * math.cos(w)) * math.sin(u), 0.7 * math.sin(w)))
    for i in range(nu):
        for j in range(nv_):
            a, b2 = i * nv_ + j, ((i + 1) % nu) * nv_ + j
            c2, d = ((i + 1) % nu) * nv_ + (j + 1) % nv_, i * nv_ + (j + 1) % nv_
            faces.append([a, b2, c2, d])
    verts, faces = np.asarray(verts), np.asarray(faces)
    cc, nrm = face_geometry(verts, faces)
    tang = np.stack([-cc[:, 1], cc[:, 0], np.zeros(len(cc))], axis=1)
    bt, dt = wt.wall_topology(verts, faces, tang, euler_characteristic=0, basis="torus")
    check("torus: no point, characteristic 0",
          bt["points"] == [] and bt["index_sum"] == 0 and dt["mesh_euler"] == 0)

    # an open mesh is refused
    v, f = cube_mesh(4)
    try:
        wt.wall_topology(v, f[:-1], np.ones((len(f) - 1, 3)))
        check("open mesh refused", False)
    except ValueError:
        check("open mesh refused", True)

    # check_capsule.check_wall_topology on the cube block, as written and spoiled
    import copy
    import json as _json
    import tempfile
    import check_capsule as cc
    v, f = cube_mesh(8)
    c, nrm = face_geometry(v, f)
    good, _ = wt.wall_topology(v, f, grad_f(c), surface=["cube"])

    def run_check(block):
        with tempfile.TemporaryDirectory() as root:
            with open(os.path.join(root, "features.json"), "w") as fh:
                _json.dump({"wall_topology": block}, fh)
            res = cc.check_wall_topology(root, ["features.json"])
            return res.status(strict=True), [x["message"] for x in res.findings]

    st, msgs = run_check(good)
    check("check_capsule: the cube block passes", st == "PASS", "; ".join(msgs))
    bad = copy.deepcopy(good)
    bad["index_sum"] = 3
    check("check_capsule: a wrong index_sum fails", run_check(bad)[0] == "FAIL")
    bad = copy.deepcopy(good)
    edge = next(p for p in bad["points"] if p["on_edge"] and p["kind"] == "node")
    edge["kind"] = "focus"
    bad["counts"]["nodes"] -= 1
    bad["counts"]["foci"] += 1
    check("check_capsule: a focus on an edge fails", run_check(bad)[0] == "FAIL")
    bad = copy.deepcopy(good)
    bad["euler_characteristic"] = 0
    check("check_capsule: a characteristic against its basis fails", run_check(bad)[0] == "FAIL")
    bad = copy.deepcopy(good)
    bad["consistent"] = True
    check("check_capsule: a consistent flag is reported", run_check(bad)[0] == "FAIL")

    # The example of SPEC 4.5.1 passes the check as it stands in the SPEC.
    import re as _re
    spec_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SPEC.md")
    with open(spec_path, encoding="utf-8") as fh:
        spec = fh.read()
    sec = spec[spec.index("#### 4.5.1"):spec.index("### 4.6")]
    example = _re.search(r"```json\n(.*?)\n```", sec, _re.S).group(1)
    spec_block = _json.loads("{" + example + "}")["wall_topology"]
    st, msgs = run_check(spec_block)
    check("check_capsule: the example of SPEC 4.5.1 passes", st == "PASS", "; ".join(msgs))

    # statistic: a name of 4.2.2, and its span when it is not instantaneous
    bad = copy.deepcopy(spec_block)
    bad["statistic"] = "steady"
    check("check_capsule: a statistic outside 4.2.2 fails", run_check(bad)[0] == "FAIL")
    bad = copy.deepcopy(spec_block)
    bad["statistic"] = "time_mean"
    check("check_capsule: time_mean without its span fails", run_check(bad)[0] == "FAIL")
    bad.update({"window_tU_over_L": 50.0, "n_windows": 2})
    check("check_capsule: time_mean with a single number for its span fails",
          run_check(bad)[0] == "FAIL")
    bad.update({"window_tU_over_L": [100.0, 150.0]})
    check("check_capsule: time_mean with window_tU_over_L [a, b] and n_windows passes",
          run_check(bad)[0] == "PASS", "; ".join(run_check(bad)[1]))

    # degenerate: admitted with its index and a warning, failed under --strict
    deg = copy.deepcopy(spec_block)
    pts = [p for p in deg["points"] if p["kind"] == "node" and p["role"] == "separation"][:2]
    for p in pts:
        deg["points"].remove(p)
    deg["points"].append({"kind": "degenerate", "x_D": 0.5, "y_D": -0.479591, "z_D": 0.0,
                          "index": 2, "on_edge": False, "tau_over_max": 0.04})
    deg["counts"]["nodes"] -= 2
    deg["counts"]["degenerate"] = 1
    with tempfile.TemporaryDirectory() as root:
        with open(os.path.join(root, "features.json"), "w") as fh:
            _json.dump({"wall_topology": deg}, fh)
        res = cc.check_wall_topology(root, ["features.json"])
        sev = sorted({x["severity"] for x in res.findings})
    check("check_capsule: a degenerate point warns and nothing more", sev == [cc.WARN], str(sev))
    deg["points"][-1]["role"] = "separation"
    check("check_capsule: a degenerate point with a role fails", run_check(deg)[0] == "FAIL")

    # the reference length: one suffix in positions and cancelling distance
    v, f = cube_mesh(8)
    c, nrm = face_geometry(v, f)
    by_c, _ = wt.wall_topology(v, f, grad_f(c), surface=["airfoil"], length_suffix="c")
    check("tool: length_suffix c writes x_c and merge_distance_c",
          "x_c" in by_c["points"][0] and "merge_distance_c" in by_c["thresholds"])
    check("check_capsule: positions in c with merge_distance_c pass", run_check(by_c)[0] == "PASS")
    bad = copy.deepcopy(by_c)
    bad["thresholds"]["merge_distance_D"] = bad["thresholds"].pop("merge_distance_c")
    check("check_capsule: x_c with merge_distance_D fails", run_check(bad)[0] == "FAIL")

    # tau_over_max per mesh face: each quad once, whichever diagonal cuts it.
    # The first vertex of a face decides the diagonal, so it is moved along.
    v, f = cube_mesh(8)
    c, nrm = face_geometry(v, f)
    g = grad_f(c)
    mag = np.linalg.norm(g - np.sum(g * nrm, axis=1)[:, None] * nrm, axis=1)
    quads = [list(q) for q in f]
    base, _ = wt.wall_topology(v, quads, g)
    want = []
    for p in base["points"]:
        at = int(np.argmin(np.linalg.norm(v - [p["x_D"], p["y_D"], p["z_D"]], axis=1)))
        want.append(np.mean([m for m, q in zip(mag, quads) if at in q]) / mag.max())
    check("per face: tau_over_max is the mean over the faces at the point",
          np.allclose([p["tau_over_max"] for p in base["points"]], want, atol=1e-6))
    cuts = [[q[k % 4:] + q[:k % 4] for k, q in enumerate(quads)],
            [q[1:] + q[:1] for q in quads], [q[::-1] for q in quads]]
    check("per face: the block does not depend on the diagonals or the winding",
          all(wt.wall_topology(v, q, g)[0] == base for q in cuts))
    by_corner = [np.repeat(t[None, :], 4, axis=0) for t in g]
    check("per face: the same with sampling node",
          [p["tau_over_max"] for p in wt.wall_topology(v, quads, by_corner,
                                                    sampling="node")[0]["points"]]
          == [p["tau_over_max"] for p in base["points"]])
    eq = {}
    for p in base["points"]:
        eq.setdefault(tuple(abs(p[k]) for k in ("x_D", "y_D", "z_D")), set()).add(p["tau_over_max"])
    check("per face: equal on the points the symmetry makes equal",
          all(max(t) - min(t) <= 1e-6 for t in eq.values()), str(len(eq)))

    # the warning: node and saddle of this field are 1 apart on the cube
    def said(md):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            blk, _ = wt.wall_topology(v, f, g, merge_distance=md)
        return err.getvalue(), blk["cancelled_pairs"]
    check("warning: silent below half the spacing", said(0.49) == ("", 0))
    text, gone = said(0.51)
    check("warning: said above half the spacing, with nothing cancelled",
          text.startswith("wall_topology: warning:") and text.count("\n") == 1 and gone == 0)
    check("warning: silent at merge_distance 0", said(0.0) == ("", 0))

    # Where the largest friction sits: at an edge, and away from any.
    def put(v, f, field):
        blk, _ = wt.wall_topology(v, f, field, merge_distance=0.0)
        return blk["tau_max_at"], blk["tau_max_singular"]
    side = [k for k in range(len(quads)) if abs(c[k][2] - c[:, 2].max()) < 1e-9]
    far = max(side, key=lambda k: abs(c[k][0]) + abs(c[k][1]))
    mid = min(side, key=lambda k: abs(c[k][0]) + abs(c[k][1]))
    for name, k, singular in (("at an edge", far, True), ("away from edges", mid, False)):
        peak = g.copy()
        peak[k] = [10.0, 0.0, 0.0]
        at, flag = put(v, quads, peak)
        check("largest: %s" % name, flag is singular
              and np.allclose([at["x_D"], at["y_D"], at["z_D"]], c[k], atol=1e-6))

    print("ALL PASS" if not FAILS else "%d FAIL: %s" % (len(FAILS), ", ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    # Most meshes here are coarse enough to draw the warning; the cases
    # that test it read stderr themselves, and the rest is put aside.
    with contextlib.redirect_stderr(io.StringIO()):
        code = main()
    sys.exit(code)
