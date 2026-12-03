#!/usr/bin/env python3
"""acu_forces.py: force coefficients per step from the acuTrans surface integrals (.osi).

    python acu_forces.py <case_dir> [--body cube_] [--window 50] [--json forces.json]

Reads <name>.inp in <case_dir> for the order of SURFACE_OUTPUT (acuTrans numbers the .osi files
<name>_srf<k>.osi in that order) and each .osi with columns: step, area, mass_flux, tx, ty, tz
(acuTrans -osi -osiv step,area,mass_flux,traction -to table). Traction is the force of the fluid on
the surface. Nondimensional run (rho = U = D = 1): C = F / (rho U^2 D^2 / 2) = 2 F.
Prints the last step, the statistics of the last window and the window means; --json writes them.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path


def stats(v):
    m = sum(v) / len(v)
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1)) if len(v) > 1 else 0.0
    return {"mean": m, "sd": sd, "min": min(v), "max": max(v), "n": len(v)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("case_dir", type=Path)
    ap.add_argument("--body", default="cube_", help="prefix of the body surfaces")
    ap.add_argument("--window", type=int, default=50)
    ap.add_argument("--qref", type=float, default=0.5, help="rho U^2 D^2 / 2")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)

    d = a.case_dir
    name = d.resolve().name
    inp = (d / (name + ".inp")).read_text(encoding="latin-1")
    order = re.findall(r'^\s*SURFACE_OUTPUT\(\s*"([^"]+)"\s*\)', inp, re.M)
    body = [(k + 1, s) for k, s in enumerate(order) if s.startswith(a.body)]
    if not body:
        sys.exit("no SURFACE_OUTPUT starting with %r in %s.inp" % (a.body, name))
    per = {}
    for k, s in body:
        f = d / ("%s_srf%d.osi" % (name, k))
        rows = {}
        for line in f.read_text().split("\n"):
            p = line.split()
            if len(p) >= 6:
                rows[int(float(p[0]))] = [float(x) for x in p[3:6]]
        per[s] = rows
    steps = sorted(set.intersection(*(set(r) for r in per.values())))
    F = {n: [sum(per[s][t][i] for s in per) / a.qref for t in steps] for i, n in enumerate(("cd", "cy", "cz"))}
    # front and back faces: pressure plus normal viscous stress; the other four: friction only along x
    fb = [s for s in per if s.endswith(("xminus", "xplus"))]
    F["cd_front_back"] = [sum(per[s][t][0] for s in fb) / a.qref for t in steps]
    F["cd_sides"] = [F["cd"][i] - F["cd_front_back"][i] for i in range(len(steps))]

    w = a.window
    last = {n: v[-1] for n, v in F.items()}
    tail = {n: stats(v[-w:]) for n, v in F.items()}
    wins = []
    for i in range(0, len(steps) - w + 1, w):
        wins.append({"steps": [steps[i], steps[i + w - 1]], "cd": sum(F["cd"][i:i + w]) / w})
    print("%s: %d steps (%d to %d), body surfaces %s" % (name, len(steps), steps[0], steps[-1],
                                                         ", ".join(s for _, s in body)))
    print("last step %d: cd %.4f (front+back %.4f, sides %.4f), cy %.2e, cz %.2e"
          % (steps[-1], last["cd"], last["cd_front_back"], last["cd_sides"], last["cy"], last["cz"]))
    if len(steps) >= w:
        t = tail["cd"]
        print("last %d steps: cd mean %.4f sd %.2e range %.4f..%.4f | cy mean %.2e sd %.2e | cz mean %.2e sd %.2e"
              % (w, t["mean"], t["sd"], t["min"], t["max"], tail["cy"]["mean"], tail["cy"]["sd"],
                 tail["cz"]["mean"], tail["cz"]["sd"]))
        print("window means of cd: " + " ".join("%d-%d:%.4f" % (x["steps"][0], x["steps"][1], x["cd"]) for x in wins))
    if a.json:
        a.json.write_text(json.dumps({"case": name, "steps": [steps[0], steps[-1]], "n_steps": len(steps),
                                      "window": w, "last": last, "last_window": tail, "windows": wins,
                                      "series": {"step": steps, **F}}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
