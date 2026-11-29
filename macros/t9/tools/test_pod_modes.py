#!/usr/bin/env python3
"""Synthetic check of t9/tools/pod_modes.py; needs no real data. Python 3.6, numpy 1.19.

Field: u = 1 + u1 + u2, v = v1 + v2 on a 0.1-spaced grid around a D = 1 body (nodes with
r^2 < 0.25 + 1e-9 omitted), two travelling waves locked to a reference cl = sin(w (t - TC)):
  pair 1, St 0.2, wavelength 4 D: v1 = A1 g(y) cos(K1 x - w tau + PH1), u1 odd in y
  pair 2, St 0.4, wavelength 2 D: v2 = A2 h(y) cos(K2 x - 2 w tau + PH2), u2 even in y
with tau = t - TC, g even, h odd, both small near y = 0. Window: 8 periods, 25 samples per period, so the four temporal
functions are exactly orthogonal over the samples and the POD energies are known.
Run: python macros/t9/tools/test_pod_modes.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pod_modes  # noqa: E402

ST, TC, NPER = 0.2, 4.37, 8
W = 2 * np.pi * ST
A1, A2, PH1, PH2 = 0.4, 0.18, 0.9, -2.1
LAM1, LAM2 = 4.0, 2.0
K1, K2 = 2 * np.pi / LAM1, 2 * np.pi / LAM2
X0, X1, Y0, Y1, DX = -2.0, 5.9, -2.0, 2.0, 0.1  # x periodic over 2 wavelengths
DT_SNAP, T_END = 0.2, 50.0
P = 32
PROBES = {"p1": (1.5, 1.0), "p2": (2.55, 0.85)}


def g(y):  # even, small at the body like a real wake, so the pairs stay near-circular
    return y * y * np.exp(-y * y)


def h(y):  # odd
    return y ** 3 * np.exp(-y * y)


def components(x, y, t):
    tau = t - TC
    a1 = K1 * x - W * tau + PH1
    a2 = K2 * x - 2 * W * tau + PH2
    u1, v1 = 0.5 * A1 * h(y) * np.sin(a1), A1 * g(y) * np.cos(a1)
    u2, v2 = 0.5 * A2 * g(y) * np.sin(a2), A2 * h(y) * np.cos(a2)
    return u1, v1, u2, v2


def field(x, y, t):
    u1, v1, u2, v2 = components(x, y, t)
    return 1.0 + u1 + u2, v1 + v2


def grid_nodes(dx, x0=X0, x1=X1, y0=Y0, y1=Y1):
    nx, ny = int(round((x1 - x0) / dx)) + 1, int(round((y1 - y0) / dx)) + 1
    xs, ys = [], []
    for j in range(ny):
        for i in range(nx):
            x, y = round(x0 + i * dx, 9), round(y0 + j * dx, 9)
            if x * x + y * y < 0.25 + 1e-9:
                continue
            xs.append(x)
            ys.append(y)
    return np.array(xs), np.array(ys), nx, ny


def make_case(root, window=(TC, TC + NPER / ST)):
    snap = os.path.join(root, "snaps")
    os.makedirs(snap)
    x, y, nx, ny = grid_nodes(DX)
    k = nx * ny - len(x)
    times = np.round(np.arange(0.0, T_END + 1e-9, DT_SNAP), 6)
    with open(os.path.join(snap, "snapshot_index.csv"), "w", newline="\n") as fi:
        fi.write("file,step,tU_D\n")
        for n, t in enumerate(times):
            name = "snapshot_%05d.csv" % n
            fi.write("%s,%d,%.6f\n" % (name, 10 * n, t))
            u, v = field(x, y, t)
            w = K1 * v
            with open(os.path.join(snap, name), "w", newline="\n") as f:
                f.write("# t*U_inf/D = %.6f\n" % t)
                f.write("# grid: nodes %d x %d, x_D in [%g, %g], y_D in [%g, %g], %d nodes inside"
                        " the body omitted\n" % (nx, ny, X0, X1, Y0, Y1, k))
                f.write("# values are instantaneous, not time-averaged\n")
                f.write("x_D,y_D,u_over_U,v_over_U,omega_D_over_U\n")
                for r in range(len(x)):
                    f.write("%.6g,%.6g,%.6g,%.6g,%.6g\n" % (x[r], y[r], u[r], v[r], w[r]))
    # reference cl, fine steps
    tr = np.round(np.arange(0.0, T_END + 1e-9, 0.01), 6)
    with open(os.path.join(root, "history.csv"), "w", newline="\n") as f:
        f.write("# reference history\ntU_D,cl\n")
        for t in tr:
            f.write("%.6f,%.9g\n" % (t, np.sin(W * (t - TC))))
    sig = {"reference": "cl", "search_tU_over_L": [3.0, 48.0], "window_tU_over_L": list(window),
           "n_periods": NPER, "st": ST, "phases": P}
    with open(os.path.join(root, "signals.json"), "w") as f:
        json.dump(sig, f)
    # phase average of the probes, analytic
    ph = np.arange(P) / P
    with open(os.path.join(root, "phase_average.csv"), "w", newline="\n") as f:
        f.write("# signals over tU/D %g to %g | %d periods, St %g | %d phases | nondimensional\n"
                % (window[0], window[1], NPER, ST, P))
        f.write("# window: %d whole periods of cl\n" % NPER)
        f.write("phase,cl_mean,cl_sd,p1_v_mean,p1_v_sd,p2_v_mean,p2_v_sd\n")
        for j in range(P):
            t = TC + ph[j] / ST
            vals = [np.sin(2 * np.pi * ph[j]), 0.0]
            for name in ("p1", "p2"):
                vals += [field(PROBES[name][0], PROBES[name][1], t)[1], 0.0]
            f.write(",".join(["%.6g" % ph[j]] + ["%.6g" % v for v in vals]) + "\n")
    # plane: station nodes every 0.5, rms over the window samples
    px, py, pnx, pny = grid_nodes(0.5, x1=5.5)
    tw = times[(times >= window[0]) & (times < window[1])]
    uu = np.array([field(px, py, t)[0] for t in tw])
    vv = np.array([field(px, py, t)[1] for t in tw])
    with open(os.path.join(root, "plane_z0.csv"), "w", newline="\n") as f:
        f.write("# plane z_D = 0 | grid %d x %d, spacing 0.5 D | %d of %d nodes, %d in the body |"
                " time_mean and time_rms over tU/D %g to %g | fields %%.3f | nondimensional\n"
                % (pnx, pny, len(px), pnx * pny, pnx * pny - len(px), window[0], window[1]))
        f.write("x_D,y_D,u_over_U_mean,u_over_U_rms,v_over_U_mean,v_over_U_rms\n")
        for r in range(len(px)):
            f.write("%.3f,%.3f,%.3f,%.3f,%.3f,%.3f\n" % (px[r], py[r], uu[:, r].mean(),
                                                         uu[:, r].std(), vv[:, r].mean(),
                                                         vv[:, r].std()))
    # expected energies over the window samples
    e1 = e2 = tot = 0.0
    for t in tw:
        u1, v1, u2, v2 = components(x, y, t)
        e1 += np.mean(u1 * u1 + v1 * v1)
        e2 += np.mean(u2 * u2 + v2 * v2)
    uu = np.array([field(x, y, t)[0] for t in tw])
    vv = np.array([field(x, y, t)[1] for t in tw])
    tot = float(np.mean(uu.var(axis=0) + vv.var(axis=0)))
    return {"e1": e1 / len(tw), "e2": e2 / len(tw), "total": tot, "nt": len(tw)}


def argv(root, out):
    return ["--snapshots", os.path.join(root, "snaps"),
            "--reference", os.path.join(root, "history.csv"), "--reference-columns", "tU_D,cl",
            "--signals-json", os.path.join(root, "signals.json"),
            "--plane", os.path.join(root, "plane_z0.csv"),
            "--phase-average", os.path.join(root, "phase_average.csv"),
            "--probe", "p1=%g,%g" % PROBES["p1"], "--probe", "p2=%g,%g" % PROBES["p2"],
            "--out", out]


def read_csv(path):
    with open(path) as f:
        lines = [l.rstrip("\n") for l in f]
    com = [l for l in lines if l.startswith("#")]
    body = [l.split(",") for l in lines if not l.startswith("#")]
    return com, body[0], np.array([[float(c) for c in r] for r in body[1:]])


class TestPodModes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp(prefix="pod_modes_test_")
        cls.exp = make_case(cls.root)
        cls.out = os.path.join(cls.root, "out")
        cls.res = pod_modes.main(argv(cls.root, cls.out))
        cls.doc = cls.res["doc"]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_pairs_and_st_bin(self):
        m = self.doc["modes"]
        self.assertEqual(len(m), 4)
        self.assertEqual([e["pair"] for e in m], [[1, 2], [1, 2], [3, 4], [3, 4]])
        self.assertEqual([e["st_bin"] for e in m], [NPER, NPER, 2 * NPER, 2 * NPER])
        self.assertAlmostEqual(m[0]["st"], ST, places=9)

    def test_energy(self):
        d, e = self.doc, self.exp
        self.assertAlmostEqual(d["total_energy"], e["total"], delta=1e-5 * e["total"])
        fr = [x["energy_fraction"] for x in d["modes"]]
        self.assertAlmostEqual(sum(fr), 1.0, delta=1e-9)
        self.assertAlmostEqual(d["modes"][0]["pair_energy_fraction"], e["e1"] / e["total"],
                               delta=1e-4)
        self.assertAlmostEqual(d["modes"][2]["pair_energy_fraction"], e["e2"] / e["total"],
                               delta=1e-4)
        self.assertEqual(d["samples"]["count"], e["nt"])
        self.assertAlmostEqual(d["samples"]["per_period"], 25.0, places=6)
        self.assertLess(self.res["orthonormality"], 1e-6)
        self.assertLess(self.res["full_rank_closure"], 1e-9)

    def test_wavelength_and_symmetry(self):
        m = self.doc["modes"]
        self.assertAlmostEqual(m[0]["wavelength_D"], LAM1, delta=0.03 * LAM1)
        self.assertAlmostEqual(m[2]["wavelength_D"], LAM2, delta=0.03 * LAM2)
        self.assertEqual([e["symmetry"] for e in m], ["even", "even", "odd", "odd"])
        for e in m:
            self.assertLess(e["symmetry_residual"], 1e-3)

    def test_gauge(self):
        com, head, a = read_csv(os.path.join(self.out, "modes", "coefficients.csv"))
        self.assertEqual(head[0], "phase")
        self.assertIn("samples", com[0])
        c = {n: a[:, i] for i, n in enumerate(head)}
        amp1 = np.max(np.abs(c["a01_mean"]))
        amp3 = np.max(np.abs(c["a03_mean"]))
        tol1, tol3 = 0.02 * amp1, 0.02 * amp3
        # a01 = A sin(2 pi phase): zero, rising, at phase 0; a02 lags a quarter period
        self.assertLess(abs(c["a01_mean"][0]), tol1)
        self.assertGreater(c["a01_mean"][1], 0)
        self.assertAlmostEqual(c["a01_mean"][8], amp1, delta=tol1)
        self.assertAlmostEqual(c["a02_mean"][0], -amp1, delta=tol1)
        self.assertLess(abs(c["a02_mean"][8]), tol1)
        self.assertAlmostEqual(c["a02_mean"][16], amp1, delta=tol1)
        # harmonic pair: its own period is half the reference one
        self.assertLess(abs(c["a03_mean"][0]), tol3)
        self.assertAlmostEqual(c["a03_mean"][4], amp3, delta=tol3)
        self.assertLess(abs(c["a04_mean"][4]), tol3)
        self.assertAlmostEqual(c["a04_mean"][8], amp3, delta=tol3)
        self.assertAlmostEqual(self.res["gauge_lag"][1], 0.25, delta=2e-3)
        self.assertAlmostEqual(self.res["gauge_lag"][3], 0.25, delta=2e-3)
        self.assertLess(np.max(c["a01_sd"]), 1e-3 * amp1)

    def test_closure_and_station(self):
        cl = self.doc["closure"]
        self.assertEqual(cl["rank"], 4)
        self.assertLess(cl["rms_max_abs_diff"], 2e-3)
        for name in ("p1_v", "p2_v"):
            self.assertAlmostEqual(cl["probe_reconstruction"][name]["share"], 1.0, delta=0.03)
            self.assertGreater(cl["probe_reconstruction"][name]["signal_share"], 0.97)
        com, head, a = read_csv(os.path.join(self.out, "modes", "modes_z0.csv"))
        pcom, phead, p = read_csv(os.path.join(self.root, "plane_z0.csv"))
        self.assertEqual(head[:2], ["x_D", "y_D"])
        self.assertTrue(np.array_equal(a[:, :2], p[:, :2]))
        self.assertTrue(com[0].startswith(pcom[0][:pcom[0].index("time_mean")]))
        self.assertEqual(self.doc["files"]["modes_z0.csv"]["rows"], len(p))

    def test_render_tables(self):
        r = os.path.join(self.out, "render")
        for k in self.doc["drawn"]["modes"]:
            _, head, a = read_csv(os.path.join(r, "mode_%02d.csv" % k))
            self.assertEqual(head[:5], ["X", "Y", "Z", "x_D", "y_D"])
        for tag in ("p00", "p25"):
            _, head, a = read_csv(os.path.join(r, "phase_mean_%s.csv" % tag))
            self.assertEqual(head[-1], "omega_D_over_U")
            self.assertEqual(a.shape[0], self.doc["region"]["nodes_used"])

    def test_cache_rerun(self):
        out2 = os.path.join(self.root, "out")
        res = pod_modes.main(argv(self.root, out2))
        self.assertEqual(res["cache"], "hit")
        self.assertEqual(res["doc"]["modes"], self.doc["modes"])

    def test_window_mismatch_fails(self):
        root = tempfile.mkdtemp(prefix="pod_modes_bad_")
        try:
            os.makedirs(os.path.join(root, "snaps"))
            with open(os.path.join(self.root, "signals.json")) as f:
                sig = json.load(f)
            sig["window_tU_over_L"][1] += 0.01
            with open(os.path.join(root, "signals.json"), "w") as f:
                json.dump(sig, f)
            for n in ("history.csv", "plane_z0.csv", "phase_average.csv"):
                shutil.copy(os.path.join(self.root, n), root)
            with self.assertRaises(SystemExit) as cm:
                pod_modes.main(argv(root, os.path.join(root, "out")))
            self.assertIn("window_tU_over_L", str(cm.exception))
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
