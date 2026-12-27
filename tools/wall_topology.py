#!/usr/bin/env python3
"""wall_topology.py: the critical points of the wall shear stress on a closed body.

Prototype for features.json, block wall_topology (SPEC 4.5). Reads a surface
mesh of the wall (vertices and polygonal faces, one connected closed surface)
and one wall shear stress vector per face (sampling "cell") or the solver's
values at the nodes (sampling "node", for node-based solvers), as the solver
reports them. With "node", each face projects the values at its own corners on
its plane and averages them, so a node on a sharp edge needs no normal of its
own; where the solver writes one value per surface at a shared node, each face
reads its own surface's value and surfaces are not averaged. Returns the points where the skin friction vanishes, each with its
kind (node, focus, saddle), its role (attachment, separation; nodes and foci
only), its position and its index, and the index sum against the Euler
characteristic of the surface.

Method, in order:

1. Each face's vector is projected onto the face plane.
2. Index at a vertex. Around each vertex the incident faces are walked in
   cyclic order. In face f the vector's angle phi_f is measured from the face
   edge that leaves the vertex first, and the corner angles alpha of the faces
   already walked are added, so the angles live on the cone that the faces
   unfold to. Theta is the sum of the corner angles at the vertex. The turning
   of the vector around the vertex is the sum of the wrapped differences
   between consecutive faces, the last one against the first face shifted by
   Theta. The index is (turning + 2 pi - Theta) / 2 pi, an integer. The
   construction is intrinsic: it uses angles within faces only, so a vertex on
   a sharp edge or a corner is treated like any other.
3. Each unit of nonzero index is a token at its vertex. The closest pair of
   tokens of opposite sign within merge_distance cancels (noise, or a saddle
   and a node or a focus closer than the resolution can separate), then the
   next closest,
   until no such pair is left; the number of cancelled pairs is reported.
   Tokens of the same sign are never joined. Each vertex left with tokens is
   one critical point; a vertex left with an index of 2 or more is reported
   as degenerate.
4. Each point is classified from a least-squares linear fit u = J p + b of
   the face vectors around its vertex. Off a sharp edge the fit takes the faces within
   three rings, projected on the tangent plane there. det J < 0 is a saddle;
   otherwise the point is a focus when |Im lambda| / |Re lambda| of J exceeds
   focus_swirl_min, and a node if not; the trace gives the role, positive
   (skin-friction lines leave) attachment, negative separation. On a sharp
   edge the field jumps from face to face, so the fit takes the first ring
   only, laid flat by the cone map of step 2, and gives the role; the point
   is a node or a saddle, never a focus. The index decides saddle against
   node or focus; where the fit disagrees, the point says so.
5. index_sum is the sum of the reported indices. On a closed mesh the vertex
   indices of step 2 add up to the Euler characteristic V - E + F whatever the
   field is (discrete Poincare-Hopf), and step 3 removes indices in pairs, so
   index_sum equals the mesh's characteristic by construction. Comparing it
   with the declared euler_characteristic checks only that the mesh is the
   body that basis describes. What the block promises instead: every critical
   point of the per-face friction on this mesh is listed, except pairs of
   opposite index, a saddle with a node or a focus, closer than merge_distance,
   which are counted in cancelled_pairs. The default merge_distance, 2.5 median
   edges, can reach real points on a coarse mesh: a warning on stderr says when
   two points of opposite sign that are left lie closer than twice that
   distance. It promises nothing about the physical
   field: the mesh and the noise of a time average both create points and
   remove them.

Edge convention: critical points sit on mesh vertices. A vertex on an edge
whose dihedral angle exceeds sharp_edge_deg is on_edge; it is counted like any
other, its index is computed in the same way, and it is a node or a saddle.

Positions are those of the representative vertex, so their resolution is the
local mesh size. Coordinates are divided by the reference length, whose name
(length_suffix, D by default) ends every position and distance key.

Closed surfaces only in this prototype: a mesh with boundary edges (a half
model on a symmetry plane, a body cut by a support) is refused.

numpy only.
"""

