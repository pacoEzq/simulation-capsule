#!/usr/bin/env python3
"""pod_modes.py -- POD of the t9 snapshots to the T9 modes contract (capsule modes/).

Input snapshots are written by t9/ExportSnapshots.java (format checked by
t9/tools/check_snapshot.py): '#' comment lines ('# t*U_inf/D = <t>', '# grid: nodes NX x NY, ...',
...), a header x_D,y_D,u_over_U,v_over_U,omega_D_over_U, one row per grid node outside the body,
the same node set in every file, plus snapshot_index.csv (file,step,tU_D). The parsed fields are
cached as float32 .npy under --out/cache (float32 holds the %.6g values exactly) and reused while
the index and the file sizes and times are unchanged.

Window: the upward crossings of the reference signal (--reference, --reference-columns time,value;
time in tU_D) about its mean over the search range of --signals-json are placed by linear
interpolation; the first and last must agree with window_tU_over_L to 1e-3 and their count with
n_periods, or the run stops. The published window, the cycle ends and phase 0 are those of
signals.json; the interior crossings bound the cycles.

Decomposition: fluctuation q = (u', v') about the mean over the samples t0 <= t < t1. Inner product
<f, g> = mean over the used nodes of f_u g_u + f_v g_v. Snapshot method on the n x n correlation
C = X X^T / (n N); eigenpairs (lambda_k, w_k); a_k = sqrt(n lambda_k) w_k (units of U),
m_k = X^T a_k / (n lambda_k), so <m_k, m_k> = 1, energy_k = var(a_k) = lambda_k and
sum_k lambda_k = trace C = total_energy = mean over nodes of u_rms^2 + v_rms^2.

Frequency: c_kj = (1/T) int_t0^t1 a_k(t) exp(-2 pi i j (t - t0) / T) dt, trapezoid over the window
samples plus t0 and t1 (a_k interpolated linearly there; snapshots outside the window are projected
on the modes for that and for the phase interpolation), j = 1 .. 4 n_periods; st_bin = argmax |c_kj|.

Gauge: a pair is two consecutive modes with the same st_bin and energies within 20 %; it is rotated
so that a_k crosses zero upward at phase 0 (c at st_bin negative imaginary) and a_k+1 lags it by a
quarter of its own period (c negative real). A single mode is signed so that its value of largest
magnitude among the tabulated station values is positive.

Outputs: --out/modes/{modes.json, coefficients.csv, modes_<station>.csv}; work tables for rendering
under --out/render (mode_<kk>.csv for the drawn modes, phase_mean_p00.csv and phase_mean_p25.csv of
omega_D_over_U), full grid, columns X,Y,Z (metres, D from --D),x_D,y_D,values, no comment lines.

Python 3.6, numpy 1.19, standard library.
"""

import argparse
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_snapshot import parse_grid_from_comments  # noqa: E402

FIELDS = ("x_D", "y_D", "u_over_U", "v_over_U", "omega_D_over_U")
TUD_RE = re.compile(r"#\s*t\*U_inf/D\s*=\s*([-+0-9.eE]+)")
CACHE_VERSION = "pod_modes-cache-1"
CHUNK = 2048
WINDOW_TOL = 1e-3
TIME_TOL = 1e-5
PAIR_TOL = 0.2
SIG_REL = 1e-12          # eigenvalues below SIG_REL * lambda_1 are treated as zero
MODES_TO = 0.999


def die(msg):
    raise SystemExit("pod_modes: " + msg)


def fmt3(x):
    s = "%.3f" % x
    return "0.000" if s == "-0.000" else s


def g6(x):
    return "%.6g" % x


# ----------------------------------------------------------------------------- small readers

def read_table(path, what):
    if not os.path.isfile(path):
        die("%s not found: %s" % (what, os.path.basename(path)))
    comments, header, rows = [], None, []
    with open(path) as f:
        for n, line in enumerate(f, 1):
            s = line.rstrip("\r\n")
            if header is None and s.startswith("#"):
                comments.append(s)
                continue
            if s.strip() == "":
                continue
            cells = [c.strip() for c in s.split(",")]
            if header is None:
                header = cells
                continue
            if len(cells) != len(header):
                die("%s line %d has %d fields, header has %d"
                    % (os.path.basename(path), n, len(cells), len(header)))
            rows.append(cells)
    if header is None:
        die("%s has no header row" % os.path.basename(path))
    return comments, header, rows


def column(header, rows, name, what):
    if name not in header:
        die("%s has no column %s (columns: %s)" % (what, name, ",".join(header)))
    i = header.index(name)
    try:
        return np.array([float(r[i]) for r in rows])
    except ValueError:
        die("%s column %s is not numeric" % (what, name))


def upward_crossings(t, s, search):
    """Upward zero crossings of s - mean(s over search), linear in time, inside search."""
    a, b = search
    inr = (t >= a) & (t <= b)
    if inr.sum() < 2:
        die("reference signal has fewer than 2 samples in the search range %g to %g" % (a, b))
    f = s - s[inr].mean()
    i = np.nonzero((f[:-1] < 0.0) & (f[1:] >= 0.0))[0]
    c = t[i] - f[i] * (t[i + 1] - t[i]) / (f[i + 1] - f[i])
    return c[(c >= a) & (c <= b)]


