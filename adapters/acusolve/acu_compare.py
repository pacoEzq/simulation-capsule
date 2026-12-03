#!/usr/bin/env python3
# acu_compare.py v1: compares the summary.json of two capsules key by key (reference and AcuSolve).
#
#   python acu_compare.py <reference_capsule> <acusolve_capsule> [--md table.md]
#
# Blocks forces, pressure, wake, mass, probes and plane_extremes: value and _sd of each key, absolute difference
# and difference relative to the reference. Window keys (_window_iterations, _n_windows, _statistic) and notes
# are left out; a key present in one capsule only shows -- in the other.
import argparse
import json
import os

BLOCKS = ["forces", "pressure", "wake", "mass", "probes", "plane_extremes"]
SKIP = ("_window_iterations", "_n_windows", "_statistic", "window_iterations", "n_windows", "statistic",
          "note", "report", "position_D")


def leaves(d, pre=""):
    out = {}
    for k, v in d.items():
        if k.endswith(SKIP):
            continue
        key = pre + k
        if isinstance(v, dict):
            out.update(leaves(v, key + "."))
        elif isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
            out[key + "[min]"], out[key + "[max]"] = v
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[key] = v
    return out


def read(cap):
    s = json.load(open(os.path.join(cap, "summary.json"), encoding="utf-8"))
    return {b: leaves(s.get(b) or {}) for b in BLOCKS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("acu")
    ap.add_argument("--md", default=None)
    a = ap.parse_args()
    r, c = read(a.ref), read(a.acu)
    rows = ["| block | key | %s | %s | diff | diff %% |" % (os.path.basename(a.ref.rstrip("/\\")),
                                                             os.path.basename(a.acu.rstrip("/\\"))),
             "|---|---|---|---|---|---|"]
    for b in BLOCKS:
        for k in list(r[b]) + [k for k in c[b] if k not in r[b]]:
            x, y = r[b].get(k), c[b].get(k)
            if x is None or y is None:
                diff = rel = "--"
            else:
                diff = "%+.4g" % (y - x)
                rel = "%+.1f" % (100.0 * (y - x) / abs(x)) if abs(x) > 1e-12 else "--"
            fmt = lambda v: "--" if v is None else "%.4g" % v
            rows.append("| %s | %s | %s | %s | %s | %s |" % (b, k, fmt(x), fmt(y), diff, rel))
    text = "\n".join(rows) + "\n"
    if a.md:
        open(a.md, "w", encoding="utf-8", newline="\n").write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