import json
import math
import sys

import numpy as np

TWO_PI = 2.0 * math.pi
# SPEC 4.2.2: the names a statistic takes.
STATISTICS = ("iteration_mean", "window_min", "window_max", "window_min_max",
              "instantaneous", "time_mean", "time_rms", "phase_mean")


def _wrap(a):
    """Angle wrapped to [-pi, pi)."""
    return (a + math.pi) % TWO_PI - math.pi


def triangulate(faces):
    """Polygons to triangles by a fan from the first vertex; returns triangles
    and, for each triangle, the index of the polygon it came from."""
    tris, owner = [], []
    for k, f in enumerate(faces):
        for i in range(1, len(f) - 1):
            tris.append((f[0], f[i], f[i + 1]))
            owner.append(k)
    return np.asarray(tris, dtype=np.int64), np.asarray(owner, dtype=np.int64)


class SurfaceMesh:
    """Closed, consistently oriented triangle mesh with the incidences the
    index walk needs."""

    def __init__(self, vertices, triangles):
        self.v = np.asarray(vertices, dtype=float)
        self.t = np.asarray(triangles, dtype=np.int64)
        nv, nt = len(self.v), len(self.t)
        a, b, c = (self.v[self.t[:, k]] for k in range(3))
        cr = np.cross(b - a, c - a)
        area2 = np.linalg.norm(cr, axis=1)
        if np.any(area2 <= 0):
            raise ValueError("degenerate triangle in the mesh")
        self.normal = cr / area2[:, None]
        self.centroid = (a + b + c) / 3.0
        # directed edge -> triangle; every directed edge must appear once and
        # its reverse once, or the surface is open or not oriented.
        self.he = {}
        for ti in range(nt):
            tri = self.t[ti]
            for k in range(3):
                e = (int(tri[k]), int(tri[(k + 1) % 3]))
                if e in self.he:
                    raise ValueError("edge %s used twice in one direction: "
                                     "the mesh is not consistently oriented" % (e,))
                self.he[e] = ti
        boundary = [e for e in self.he if (e[1], e[0]) not in self.he]
        if boundary:
            raise ValueError("%d boundary edges: closed surfaces only in this "
                             "prototype" % len(boundary))
        nedges = len(self.he) // 2
        self.euler = nv - nedges + nt
        # triangles around each vertex, and the vertex's outgoing edge in each
        self.vt = [[] for _ in range(nv)]
        for ti in range(nt):
            for k in range(3):
                self.vt[int(self.t[ti, k])].append(ti)

    def ring(self, vi):
        """Triangles around vertex vi in counterclockwise order (seen from the
        outward normal), each with its two other vertices (a, b) such that the
        triangle reads (vi, a, b)."""
        star = {}
        for ti in self.vt[vi]:
            tri = [int(x) for x in self.t[ti]]
            k = tri.index(vi)
            star[tri[(k + 1) % 3]] = (ti, tri[(k + 1) % 3], tri[(k + 2) % 3])
        start = next(iter(star))
        out, a = [], start
        for _ in range(len(star)):
            ti, a0, b0 = star[a]
            out.append((ti, a0, b0))
            a = b0
            if a == start:
                break
        if len(out) != len(star) or a != start:
            raise ValueError("vertex %d is not a manifold vertex" % vi)
        return out

    def sharp_vertices(self, sharp_edge_deg):
        cos_lim = math.cos(math.radians(sharp_edge_deg))
        sharp = np.zeros(len(self.v), dtype=bool)
        for (i, j), ti in self.he.items():
            if i < j:
                tj = self.he[(j, i)]
                if float(np.dot(self.normal[ti], self.normal[tj])) < cos_lim:
                    sharp[i] = sharp[j] = True
        return sharp


def _corner(mesh, vi, a, b):
    """Corner angle at vi of triangle (vi, a, b) and the unit edge vi->a."""
    p = mesh.v[vi]
    e1, e2 = mesh.v[a] - p, mesh.v[b] - p
    l1 = np.linalg.norm(e1)
    ang = math.atan2(np.linalg.norm(np.cross(e1, e2)), float(np.dot(e1, e2)))
    return ang, e1 / l1