def read_reference(path, cols):
    names = [c.strip() for c in cols.split(",")]
    if len(names) != 2:
        die("--reference-columns takes two names, time (tU_D) and value: %r" % cols)
    _, header, rows = read_table(path, "reference")
    t = column(header, rows, names[0], "reference")
    s = column(header, rows, names[1], "reference")
    if np.any(np.diff(t) <= 0):
        die("reference time column %s is not strictly increasing" % names[0])
    return t, s, names[1]


def window_from_reference(signals, t, s):
    for key in ("search_tU_over_L", "window_tU_over_L", "n_periods", "reference"):
        if key not in signals:
            die("signals.json has no %s" % key)
    t0, t1 = [float(x) for x in signals["window_tU_over_L"]]
    n_periods = int(signals["n_periods"])
    c = upward_crossings(t, s, [float(x) for x in signals["search_tU_over_L"]])
    if len(c) < 2:
        die("fewer than two upward crossings of the reference in the search range")
    d0, d1 = c[0] - t0, c[-1] - t1
    if abs(d0) > WINDOW_TOL or abs(d1) > WINDOW_TOL:
        die("crossings %.6f to %.6f differ from window_tU_over_L %.6f to %.6f by %.2e, %.2e (> %g)"
            % (c[0], c[-1], t0, t1, d0, d1, WINDOW_TOL))
    if len(c) - 1 != n_periods:
        die("%d cycles between the crossings in the search range, signals.json says n_periods %d"
            % (len(c) - 1, n_periods))
    cyc = c.copy()
    cyc[0], cyc[-1] = t0, t1
    return t0, t1, n_periods, cyc, max(abs(d0), abs(d1))


# ----------------------------------------------------------------------------- snapshots + cache

def read_index(snap_dir):
    _, header, rows = read_table(os.path.join(snap_dir, "snapshot_index.csv"), "snapshot index")
    if header != ["file", "step", "tU_D"]:
        die("snapshot_index.csv header is not file,step,tU_D")
    if not rows:
        die("snapshot_index.csv has no rows")
    names = [r[0] for r in rows]
    times = np.array([float(r[2]) for r in rows])
    if len(times) < 3 or np.any(np.diff(times) <= 0):
        die("snapshot_index.csv: tU_D not strictly increasing (or fewer than 3 rows)")
    dt = np.diff(times)
    every = float(dt[0])
    if np.max(np.abs(dt - every)) > TIME_TOL:
        die("snapshot_index.csv: tU_D spacing not constant (worst deviation %.2e)"
            % np.max(np.abs(dt - every)))
    return names, times, every


def parse_snapshot(path):
    with open(path) as f:
        text = f.read()
    pos, comments = 0, []
    while text.startswith("#", pos):
        end = text.find("\n", pos)
        if end < 0:
            die("%s: no header row" % os.path.basename(path))
        comments.append(text[pos:end].rstrip("\r"))
        pos = end + 1
    end = text.find("\n", pos)
    if end < 0:
        die("%s: no data rows" % os.path.basename(path))
    header = [c.strip() for c in text[pos:end].split(",")]
    body = text[end + 1:].strip().replace("\r", "")
    nlines = body.count("\n") + 1
    data = np.fromstring(body.replace("\n", ","), dtype=np.float64, sep=",")
    if data.size != nlines * len(header):
        die("%s: %d values parsed, %d rows x %d columns expected (blank line, bad number or"
            " short row)" % (os.path.basename(path), data.size, nlines, len(header)))
    data = data.reshape(nlines, len(header))
    if not np.all(np.isfinite(data)):
        die("%s: NaN or infinite value" % os.path.basename(path))
    tud = None
    for c in comments:
        m = TUD_RE.search(c)
        if m:
            tud = float(m.group(1))
    return comments, header, data, tud


def node_indices(xy, grid):
    x0, x1, y0, y1, nx, ny, k = grid
    dx, dy = (x1 - x0) / (nx - 1), (y1 - y0) / (ny - 1)
    fx, fy = (xy[:, 0] - x0) / dx, (xy[:, 1] - y0) / dy
    ix, iy = np.rint(fx).astype(int), np.rint(fy).astype(int)
    if np.max(np.abs(fx - ix)) > 0.01 or np.max(np.abs(fy - iy)) > 0.01:
        die("snapshot nodes are off the declared grid lattice")
    if ix.min() < 0 or ix.max() >= nx or iy.min() < 0 or iy.max() >= ny:
        die("snapshot nodes outside the declared grid")
    lut = -np.ones((nx, ny), dtype=int)
    lut[ix, iy] = np.arange(len(ix))
    if (lut >= 0).sum() != len(ix):
        die("duplicate snapshot nodes")
    if nx * ny - len(ix) != k:
        die("grid comment says %d nodes in the body, %d are absent" % (k, nx * ny - len(ix)))
    return ix, iy, lut, dx, dy


