#!/usr/bin/env python3
"""acu_package.py v1: neutral package pkg_<alias>/ for tools/extract_capsule.py from an AcuSolve case dir.

    python acu_package.py <case_dir> [--window 50] [--discard 50]

Reads from <case_dir> (folder name = problem name <name>):
  <name>.inp, mesh.json (acu_mesh_cube.py), card.json, the newest <name>.<run>.Log,
  <name>_srf<k>.osi (acuTrans -osi -osiv step,area,mass_flux,traction -osis _all -to table),
  pkg/planes/plane_<stem>_raw.csv + .png and pkg/planes/render_planes.json (acu_plane.py),
  pkg/fields.json + pkg/views/*.png (acu_fields.py, optional): pressure, wake, probes, plane_extremes, views.
Writes <case_dir>/pkg_<alias>/ with card.json, adapter.json, render.json, staleness.json, setup.txt,
summary.json, run_log.txt, planes/, README.md and SHA256SUMS. Everything nondimensional except the
reference block (rho = U = D = 1, mu = 1/Re). The raw AcuSolve Log is not copied: its banner carries a
confidentiality notice and host details; run_log.txt keeps only numbers read from it.
Python 3.8+, standard library only (plus acu_forces.py next to this script).
"""
import argparse
import hashlib
import json
import math
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CHAIN = ["acu_mesh_cube.py", "acu_plane.py", "acu_forces.py", "acu_fields.py", "acu_package.py"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def wjson(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")


def sd(v):
    if len(v) < 2:
        return 0.0
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def last(pattern, text, group=1):
    m = re.findall(pattern, text, re.M)
    if not m:
        return None
    x = m[-1]
    return x if isinstance(x, str) else x[group - 1]


def read_osi(path):
    rows = {}
    for line in Path(path).read_text().split("\n"):
        p = line.split()
        if len(p) >= 6:
            rows[int(float(p[0]))] = [float(x) for x in p[1:6]]  # area, mass_flux, tx, ty, tz
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("case_dir", type=Path)
    ap.add_argument("--window", type=int, default=50, help="steps per window when the run does not converge")
    ap.add_argument("--discard", type=int, default=50, help="initial steps left out of the window statistics")
    a = ap.parse_args(argv)

    d = a.case_dir.resolve()
    name = d.name
    inp_path = d / (name + ".inp")
    inp = inp_path.read_text(encoding="latin-1")
    mesh = json.loads((d / "mesh.json").read_text())
    card = json.loads((d / "card.json").read_text(encoding="utf-8"))
    logs = sorted(d.glob(name + ".*.Log"), key=lambda p: p.stat().st_mtime)
    if not logs:
        sys.exit("no %s.*.Log in %s" % (name, d))
    log = logs[-1].read_text(encoding="latin-1", errors="replace")
    rp = json.loads((d / "pkg" / "planes" / "render_planes.json").read_text())
    alias = card["body"]["alias"]
    re_ = float(card["body"]["group"]["value"])
    mu = 1.0 / re_

    # ---- forces per step (acu_forces) and mass flux
    import acu_forces
    tmp = d / "forces.json"
    acu_forces.main([str(d), "--window", str(a.window), "--json", str(tmp)])
    fz = json.loads(tmp.read_text())
    S = fz["series"]
    steps = S["step"]
    n = len(steps)
    order = re.findall(r'^\s*SURFACE_OUTPUT\(\s*"([^"]+)"\s*\)', inp, re.M)
    osi = {s: read_osi(d / ("%s_srf%d.osi" % (name, k + 1))) for k, s in enumerate(order) if s in ("inflow", "outflow")}
    m_in = [osi["inflow"][t][1] for t in steps]
    m_out = [osi["outflow"][t][1] for t in steps]
    imb = [(-i - o) / -i for i, o in zip(m_in, m_out)]

    max_steps = int(last(r"^\s*max_time_steps\s*=\s*(\d+)", inp))
    tol = float(last(r"^\s*convergence_tolerance\s*=\s*(\S+)", inp))
    converged = n < max_steps
    if converged:
        lo, stat, nwin, span = n - 1, "instantaneous", 1, 1
        formation_scalars = "instantaneous at iteration %d (converged)" % steps[-1]
    else:
        lo = min(a.discard, n - a.window)
        nwin = (n - lo) // a.window
        lo = n - nwin * a.window
        stat, span = "iteration_mean", n - lo
        formation_scalars = ("window_mean over iterations %d-%d (status no_steady_state, %d windows of %d)"
                             % (steps[lo], steps[-1], nwin, a.window))

    def block(pairs):
        out = {}
        for key, series in pairs:
            v = series[lo:]
            out[key] = sum(v) / len(v)
            out[key + "_sd"] = sd(v) if not converged else 0.0
            out[key + "_window_iterations"] = span
            out[key + "_n_windows"] = nwin
            out[key + "_statistic"] = stat
        return out

    forces = block([("cd", S["cd"]), ("cd_pressure", S["cd_front_back"]), ("cd_friction", S["cd_sides"]),
                    ("cl", S["cz"]), ("cy", S["cy"])])
    forces["note"] = ("Integrated traction of the fluid on the six cube faces (acuTrans surface integrals). "
                      "cd_pressure is the x force on the front and back faces, so it includes their normal viscous "
                      "stress; cd_friction is the x force on the four side faces. cl along +z, cy along +y.")
    mass = block([("mdot_in_over_rhoUD2", m_in), ("mdot_out_over_rhoUD2", m_out), ("mass_imbalance", imb)])

    # ---- environment and log numbers
    env = {"solver": "Altair AcuSolve", "version": last(r"Release\s*=\s*(\S+)", log),
           "build": last(r"Build Tag\s*=\s*(\S+)", log), "platform": last(r"Machine\s*=\s*(\S+)", log),
           "precision": "double"}
    ratios = {}
    for var in ("pressure", "velocity"):
        for kind in ("res", "sol"):
            v = last(r"%s\s+%s ratio\s*=\s*(\S+)" % (var, kind), log)
            ratios["%s_ratio_%s_final" % (kind, var)] = float(v) if v else None
    elapsed = last(r"Total CPU/Elapse time\s*=\s*\S+\s+(\S+)", log)
    procs = last(r"Number of subdomains\s*=\s*(\d+)", log)

    regime = ("periodic (hairpin shedding)" if re_ > 270 else "steady")
    summary = {
        "frame": {"x": "streamwise, from inflow to outflow", "y": "normal to lateral_yminus/lateral_yplus",
                  "z": "normal to lateral_zminus/lateral_zplus", "handedness": "right",
                  "origin": "cube centre"},
        "reference": {"side_m": 1.0, "velocity_m_per_s": 1.0, "density_kg_per_m3": 1.0,
                      "dynamic_viscosity_pa_s": mu,
                      "note": "Only dimensional block in this file. All other scalars are nondimensional groups."},
        "environment": env,
        "mesh": {"cells": int(mesh["elements"]), "nodes": int(mesh["nodes"]), "element": mesh["element"],
                 "generator": "acu_mesh_cube.py, preset %s (block-structured hexahedra)" % mesh["preset"],
                 "cube_cells_per_side": int(mesh["cube_cells_per_side"]),
                 "spacing_wall_over_D": round(mesh["spacing_min_D"], 6),
                 "spacing_max_over_D": round(mesh["spacing_max_D"], 6),
                 "domain_over_D": mesh["domain_D"],
                 "note": "Own mesh, not the reference mesh of the STAR-CCM+ capsule; no mesh-independence study."},
        "convergence": {
            "solver": "AcuSolve, mode static, AUTO_SOLUTION_STRATEGY",
            "criterion": "solver convergence_tolerance on residual and solution ratios",
            "convergence_tolerance": tol,
            "time_basis": "solver time steps (pseudo-time); step means are not physical time averages",
            "regime_expected": {"value": regime, "source": "declared",
                                "ref": "Meng et al. JFM 2021; Klotz et al. JFM 2014"},
            "status": "converged" if converged else "no_steady_state",
            "stop_reason": ("convergence_tolerance met at step %d" % steps[-1] if converged else
                            "Reached max_time_steps %d without meeting convergence_tolerance" % max_steps),
            "iterations": steps[-1], "max_iterations": max_steps,
            "discard_iterations": 0 if converged else steps[lo] - 1,
            "window_iterations": 1 if converged else a.window, "windows_closed": nwin,
            **ratios},
        "forces": forces,
        "mass": mass,
    }

    # ---- field statistics and body view (acu_fields.py), same span as forces
    fpath = d / "pkg" / "fields.json"
    fields = json.loads(fpath.read_text(encoding="utf-8")) if fpath.exists() else None
    if fields:
        if fields["span"] != [steps[lo], steps[-1]]:
            sys.exit("fields.json spans %s, forces %s: rerun acu_fields.py --first %d"
                     % (fields["span"], [steps[lo], steps[-1]], steps[lo]))
        if converged and fields["pressure"].get("cp_base_statistic") != "instantaneous":
            sys.exit("converged run: rerun acu_fields.py --first %d --last %d --window 1" % (steps[-1], steps[-1]))
        order = ["frame", "reference", "environment", "mesh", "convergence", "forces", "pressure", "wake", "mass",
                 "probes", "plane_extremes", "windows_note"]
        summary.update({k: fields[k] for k in ("pressure", "wake", "probes", "plane_extremes", "windows_note")
                        if fields.get(k) is not None})
        summary = {k: summary[k] for k in order if k in summary}

    out = d / ("pkg_" + alias)
    if out.exists():
        shutil.rmtree(out)
    (out / "planes").mkdir(parents=True)
    for st in card.get("stations", []):
        for f in ("plane_%s_raw.csv" % st["stem"], "plane_%s.png" % st["stem"]):
            shutil.copyfile(d / "pkg" / "planes" / f, out / "planes" / f)

    views_render = []
    if fields:
        (out / "views").mkdir()
        shutil.copyfile(d / "pkg" / "views" / fields["view"]["card"]["file"],
                        out / "views" / fields["view"]["card"]["file"])
        card["views"] = [fields["view"]["card"]]
        views_render = [fields["view"]["render"]]
        if fields["view_formation"] != rp["formation"]:
            sys.exit("view formation %r != planes %r" % (fields["view_formation"], rp["formation"]))
    card["body"]["formation"]["scalars"] = formation_scalars
    card["body"]["formation"]["fields"] = rp["formation"]
    wjson(out / "card.json", card)
    wjson(out / "summary.json", summary)
    wjson(out / "render.json", {"planes": rp["planes"], "views": views_render,
                                    "written_by": "acu_plane.py, acu_fields.py" if fields else "acu_plane.py"})
    wjson(out / "staleness.json", {"enforced": {}, "iterations": {"summary_json": steps[-1]},
                                   "written_by": "acu_package.py"})
    chain = []
    for f in CHAIN:
        p = HERE / f
        chain.append({"file": f, "path": "adapters/acusolve/" + f, "sha256": sha(p) if p.exists() else None})
    wjson(out / "adapter.json", {
        "adapter": "acusolve", "solver": env["solver"], "version": env["version"], "build": env["build"],
        "platform": env["platform"], "precision": env["precision"],
        "sim": {"file": inp_path.name, "sha256": sha(inp_path)},
        "mesh": {"file": "mesh.json", "sha256": sha(d / "mesh.json"), "cells": int(mesh["elements"])},
        "commands": ["acuRun -pb %s -inp %s -np %s" % (name, inp_path.name, procs or "?"),
                     "acuTrans -pb %s -to ensight -ensopt gold -out -outv velocity,pressure -ts L" % name,
                     "acuTrans -pb %s -osi -osiv step,area,mass_flux,traction -osis _all -to table" % name]
        + (["acuTrans -dir ../ACUSIM.DIR -pb %s -to ensight -ensopt gold -out -outv velocity,pressure -ts A" % name,
            "python acu_fields.py ens_all/%s --first %d --last %d" % (fields["case"], fields["span"][0],
                                                                        fields["span"][1])] if fields else []),
        "chain": chain})

    setup = ["[AcuSolve setup of %s]" % alias, "",
             "solver: %s %s (build %s, %s, %s precision)" % (env["solver"], env["version"], env["build"],
                                                             env["platform"], env["precision"]),
             "problem: %s, run file %s, %s subdomains" % (name, logs[-1].name, procs or "?"),
             "nondimensional: D = 1 (cube side), U = 1 (inflow speed), rho = 1, mu = 1/Re = %r, Re = %g" % (mu, re_),
             "domain: x from %g to %g D (inflow to outflow), y and z from %g to %g D, cube centred at the origin"
             % (mesh["domain_D"]["x"][0], mesh["domain_D"]["x"][1], mesh["domain_D"]["y"][0],
                mesh["domain_D"]["y"][1]),
             "boundaries: inflow velocity (1, 0, 0); outflow pressure 0; lateral_* symmetry; cube_* no-slip wall",
             "mesh: %d nodes, %d eight_node_brick elements, %d cells per cube side, spacing %.4f to %.4f D"
             % (mesh["nodes"], mesh["elements"], mesh["cube_cells_per_side"], mesh["spacing_min_D"],
                mesh["spacing_max_D"]),
             "solution: mode static, max_time_steps %d, convergence_tolerance %g; ran %d steps" % (max_steps, tol, n),
             "", "[Input deck %s, verbatim]" % inp_path.name, ""]
    deck = inp.replace("\r\n", "\n").replace("\t", "    ")
    (out / "setup.txt").write_text("\n".join(setup) + "\n" + deck.rstrip("\n") + "\n", encoding="utf-8", newline="\n")

    runlog = ["acu_package run_log of %s" % alias, "steps=%d" % n, "max_time_steps=%d" % max_steps,
              "status=%s" % summary["convergence"]["status"], "elapsed_total=%s" % elapsed,
              "subdomains=%s" % procs] + ["%s=%s" % kv for kv in ratios.items()] + [
              "note=AcuSolve Log not copied (confidentiality banner and host details)"]
    (out / "run_log.txt").write_text("\n".join(runlog) + "\n", encoding="utf-8", newline="\n")
    (out / "README.md").write_text(
        "# pkg_%s\n\nNeutral package for tools/extract_capsule.py, written by acu_package.py from an AcuSolve "
        "case. Not a capsule: run the extractor on it.\n" % alias, encoding="utf-8", newline="\n")
    sums = []
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS":
            sums.append("%s  pkg_%s/%s" % (sha(p), alias, p.relative_to(out).as_posix()))
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    print("pkg_%s: %d files | status %s | cd %.4f (sd %.2e, %d windows) | formation: %s"
          % (alias, len(sums) + 1, summary["convergence"]["status"], forces["cd"], forces["cd_sd"], nwin,
             formation_scalars))
    return 0


if __name__ == "__main__":
    sys.exit(main())