def _angle_in_face(n, e1, vec):
    """Angle of vec from e1, counterclockwise about n."""
    return math.atan2(float(np.dot(np.cross(e1, vec), n)), float(np.dot(e1, vec)))


def vertex_indices(mesh, tau_t):
    """Discrete index of the face field at every vertex, and how many steps of
    the walks came within 0.1 pi of a reversal (ambiguous winding)."""
    nv = len(mesh.v)
    idx = np.zeros(nv, dtype=int)
    ambiguous = 0
    for vi in range(nv):
        ring = mesh.ring(vi)
        thetas, acc = [], 0.0
        for ti, a, b in ring:
            alpha, e1 = _corner(mesh, vi, a, b)
            thetas.append(acc + _angle_in_face(mesh.normal[ti], e1, tau_t[ti]))
            acc += alpha
        big_theta = acc
        turning = 0.0
        for k in range(len(thetas)):
            nxt = thetas[k + 1] if k + 1 < len(thetas) else thetas[0] + big_theta
            d = _wrap(nxt - thetas[k])
            if abs(d) > 0.9 * math.pi:
                ambiguous += 1
            turning += d
        val = (turning + TWO_PI - big_theta) / TWO_PI
        r = int(round(val))
        if abs(val - r) > 1e-6:
            raise ArithmeticError("non-integer index %.6f at vertex %d" % (val, vi))
        idx[vi] = r
    return idx, ambiguous


def _flat_ring(mesh, vi, tau_t):
    """Faces around vi laid flat by the cone map: centroid positions and
    vectors in a plane, with angles scaled by 2 pi / Theta."""
    ring = mesh.ring(vi)
    corners = [_corner(mesh, vi, a, b) for _, a, b in ring]
    big_theta = sum(c[0] for c in corners)
    s = TWO_PI / big_theta
    pts, vecs, acc = [], [], 0.0
    p0 = mesh.v[vi]
    for (ti, a, b), (alpha, e1) in zip(ring, corners):
        n = mesh.normal[ti]
        c = mesh.centroid[ti] - p0
        r = np.linalg.norm(c)
        pa = (acc + _angle_in_face(n, e1, c)) * s
        va = (acc + _angle_in_face(n, e1, tau_t[ti])) * s
        vm = np.linalg.norm(tau_t[ti])
        pts.append((r * math.cos(pa), r * math.sin(pa)))
        vecs.append((vm * math.cos(va), vm * math.sin(va)))
        acc += alpha
    return np.asarray(pts), np.asarray(vecs)


def _fit(p, u):
    """Least-squares u = J p + b; returns (det, trace, swirl), swirl being
    |Im lambda| / |Re lambda| (0 for real eigenvalues)."""
    a = np.zeros((2 * len(p), 6))
    a[0::2, 0:2] = p
    a[0::2, 4] = 1.0
    a[1::2, 2:4] = p
    a[1::2, 5] = 1.0
    sol, *_ = np.linalg.lstsq(a, u.reshape(-1), rcond=None)
    j = np.array([[sol[0], sol[1]], [sol[2], sol[3]]])
    det = float(np.linalg.det(j))
    tr = float(np.trace(j))
    disc = tr * tr - 4.0 * det
    swirl = math.sqrt(-disc) / abs(tr) if disc < 0 and tr != 0 else (math.inf if disc < 0 else 0.0)
    return det, tr, swirl


def _patch(mesh, vi, tau_t, rings):
    """Faces touching the vertices within rings - 1 edges of vi, projected on
    the tangent plane at vi (smooth surface only)."""
    seen, front = {vi}, {vi}
    for _ in range(rings - 1):
        nxt = set()
        for w in front:
            for ti in mesh.vt[w]:
                nxt.update(int(x) for x in mesh.t[ti])
        front = nxt - seen
        seen |= nxt
    faces = sorted({ti for w in seen for ti in mesh.vt[w]})
    n = np.mean(mesh.normal[mesh.vt[vi]], axis=0)
    n /= np.linalg.norm(n)
    e1 = mesh.centroid[mesh.vt[vi][0]] - mesh.v[vi]
    e1 -= np.dot(e1, n) * n
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    d = mesh.centroid[faces] - mesh.v[vi]
    vec = tau_t[faces]
    return (np.stack([d @ e1, d @ e2], axis=1), np.stack([vec @ e1, vec @ e2], axis=1))