def load_snapshots(snap_dir, cache_dir, log):
    names, times, every = read_index(snap_dir)
    stats = []
    for n in names:
        p = os.path.join(snap_dir, n)
        if not os.path.isfile(p):
            die("snapshot_index.csv lists a missing file: %s" % n)
        st = os.stat(p)
        stats.append([n, int(st.st_size), int(st.st_mtime)])
    meta_path = os.path.join(cache_dir, "meta.json")
    state = "rebuilt"
    meta = None
    if os.path.isfile(meta_path):
        with open(meta_path) as f:
            meta = json.load(f)
        if meta.get("version") != CACHE_VERSION or meta.get("files") != stats:
            os.remove(meta_path)
            meta = None
        else:
            state = "hit"
    if meta is None:
        os.makedirs(cache_dir, exist_ok=True)
        comments, header, d0, tud0 = parse_snapshot(os.path.join(snap_dir, names[0]))
        miss = [c for c in FIELDS if c not in header]
        if miss:
            die("%s: header lacks %s" % (names[0], ",".join(miss)))
        ci = [header.index(c) for c in FIELDS]
        grid = parse_grid_from_comments(comments)
        if grid is None:
            die("%s: no '# grid: nodes ...' comment" % names[0])
        xy = d0[:, ci[:2]].copy()
        nn, nf = xy.shape[0], len(names)
        arr = [np.lib.format.open_memmap(os.path.join(cache_dir, c + ".npy"), mode="w+",
                                         dtype=np.float32, shape=(nf, nn)) for c in "uvw"]
        for j, n in enumerate(names):
            if j == 0:
                hj, d, tud = header, d0, tud0
            else:
                _, hj, d, tud = parse_snapshot(os.path.join(snap_dir, n))
            if hj != header:
                die("%s: header differs from %s" % (n, names[0]))
            if d.shape[0] != nn or not np.array_equal(d[:, ci[:2]], xy):
                die("%s: node set differs from %s" % (n, names[0]))
            if tud is None or abs(tud - times[j]) > TIME_TOL:
                die("%s: '# t*U_inf/D' %s does not match the index %.6f" % (n, tud, times[j]))
            for a, c in zip(arr, ci[2:]):
                a[j] = d[:, c]
            if (j + 1) % 200 == 0:
                log("pod_modes: parsed %d of %d snapshots" % (j + 1, nf))
        for a in arr:
            a.flush()
        del arr
        np.save(os.path.join(cache_dir, "xy.npy"), xy)
        meta = {"version": CACHE_VERSION, "grid": list(grid), "n_nodes": int(nn), "files": stats}
        with open(meta_path + ".tmp", "w") as f:
            json.dump(meta, f)
        os.replace(meta_path + ".tmp", meta_path)
    U, V, Wz = [np.load(os.path.join(cache_dir, c + ".npy"), mmap_mode="r") for c in "uvw"]
    xy = np.load(os.path.join(cache_dir, "xy.npy"))
    if U.shape != (len(names), xy.shape[0]):
        die("cache shape %s does not match %d snapshots x %d nodes; delete the cache"
            % (U.shape, len(names), xy.shape[0]))
    g = meta["grid"]
    grid = (float(g[0]), float(g[1]), float(g[2]), float(g[3]), int(g[4]), int(g[5]), int(g[6]))
    log("pod_modes: %d snapshots x %d nodes, cache %s" % (len(names), xy.shape[0], state))
    return {"times": times, "every": every, "U": U, "V": V, "W": Wz, "xy": xy, "grid": grid,
            "cache": state}


# ----------------------------------------------------------------------------- decomposition

def chunks(n):
    for c0 in range(0, n, CHUNK):
        yield c0, min(n, c0 + CHUNK)


def correlation(U, V, i0, i1):
    nt, nn = i1 - i0, U.shape[1]
    mean_u, mean_v = np.empty(nn), np.empty(nn)
    var_u, var_v = np.empty(nn), np.empty(nn)
    G = np.zeros((nt, nt))
    for c0, c1 in chunks(nn):
        for A, mean, var in ((U, mean_u, var_u), (V, mean_v, var_v)):
            X = np.asarray(A[i0:i1, c0:c1], dtype=np.float64)
            mean[c0:c1] = X.mean(axis=0)
            X -= mean[c0:c1]
            var[c0:c1] = (X * X).mean(axis=0)
            G += X.dot(X.T)
    G /= nt * nn
    return mean_u, mean_v, var_u, var_v, G


def modes_and_projection(U, V, i0, i1, mean_u, mean_v, lam, Wv, n_sig, K):
    """Modes 1..K, the projection of every snapshot on them, and the full-rank rms."""
    nf, nn = U.shape
    nt = i1 - i0
    Ws = Wv[:, :n_sig]
    scale = 1.0 / np.sqrt(nt * lam[:K])
    Mu, Mv = np.empty((nn, K)), np.empty((nn, K))
    rms2_u, rms2_v = np.empty(nn), np.empty(nn)
    a_all = np.zeros((nf, K))
    for c0, c1 in chunks(nn):
        for A, mean, M, rms2 in ((U, mean_u, Mu, rms2_u), (V, mean_v, Mv, rms2_v)):
            X = np.asarray(A[:, c0:c1], dtype=np.float64)
            X -= mean[c0:c1]
            Y = Ws.T.dot(X[i0:i1])                     # n_sig x chunk, Y_k = w_k^T X
            rms2[c0:c1] = (Y * Y).sum(axis=0) / nt    # sum_k lambda_k m_k^2
            M[c0:c1] = (Y[:K] * scale[:, None]).T      # m_k = X^T w_k / sqrt(nt lambda_k)
            a_all += X.dot(M[c0:c1])
    a_all /= nn
    return Mu, Mv, a_all, rms2_u, rms2_v


def fourier(times, a_all, t0, t1, i0, i1, jmax):
    tq = np.concatenate([[t0], times[i0:i1], [t1]])
    aq = np.empty((len(tq), a_all.shape[1]))
    for k in range(a_all.shape[1]):
        aq[:, k] = np.interp(tq, times, a_all[:, k])
    T = t1 - t0
    tau = tq - t0
    dt = np.diff(tau)
    w = np.zeros(len(tau))
    w[:-1] += 0.5 * dt
    w[1:] += 0.5 * dt
    j = np.arange(1, jmax + 1)
    E = np.exp(-2j * np.pi * np.outer(j, tau) / T)
    return E.dot(w[:, None] * aq) / T                 # jmax x K


def rotate(cols, R, arrays):
    for X in arrays:
        X[:, cols] = X[:, cols].dot(R.T)


def gauge_pair(k, b, C, arrays):
    c1, c2 = C[b - 1, k], C[b - 1, k + 1]
    p = np.array([c1.real, c2.real])
    q = np.array([c1.imag, c2.imag])
    if np.hypot(*p) < 1e-9 * max(abs(c1), abs(c2)):
        r = -q / np.hypot(*q)
    else:
        r = np.array([-p[1], p[0]]) / np.hypot(*p)
        if r.dot(q) > 0:
            r = -r
    R = np.array([[r[0], r[1]], [-r[1], r[0]]])
    rotate([k, k + 1], R, arrays + [C])
    if C[b - 1, k + 1].real > 0:
        for X in arrays + [C]:
            X[:, k + 1] *= -1
    c1, c2 = C[b - 1, k], C[b - 1, k + 1]
    lag = ((np.angle(c1) - np.angle(c2)) / (2 * np.pi)) % 1.0
    return float(lag), float(np.angle(c1))


def symmetry(Mv_k, mirror, valid):
    if valid is None:
        return None, None
    v = Mv_k[valid]
    vm = Mv_k[mirror[valid]]
    ne = np.sqrt(np.sum((0.5 * (v + vm)) ** 2))
    no = np.sqrt(np.sum((0.5 * (v - vm)) ** 2))
    tot = np.hypot(ne, no)
    if tot == 0:
        return None, None
    return ("even" if ne >= no else "odd"), float(min(ne, no) / tot)


def wavelength(m1, m2, ix, iy, lut, nx, dx):
    z = m1 + 1j * m2
    amp = np.abs(z)
    left = np.where(ix > 0, lut[np.maximum(ix - 1, 0), iy], -1)
    right = np.where(ix < nx - 1, lut[np.minimum(ix + 1, nx - 1), iy], -1)
    sel = (amp > 0.5 * amp.max()) & (left >= 0) & (right >= 0)
    if not np.any(sel):
        return None
    dphi = np.angle(z[right[sel]] * np.conj(z[left[sel]]))
    with np.errstate(divide="ignore"):
        lam = 2 * np.pi * 2 * dx / np.abs(dphi)
    return float(np.median(lam))


def bilinear(x, y, grid, lut):
    x0, x1, y0, y1, nx, ny, _ = grid
    dx, dy = (x1 - x0) / (nx - 1), (y1 - y0) / (ny - 1)
    fx, fy = (x - x0) / dx, (y - y0) / dy
    if fx < -1e-9 or fy < -1e-9 or fx > nx - 1 + 1e-9 or fy > ny - 1 + 1e-9:
        die("probe at (%g, %g) is outside the snapshot grid" % (x, y))
    i, j = min(int(math.floor(fx + 1e-9)), nx - 2), min(int(math.floor(fy + 1e-9)), ny - 2)
    tx, ty = min(max(fx - i, 0.0), 1.0), min(max(fy - j, 0.0), 1.0)
    out = []
    for di, dj, w in ((0, 0, (1 - tx) * (1 - ty)), (1, 0, tx * (1 - ty)),
                      (0, 1, (1 - tx) * ty), (1, 1, tx * ty)):
        if w < 1e-12:
            continue
        n = lut[i + di, j + dj]
        if n < 0:
            die("probe at (%g, %g) needs a grid node inside the body" % (x, y))
        out.append((int(n), w))
    return out


# ----------------------------------------------------------------------------- run

def build_units(K, st_bin, lam, total, stop):
    units, k = [], 0
    while k < K:
        if (k + 1 < K and st_bin[k] == st_bin[k + 1]
                and lam[k] - lam[k + 1] <= PAIR_TOL * lam[k]):
            units.append((k, k + 1))
        else:
            units.append((k,))
        k += len(units[-1])
        if lam[:k].sum() / total >= stop:
            break
    return units