def classify(mesh, vi, tau_t, on_edge, rings=3):
    """(det, trace, swirl) of the linear fit around vi. Off an edge the fit
    uses the faces within `rings` rings on the tangent plane; on a sharp edge,
    where the field jumps from face to face, only the first ring laid flat by
    the cone map, and the swirl is not used."""
    if on_edge:
        det, tr, _ = _fit(*_flat_ring(mesh, vi, tau_t))
        return det, tr, 0.0
    return _fit(*_patch(mesh, vi, tau_t, rings))


def wall_topology(vertices, faces, tau, *, ref_length=1.0, origin=(0.0, 0.0, 0.0),
                  euler_characteristic=2, basis="closed body, one piece, no holes",
                  surface=None, statistic="instantaneous", merge_distance=None,
                  sharp_edge_deg=30.0, focus_swirl_min=0.25, sampling="cell",
                  length_suffix="D", window=None):
    """The wall_topology block for features.json, as a dict, and a dict of
    diagnostics that stays out of the capsule.

    statistic is a name of SPEC 4.2.2; any other than instantaneous needs its
    span in window, a dict with window_iterations or window_tU_over_<L> and
    n_windows, written into the block. length_suffix names the reference
    length of the case (D, c, L...): the positions are x_<L>, y_<L>, z_<L>
    and the cancelling distance merge_distance_<L>."""
    if statistic not in STATISTICS:
        raise ValueError("statistic %r is not a name of SPEC 4.2.2" % (statistic,))
    if statistic != "instantaneous" and not window:
        raise ValueError("statistic %r needs its span in window" % statistic)
    if sampling not in ("cell", "node"):
        raise ValueError("sampling is 'cell' or 'node'")
    tris, owner = triangulate(faces)
    mesh = SurfaceMesh(vertices, tris)
    # polygon normal: area-weighted mean of its triangles
    a3, b3, c3 = (mesh.v[mesh.t[:, k]] for k in range(3))
    poly_n = np.zeros((len(faces), 3))
    np.add.at(poly_n, owner, np.cross(b3 - a3, c3 - a3))
    poly_n /= np.linalg.norm(poly_n, axis=1)[:, None]
    if sampling == "node":
        # The solver's value at its nodes, read per face: each face projects
        # the values at its own corners on its plane and averages them, since a
        # node on a sharp edge has no single normal. tau is either one vector
        # per vertex, (V, 3), or the values each face reads at its own corners,
        # one (k, 3) array per face in the order of the face's vertices. The
        # second form is for a solver that writes, at a node shared by several
        # surfaces, one value per surface: each face reads its own surface's
        # value and the surfaces are not averaged. The traction carries the
        # pressure, normal to its own surface: on its own face the projection
        # removes it, while averaged with a neighbour's across a sharp edge it
        # falls in this face's plane and would count as friction.
        arr = np.asarray(tau, dtype=float) if not isinstance(tau, (list, tuple)) else None
        if arr is not None and arr.ndim == 2:
            if len(arr) != len(mesh.v):
                raise ValueError("sampling 'node' with a (V, 3) array needs one vector per vertex")
            corner_vals = [arr[np.asarray(f, dtype=np.int64)] for f in faces]
        else:
            corner_vals = [np.asarray(c, dtype=float) for c in (tau if arr is None else arr)]
            if len(corner_vals) != len(faces) or any(len(c) != len(f) for c, f in zip(corner_vals, faces)):
                raise ValueError("sampling 'node' per face needs, for each face, one vector per corner")
        face_tau = np.empty((len(faces), 3))
        for k, (cv, n) in enumerate(zip(corner_vals, poly_n)):
            face_tau[k] = (cv - (cv @ n)[:, None] * n).mean(axis=0)
    else:
        face_tau = np.asarray(tau, dtype=float)
        if len(face_tau) != len(faces):
            raise ValueError("sampling 'cell' needs one vector per face")
    tau = face_tau[owner]
    tau_t = tau - np.sum(tau * mesh.normal, axis=1)[:, None] * mesh.normal
    # Magnitude per mesh face, on the face's own plane: what tau_over_max reads,
    # so that it does not depend on how a polygon is cut into triangles.
    face_mag = np.linalg.norm(
        face_tau - np.sum(face_tau * poly_n, axis=1)[:, None] * poly_n, axis=1)
    top = int(np.argmax(face_mag))  # the first, where several faces hold it
    tmax = float(face_mag[top])
    if tmax == 0.0:
        raise ValueError("the wall shear stress is zero everywhere")
    edge_len = float(np.median([np.linalg.norm(mesh.v[i] - mesh.v[j]) for (i, j) in mesh.he]))
    if merge_distance is None:
        merge_distance = 2.5 * edge_len / ref_length
    md = merge_distance * ref_length

    idx, ambiguous = vertex_indices(mesh, tau_t)
    sharp = mesh.sharp_vertices(sharp_edge_deg)
    sing = np.nonzero(idx)[0]

    # Pair cancellation: each unit of index is a token at its vertex. The
    # closest pair of opposite sign within merge_distance is removed, then the
    # next, until none is left. Tokens of the same sign are never joined, so
    # neighbouring points of one kind stay apart however close they are.
    tokens = []
    for vi in sing:
        sgn = 1 if idx[vi] > 0 else -1
        tokens.extend([(int(vi), sgn)] * abs(int(idx[vi])))
    alive = [True] * len(tokens)
    pairs = []
    pos = mesh.v[[t[0] for t in tokens]] if tokens else np.zeros((0, 3))
    for i in range(len(tokens)):
        d = np.linalg.norm(pos[i + 1:] - pos[i], axis=1)
        for j in np.nonzero(d <= md)[0]:
            j = i + 1 + int(j)
            if tokens[i][1] != tokens[j][1]:
                pairs.append((float(d[j - i - 1]), i, j))
    pairs.sort()
    cancelled = 0
    for _, i, j in pairs:
        if alive[i] and alive[j]:
            alive[i] = alive[j] = False
            cancelled += 1
    groups = {}
    for k, (vi, sgn) in enumerate(tokens):
        if alive[k]:
            groups.setdefault(vi, []).append(sgn)

    # Closest pair of opposite sign among the points left. Closer than twice
    # merge_distance, that distance is not below half their spacing (SPEC 4.5.1).
    left = [(mesh.v[vi], sum(signs)) for vi, signs in groups.items()]
    closest = min((float(np.linalg.norm(p - q)) for p, i in left if i > 0
                   for q, j in left if j < 0), default=None)
    if closest is not None and closest < 2.0 * md:
        sys.stderr.write(
            "wall_topology: warning: two points of opposite sign are %.4g %s apart, less "
            "than twice merge_distance (%.4g); read the count again with a smaller one\n"
            % (closest / ref_length, length_suffix, merge_distance))

    # local skin-friction magnitude at a vertex: mean over the mesh faces that
    # meet there, each once, however many of its triangles touch the vertex
    def local_mag(vi):
        return float(np.mean(face_mag[np.unique(owner[mesh.vt[vi]])]))

    points, degenerate, disagree = [], 0, 0
    for rep, signs in groups.items():
        s = int(sum(signs))
        det, tr, swirl = classify(mesh, rep, tau_t, bool(sharp[rep]))
        if abs(s) >= 2:
            degenerate += 1
            kind = "degenerate"
        elif s == -1:
            kind = "saddle"
        else:
            kind = "focus" if swirl > focus_swirl_min else "node"
        fit_agrees = (det < 0) == (s < 0)
        if not fit_agrees:
            disagree += 1
        x = (mesh.v[rep] - np.asarray(origin)) / ref_length
        pt = {"kind": kind}
        if kind in ("node", "focus"):
            pt["role"] = "attachment" if tr > 0 else "separation"
        pt.update({"x_" + length_suffix: round(float(x[0]), 6),
                   "y_" + length_suffix: round(float(x[1]), 6),
                   "z_" + length_suffix: round(float(x[2]), 6), "index": s,
                   "on_edge": bool(sharp[rep]),
                   "tau_over_max": round(local_mag(rep) / tmax, 6)})
        if not fit_agrees:
            pt["fit_disagrees"] = True
        points.append(pt)

    points.sort(key=lambda p: (p["kind"], p.get("role", ""), p["x_" + length_suffix],
                               p["y_" + length_suffix], p["z_" + length_suffix]))
    counts = {"nodes": sum(p["kind"] == "node" for p in points),
              "foci": sum(p["kind"] == "focus" for p in points),
              "saddles": sum(p["kind"] == "saddle" for p in points),
              "on_edge": sum(p["on_edge"] for p in points)}
    if degenerate:
        counts["degenerate"] = degenerate
    index_sum = int(sum(p["index"] for p in points))
    # Where the friction that divides every tau_over_max was read: the centre
    # of its face, and whether the face touches a sharp edge (SPEC 4.2.2).
    top_at = (mesh.v[list(faces[top])].mean(axis=0) - np.asarray(origin)) / ref_length
    block = {
        "surface": list(surface) if surface else [],
        "field": "wall_shear_stress",
        "statistic": statistic,
    }
    if window:
        block.update(window)
    block.update({
        "sampling": sampling,
        "euler_characteristic": euler_characteristic,
        "basis": basis,
        "points": points,
        "counts": counts,
        "index_sum": index_sum,
        "cancelled_pairs": cancelled,
        "tau_max_at": {axis + "_" + length_suffix: round(float(c), 6) + 0.0
                       for axis, c in zip("xyz", top_at)},
        "tau_max_singular": bool(any(sharp[v] for v in faces[top])),
        "thresholds": {"merge_distance_" + length_suffix: round(merge_distance, 6),
                       "sharp_edge_deg": sharp_edge_deg,
                       "focus_swirl_min": focus_swirl_min},
        "edge_convention": ("index by winding over the unfolded cone of faces at each "
                            "vertex; on a sharp edge only nodes and saddles"),
    })
    diagnostics = {"mesh_euler": mesh.euler,
                        "vertex_index_sum": int(idx.sum()),
                        "singular_vertices": int(len(sing)),
                        "fit_disagreements": disagree,
                        "ambiguous_steps": ambiguous,
                        "faces": int(len(faces)),
                        "median_edge_D": round(edge_len / ref_length, 6)}
    return block, diagnostics


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("npz", help="npz with vertices (N,3), faces (M,k) and tau (M,3)")
    ap.add_argument("--ref-length", type=float, default=1.0)
    ap.add_argument("--euler", type=int, default=2)
    ap.add_argument("--basis", default="closed body, one piece, no holes")
    ap.add_argument("--merge-distance", type=float, default=None)
    ap.add_argument("--length-suffix", default="D",
                    help="name of the reference length: x_<L>, merge_distance_<L>")
    args = ap.parse_args(argv)
    d = np.load(args.npz)
    block, diag = wall_topology(d["vertices"], d["faces"], d["tau"], ref_length=args.ref_length,
                                euler_characteristic=args.euler, basis=args.basis,
                                merge_distance=args.merge_distance,
                                length_suffix=args.length_suffix)
    json.dump(block, sys.stdout, indent=2)
    sys.stdout.write("\n")
    json.dump(diag, sys.stderr)
    sys.stderr.write("\n")
    # The index sum equals the characteristic of a closed mesh by construction:
    # a mismatch means the mesh is not the body that --basis declares.
    return 0 if block["index_sum"] == block["euler_characteristic"] else 1


if __name__ == "__main__":
    sys.exit(main())