def take_units(units, lam, total, to):
    out = []
    for u in units:
        out.append(u)
        if lam[:u[-1] + 1].sum() / total >= to:
            return out
    die("the modes up to cumulative %g do not reach %g" % (MODES_TO, to))


def parse_probes(items):
    probes = []
    for it in items:
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*$", it)
        if not m:
            die("--probe takes NAME=x_D,y_D: %r" % it)
        probes.append((m.group(1), float(m.group(2)), float(m.group(3))))
    return probes


def run(args, log=print):
    if not (0 < args.tabulate_to <= args.draw_to <= MODES_TO):
        die("need 0 < --tabulate-to <= --draw-to <= %g" % MODES_TO)
    out_modes = os.path.join(args.out, "modes")
    out_render = os.path.join(args.out, "render")
    cache_dir = os.path.join(args.out, "cache")

    # window
    with open(args.signals_json) as f:
        signals = json.load(f)
    tr, sr, ref_name = read_reference(args.reference, args.reference_columns)
    t0, t1, n_periods, cyc, wdev = window_from_reference(signals, tr, sr)
    reference = signals["reference"]
    T = t1 - t0
    log("pod_modes: window %.6f to %.6f, %d periods, crossings within %.1e" % (t0, t1, n_periods, wdev))

    # snapshots
    S = load_snapshots(args.snapshots, cache_dir, log)
    times, U, V = S["times"], S["U"], S["V"]
    grid = S["grid"]
    x0, x1, y0, y1, nx, ny, nbody = grid
    ix, iy, lut, dx, dy = node_indices(S["xy"], grid)
    nn = S["xy"].shape[0]
    sel = np.nonzero((times >= t0) & (times < t1))[0]
    if len(sel) < 4:
        die("fewer than 4 snapshots in the window")
    i0, i1 = int(sel[0]), int(sel[-1]) + 1
    nt = i1 - i0
    if times[0] > t0 or times[-1] < t1:
        die("snapshots cover tU_D %.6f to %.6f, the window needs %.6f to %.6f (ends included)"
            % (times[0], times[-1], t0, t1))

    # pass 1: mean, rms, correlation
    mean_u, mean_v, var_u, var_v, G = correlation(U, V, i0, i1)
    total = float((var_u.sum() + var_v.sum()) / nn)
    lam, Wv = np.linalg.eigh(G)
    order = np.argsort(lam)[::-1]
    lam, Wv = lam[order], Wv[:, order]
    if abs(lam.sum() - total) > 1e-9 * total:
        die("self-check: sum of eigenvalues %.12g != total_energy %.12g" % (lam.sum(), total))
    lam = np.clip(lam, 0.0, None)
    n_sig = int(np.sum(lam > SIG_REL * lam[0]))
    cum = np.cumsum(lam) / total
    k999 = int(np.searchsorted(cum, MODES_TO)) + 1
    K = min(k999 + 1, n_sig)
    if K < 2:
        die("fewer than two significant modes")

    # pass 2: modes, projection, full-rank closure
    Mu, Mv, a_all, rms2_u, rms2_v = modes_and_projection(U, V, i0, i1, mean_u, mean_v, lam, Wv,
                                                         n_sig, K)
    a_win = Wv[:, :K] * np.sqrt(nt * lam[:K])
    dproj = float(np.max(np.abs(a_all[i0:i1] - a_win)) / np.max(np.abs(a_win)))
    if dproj > 1e-7:
        die("self-check: projected coefficients differ from the eigenvectors by %.2e" % dproj)
    full = max(float(np.max(np.abs(np.sqrt(rms2_u) - np.sqrt(var_u)))),
               float(np.max(np.abs(np.sqrt(rms2_v) - np.sqrt(var_v)))))
    if full > 1e-6:
        die("self-check: full-rank rms closure off by %.2e against the snapshots" % full)
    log("pod_modes: %d samples, %d significant modes, full-rank closure %.1e" % (nt, n_sig, full))

    # frequency, pairs
    jmax = 4 * n_periods
    C = fourier(times, a_all, t0, t1, i0, i1, jmax)
    st_bin = [int(np.argmax(np.abs(C[:, k]))) + 1 for k in range(K)]
    units = build_units(K, st_bin, lam, total, MODES_TO)
    pairs = [u for u in units if len(u) == 2]
    nm = units[-1][-1] + 1                       # published modes; mode nm + 1 only decides pairing
    O = (Mu[:, :nm].T.dot(Mu[:, :nm]) + Mv[:, :nm].T.dot(Mv[:, :nm])) / nn
    ortho = float(np.max(np.abs(O - np.eye(nm))))
    if ortho > 1e-6:
        die("self-check: modes not orthonormal, max |<m_i, m_j> - delta_ij| = %.2e" % ortho)
    if len(pairs) < 2:
        die("self-check: fewer than two pairs among the modes to cumulative %g (st_bin %s)"
            % (MODES_TO, st_bin[:K]))
    if st_bin[pairs[0][0]] != n_periods or st_bin[pairs[1][0]] != 2 * n_periods:
        die("self-check: st_bin of the first two pairs %d, %d, expected %d, %d"
            % (st_bin[pairs[0][0]], st_bin[pairs[1][0]], n_periods, 2 * n_periods))
    tab_units = take_units(units, lam, total, args.tabulate_to)
    draw_units = take_units(units, lam, total, args.draw_to)
    tab = [k for u in tab_units for k in u]
    drawn = [k for u in draw_units for k in u]

    # stations
    pcom, phead, prows = read_table(args.plane, "plane")
    px = column(phead, prows, "x_D", "plane")
    py = column(phead, prows, "y_D", "plane")
    tol = min(6e-4, 0.1 * dx)
    st_idx = []
    for r, (x, y) in enumerate(zip(px, py)):
        fx, fy = (x - x0) / dx, (y - y0) / dy
        i, j = int(round(fx)), int(round(fy))
        if not (0 <= i < nx and 0 <= j < ny) or abs(x - (x0 + i * dx)) > tol \
                or abs(y - (y0 + j * dy)) > tol or lut[i, j] < 0:
            die("plane node (%s, %s) is not a snapshot grid node" % (prows[r][phead.index("x_D")],
                                                                    prows[r][phead.index("y_D")]))
        st_idx.append(int(lut[i, j]))
    st_idx = np.array(st_idx)

    # gauge
    arrays = [Mu, Mv, a_all]
    gauge_log = {}
    for u in units:
        k = u[0]
        if len(u) == 2:
            gauge_log[k] = gauge_pair(k, st_bin[k], C, arrays)
        else:
            s = np.concatenate([Mu[st_idx, k], Mv[st_idx, k]])
            if s[np.argmax(np.abs(s))] < 0:
                for X in arrays + [C]:
                    X[:, k] *= -1
    # energy_k = variance of the gauged a_k over the samples; a rotation inside a pair keeps the
    # pair's sum, so the cumulative at every unit end is the eigenvalue one
    E = np.var(a_all[i0:i1], axis=0)
    esum = float(E.sum() + lam[K:].sum())
    if abs(esum - total) > 1e-9 * total:
        die("self-check: sum of energies %.12g != total_energy %.12g" % (esum, total))
    cum = np.cumsum(E) / total
    lag0 = gauge_log[pairs[0][0]][0]
    log("pod_modes: first pair, a%02d lags a%02d by %.4f of its period"
        % (pairs[0][1] + 1, pairs[0][0] + 1, lag0))

    # symmetry, wavelength
    mirror, valid = None, None
    if abs(y0 + y1) <= 1e-9 * max(1.0, abs(y1)):
        mirror = lut[ix, ny - 1 - iy]
        valid = np.nonzero(mirror >= 0)[0]
    entries = []
    for u in units:
        wl = wavelength(Mv[:, u[0]], Mv[:, u[1]], ix, iy, lut, nx, dx) if len(u) == 2 else None
        pf = float(E[list(u)].sum() / total) if len(u) == 2 else None
        for k in u:
            sym, res = symmetry(Mv[:, k], mirror, valid)
            entries.append({
                "mode": k + 1,
                "energy_fraction": float(E[k] / total),
                "cumulative": float(cum[k]),
                "st": st_bin[k] / T,
                "st_bin": st_bin[k],
                "pair": [u[0] + 1, u[1] + 1] if len(u) == 2 else None,
                "pair_energy_fraction": pf,
                "symmetry": sym,
                "symmetry_residual": res,
                "wavelength_D": wl,
            })

    # phase interpolation
    pa_com, pa_head, pa_rows = read_table(args.phase_average, "phase_average")
    phases = column(pa_head, pa_rows, "phase", "phase_average")
    P = len(phases)
    if np.max(np.abs(phases - np.arange(P) / P)) > 1e-6:
        die("phase_average.csv phases are not j / %d" % P)
    tj = cyc[:-1, None] + phases[None, :] * np.diff(cyc)[:, None]      # cycles x phases
    if tj.min() < times[0] or tj.max() > times[-1]:
        die("phase times fall outside the snapshots")
    a_ph = np.stack([np.interp(tj.ravel(), times, a_all[:, k]).reshape(tj.shape)
                     for k in range(K)], axis=2)                       # cycles x phases x K
    a_mean, a_sd = a_ph.mean(axis=0), a_ph.std(axis=0, ddof=1)

    # closures
    lt = E[tab]
    rec_u = np.sqrt((Mu[st_idx][:, tab] ** 2).dot(lt))
    rec_v = np.sqrt((Mv[st_idx][:, tab] ** 2).dot(lt))
    pu = column(phead, prows, "u_over_U_rms", "plane")
    pv = column(phead, prows, "v_over_U_rms", "plane")
    rms_diff = float(max(np.max(np.abs(rec_u - pu)), np.max(np.abs(rec_v - pv))))
    probes = {}
    for name, x, y in parse_probes(args.probe):
        sig = column(pa_head, pa_rows, name + "_v_mean", "phase_average")
        w = bilinear(x, y, grid, lut)
        mv = np.array([sum(wi * Mv[n, k] for n, wi in w) for k in tab])
        vbar = sum(wi * mean_v[n] for n, wi in w)
        rebuilt = vbar + a_mean[:, tab].dot(mv)
        var = float(np.var(sig))
        if var <= 0:
            die("%s_v_mean has no variance over the phases" % name)
        probes[name + "_v"] = {
            "x_D": x, "y_D": y,
            "share": float(np.sum(lt * mv ** 2) / var),
            "signal_share": float(1.0 - np.var(sig - rebuilt) / var),
            "max_abs_diff": float(np.max(np.abs(sig - rebuilt))),
        }
    if not probes:
        die("no --probe given")

    # outputs
    os.makedirs(out_modes, exist_ok=True)
    os.makedirs(out_render, exist_ok=True)
    kk = ["%02d" % (k + 1) for k in range(K)]
    span = "over tU/D %s to %s" % (g6(t0), g6(t1))
    files = {}

    # coefficients.csv
    st_ref = n_periods / T
    head = ["# coefficients %s | %d periods, St %.4g | %d phases | %d samples every tU/D %s |"
            " nondimensional" % (span, n_periods, st_ref, P, nt, g6(S["every"]))]
    head += [c for c in pa_com if c.startswith("# window:")]
    cols = {"phase": "j / %d, j = 0 to %d; phase 0 at each upward crossing of %s, phase j by linear"
                     " interpolation in time between samples within each cycle"
                     % (P, P - 1, reference)}
    for k in tab:
        cols["a%s_mean" % kk[k]] = ("mean over the %d cycles of the coefficient of POD mode %d at"
                                   " that phase, in units of U, interpolated linearly in time"
                                   " between samples" % (n_periods, k + 1))
        cols["a%s_sd" % kk[k]] = ("sample standard deviation over the %d cycles of the coefficient"
                                 " of POD mode %d at that phase: the spread from one cycle to the"
                                 " next" % (n_periods, k + 1))
    head += ["# column %s: %s" % (n, d) for n, d in cols.items()]
    pcol = pa_head.index("phase")
    with open(os.path.join(out_modes, "coefficients.csv"), "w", newline="\n") as f:
        f.write("\n".join(head) + "\n" + ",".join(cols) + "\n")
        for j in range(P):
            vals = []
            for k in tab:
                vals += [g6(a_mean[j, k]), g6(a_sd[j, k])]
            f.write(",".join([pa_rows[j][pcol]] + vals) + "\n")
    files["coefficients.csv"] = {"rows": P, "columns": cols}

    # modes_<station>.csv
    pbase = os.path.basename(args.plane)
    sname = "modes_" + (pbase[len("plane_"):] if pbase.startswith("plane_") else pbase)
    first = pcom[0][1:].strip().split(" | ") if pcom else []
    if len(first) < 3:
        die("plane header lacks 'plane | grid | nodes' segments")
    shead = " | ".join(first[:3] + [
        "POD modes %s of (u_over_U, v_over_U) %s, %d samples, unit mean square over %d nodes"
        % (", ".join(str(k + 1) for k in tab), span, nt, nn),
        "fields %.3f", "nondimensional"])
    scols = {"x_D": "station node, as in %s" % pbase, "y_D": "station node, as in %s" % pbase}
    for k in tab:
        scols["m%s_u" % kk[k]] = "u component of POD mode %d, grid node value, unit mean square" % (k + 1)
        scols["m%s_v" % kk[k]] = "v component of POD mode %d, grid node value, unit mean square" % (k + 1)
    xi, yi = phead.index("x_D"), phead.index("y_D")
    with open(os.path.join(out_modes, sname), "w", newline="\n") as f:
        f.write("# " + shead + "\n" + ",".join(scols) + "\n")
        for r, n in enumerate(st_idx):
            vals = []
            for k in tab:
                vals += [fmt3(Mu[n, k]), fmt3(Mv[n, k])]
            f.write(",".join([prows[r][xi], prows[r][yi]] + vals) + "\n")
    files[sname] = {"rows": len(st_idx), "columns": scols}

    # render work tables
    X, Y = S["xy"][:, 0] * args.D, S["xy"][:, 1] * args.D
    base_cols = [X, Y, np.zeros(nn), S["xy"][:, 0], S["xy"][:, 1]]
    for k in drawn:
        np.savetxt(os.path.join(out_render, "mode_%s.csv" % kk[k]),
                   np.column_stack(base_cols + [Mu[:, k], Mv[:, k]]), fmt="%.6g", delimiter=",",
                   header="X,Y,Z,x_D,y_D,m%s_u,m%s_v" % (kk[k], kk[k]), comments="")
    for ph, tag in ((0.0, "p00"), (0.25, "p25")):
        acc = np.zeros(nn)
        for c in range(n_periods):
            t = cyc[c] + ph * (cyc[c + 1] - cyc[c])
            i = min(int(np.searchsorted(times, t, side="right")) - 1, len(times) - 2)
            w = (t - times[i]) / (times[i + 1] - times[i])
            acc += (1 - w) * np.asarray(S["W"][i], dtype=np.float64) \
                + w * np.asarray(S["W"][i + 1], dtype=np.float64)
        np.savetxt(os.path.join(out_render, "phase_mean_%s.csv" % tag),
                   np.column_stack(base_cols + [acc / n_periods]), fmt="%.6g", delimiter=",",
                   header="X,Y,Z,x_D,y_D,omega_D_over_U", comments="")

    doc = {
        "method": "pod",
        "fields": ["u_over_U", "v_over_U"],
        "reference": reference,
        "window_tU_over_L": [t0, t1],
        "n_periods": n_periods,
        "samples": {"count": nt, "every_tU_over_L": float("%.9g" % S["every"]),
                    "per_period": float("%.9g" % (T / n_periods / S["every"]))},
        "region": {"x_D": [x0, x1], "y_D": [y0, y1], "grid": [nx, ny],
                   "spacing": dx if abs(dx - dy) <= 1e-9 else [dx, dy],
                   "nodes_used": nn, "nodes_in_body": nbody},
        "inner_product": "mean over the used nodes of u'^2 + v'^2 (f_u g_u + f_v g_v for two"
                         " fields); u', v' the fluctuations of u_over_U, v_over_U about their mean"
                         " over the samples t0 <= tU/D < t1",
        "normalisation": "each mode has unit mean square over the used nodes; coefficient a_k in"
                         " units of U, projection of the fluctuation on mode k; energy_k ="
                         " variance of a_k over the samples; the energies sum to total_energy",
        "gauge": "a pair (consecutive modes, same st_bin, energies within 20 %%) is rotated so"
                 " that the first coefficient crosses zero upward at phase 0 of %s and the second"
                 " lags it by a quarter of its period (Fourier coefficient at st_bin over the"
                 " window); a single mode is signed so that its value of largest magnitude in %s"
                 " is positive" % (reference, sname),
        "total_energy": total,
        "modes": entries,
        "tabulated": {"to": args.tabulate_to, "modes": [k + 1 for k in tab],
                      "cumulative": float(cum[tab[-1]])},
        "drawn": {"to": args.draw_to, "modes": [k + 1 for k in drawn],
                  "cumulative": float(cum[drawn[-1]])},
        "closure": {"rank": len(tab), "rms_max_abs_diff": rms_diff,
                    "probe_reconstruction": probes},
        "files": files,
    }
    with open(os.path.join(out_modes, "modes.json"), "w", newline="\n") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    log("pod_modes: %d modes to cumulative %.4f, %d tabulated (%.4f), %d drawn (%.4f)"
        % (len(entries), entries[-1]["cumulative"], len(tab), cum[tab[-1]], len(drawn),
           cum[drawn[-1]]))
    log("pod_modes: st_bin %s; rms closure %.4f; probes %s"
        % ([e["st_bin"] for e in entries],
           rms_diff, ", ".join("%s %.3f" % (n, p["share"]) for n, p in probes.items())))

    bad = []
    if args.max_closure_diff is not None and rms_diff > args.max_closure_diff:
        bad.append("rms_max_abs_diff %.4f > %g" % (rms_diff, args.max_closure_diff))
    for n, p in probes.items():
        if not (args.min_probe_share <= p["share"] <= 2.0 - args.min_probe_share):
            bad.append("%s share %.3f outside [%g, %g]"
                       % (n, p["share"], args.min_probe_share, 2.0 - args.min_probe_share))
    if bad:
        die("truncated closure out of bounds (outputs written): " + "; ".join(bad))
    return {"doc": doc, "lam": lam, "energy": E, "Mu": Mu, "Mv": Mv, "a_all": a_all, "times": times,
            "gauge_lag": {k + 1: v[0] for k, v in gauge_log.items()}, "cache": S["cache"],
            "full_rank_closure": full, "orthonormality": ortho}


def main(argv=None):
    ap = argparse.ArgumentParser(description="POD of the t9 snapshots to the T9 modes contract.")
    ap.add_argument("--snapshots", required=True, help="snapshot CSVs and snapshot_index.csv")
    ap.add_argument("--reference", required=True, help="CSV with the reference signal")
    ap.add_argument("--reference-columns", required=True, help="time (tU_D),value column names")
    ap.add_argument("--signals-json", required=True)
    ap.add_argument("--plane", required=True, help="planes/plane_<station>.csv")
    ap.add_argument("--phase-average", required=True, help="signals/phase_average.csv")
    ap.add_argument("--probe", action="append", required=True, metavar="NAME=x_D,y_D",
                    help="probe position for the reconstruction of NAME_v; repeat per probe")
    ap.add_argument("--tabulate-to", type=float, default=0.95)
    ap.add_argument("--draw-to", type=float, default=0.99)
    ap.add_argument("--max-closure-diff", type=float, default=None,
                    help="optional: fail above this rms_max_abs_diff (outputs are written first). "
                         "Off by default: rms_max_abs_diff is published as what the tabulated "
                         "modes leave out; the tool's gate is the full-rank closure")
    ap.add_argument("--min-probe-share", type=float, default=0.8,
                    help="fail if a probe share is outside [s, 2 - s] (outputs written first)")
    ap.add_argument("--D", type=float, default=1.0, help="metres per unit x_D for X, Y, Z")
    ap.add_argument("--out", required=True)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    main(sys.argv[1:])
