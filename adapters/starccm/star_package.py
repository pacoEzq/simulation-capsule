#!/usr/bin/env python3
"""star_package.py: neutral package pkg_<alias>/ (SPEC 0.20, 4.11) from the folder of a run_macro run.

    python star_package.py <run_dir> [--case NAME] [--out DIR] [--allow-dirty] [--code FILE ...]
                           [--spec SPEC.json [--spec-sha256 PREFIX] --camera-card CARD.json]

<run_dir> holds the macro that ran (run_macro.java, any other *.java), run.log and work/<case>/.
work/<case>/ holds history_unsteady.csv, summary.json, signals/, planes/, lines/, run_log.txt and,
when the run has them, card.json and setup.txt. Only the STAR-CCM+ side can produce setup.txt and
the views; when absent they are listed as missing, never made up.

card.json: with --spec, star_card.py builds it from the signed case specification (card_source user)
and the run, taking the camera of each station and body.half_width from --camera-card; every field the
specification does not give carries its origin. Without --spec, a card.json in work/<case> is copied.
Either way the card must pass star_card.validate_card (camera per station, body.half_width).

S2 (external audit): the repository tree that holds this script must be clean. Uncommitted changes
(tracked or untracked) stop the script with exit 3; with --allow-dirty the package is written and
adapter.json says "dirty": true. In both cases every code file that ran is recorded with its git
blob id (git hash-object) and its sha256, and whether that blob is in HEAD and under which path.

The package carries no absolute path, no user name and no host name: run.log is read (hashed, and
the version line taken from it) but not copied. Python 3.8+, standard library only.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_card  # noqa: E402

VERSION = "star_package.py v2"
HERE = Path(__file__).resolve().parent
# The words are split so this file does not carry them itself.
_ROOTS = "|".join("/" + w + "/" for w in ("ho" + "me", "Us" + "ers", "us" + "r", "op" + "t"))
LEAK = re.compile(r"[A-Za-z]:[\\/]|" + _ROOTS + r"|\.net\.")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def wjson(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout


def tree_state(repo):
    head = git(repo, "rev-parse", "HEAD").strip()
    dirty = [l for l in git(repo, "status", "--porcelain").splitlines() if l.strip()]
    blobs = {}
    for line in git(repo, "ls-tree", "-r", "HEAD").splitlines():
        meta, path = line.split("\t", 1)
        blobs.setdefault(meta.split()[2], []).append(path)
    return head, dirty, blobs


def read_csv_steps(p):
    lines = Path(p).read_text(encoding="utf-8").splitlines()
    if len(lines) < 2:
        sys.exit("%s has no rows" % p)
    rows = [l for l in lines[1:] if l.strip()]
    return int(float(rows[-1].split(",")[0])), len(rows), lines[0]


def log_value(text, key):
    m = re.search(r"^%s=(.*)$" % re.escape(key), text, re.M)
    return m.group(1).strip() if m else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--case", help="folder under work/ (default: the only one that is not _prepare)")
    ap.add_argument("--out", type=Path, help="parent of pkg_<alias> (default: <run_dir>)")
    ap.add_argument("--allow-dirty", action="store_true", help="write the package from a dirty tree, marked dirty: true")
    ap.add_argument("--code", type=Path, action="append", default=[],
                    help="further code file that ran, besides the *.java of <run_dir> (repeatable)")
    ap.add_argument("--repo", type=Path, default=HERE, help="the repository tree that holds this script (default: the one of this script)")
    ap.add_argument("--spec", type=Path, help="signed case specification (JSON): card.json is built from it")
    ap.add_argument("--spec-sha256", help="expected sha256 (or its prefix) of --spec; a mismatch stops the script")
    ap.add_argument("--camera-card", type=Path,
                    help="earlier card that gives the camera of each station and body.half_width (with --spec)")
    a = ap.parse_args(argv)

    run = a.run_dir.resolve()
    work = run / "work"
    cases = [p for p in sorted(work.iterdir()) if p.is_dir() and not p.name.startswith("_")] if work.is_dir() else []
    case = work / a.case if a.case else (cases[0] if len(cases) == 1 else None)
    if case is None or not case.is_dir():
        sys.exit("cannot pick the case under work/: found %s; use --case" % [p.name for p in cases])
    alias = case.name
    for need in ("summary.json", "history_unsteady.csv"):
        if not (case / need).is_file():
            sys.exit("missing %s in work/%s" % (need, alias))

    repo = Path(git(a.repo, "rev-parse", "--show-toplevel").strip())
    head, dirty_lines, blobs = tree_state(repo)
    if dirty_lines and not a.allow_dirty:
        sys.stderr.write("refused (S2): the repository tree that holds this script has %d uncommitted change(s):\n" % len(dirty_lines))
        for l in dirty_lines[:10]:
            sys.stderr.write("  %s\n" % l)
        sys.stderr.write("commit them, or pass --allow-dirty to write the package marked dirty: true\n")
        return 3

    code_paths = sorted(run.glob("*.java")) + [p.resolve() for p in a.code]
    if not code_paths:
        sys.exit("no code file found: expected *.java in the run folder or --code FILE")
    chain = []
    for p in code_paths:
        blob = git(repo, "hash-object", str(p)).strip()
        in_head = blobs.get(blob, [])
        chain.append({"file": p.name, "sha256": sha(p), "git_blob": blob,
                      "in_head": bool(in_head), "head_path": in_head[0] if in_head else None})
    code_sha = hashlib.sha256("".join("%s  %s\n" % (c["sha256"], c["file"]) for c in chain)
                              .encode("ascii")).hexdigest()

    card = None
    if a.spec:
        if (case / "card.json").is_file():
            sys.exit("work/%s/card.json exists and --spec was given: one source of the card only" % alias)
        if not a.camera_card:
            sys.exit("--spec needs --camera-card: the specification gives no camera per station and no "
                     "body.half_width, and they are not made up")
        try:
            card = star_card.build_card(a.spec, a.camera_card, case, repo,
                                        lambda p: git(repo, "hash-object", str(p)).strip(), a.spec_sha256)
        except (OSError, ValueError, star_card.CardError) as e:
            sys.exit("card.json not built: %s" % e)
    elif (case / "card.json").is_file():
        try:
            star_card.validate_card(json.loads((case / "card.json").read_text(encoding="utf-8")))
        except (ValueError, star_card.CardError) as e:
            sys.exit("work/%s/card.json refused: %s" % (alias, e))

    outdir = (a.out.resolve() if a.out else run) / ("pkg_" + alias)
    if outdir.exists():
        sys.exit("%s exists; remove it first" % outdir.name)
    outdir.mkdir(parents=True)
    log = ["star_package run_log of %s" % alias]

    present, missing = [], []
    for name in ("summary.json", "history_unsteady.csv", "run_log.txt", "card.json", "setup.txt", "render.json"):
        if (case / name).is_file():
            shutil.copyfile(case / name, outdir / name)
            present.append(name)
        else:
            missing.append(name)
    if card is not None:
        wjson(outdir / "card.json", card)
        present.append("card.json")
        missing.remove("card.json")
        log.append("card.json from the specification; not from it: " + "; ".join(
            "%s <- %s" % kv for kv in card["not_from_specification"].items()))
        if card["body"]["formation"].get("specification_mismatch"):
            log.append("WARNING: run and specification differ: " + card["body"]["formation"]["specification_mismatch"])
            sys.stderr.write("WARNING: " + card["body"]["formation"]["specification_mismatch"] + "\n")
    for layer in ("signals", "planes", "lines"):
        if (case / layer).is_dir():
            shutil.copytree(case / layer, outdir / layer)
            present.append(layer + "/")
        else:
            missing.append(layer + "/")
    views = [p for p in (case / "views").glob("*.png")] if (case / "views").is_dir() else []
    if views:
        shutil.copytree(case / "views", outdir / "views")
        present.append("views/")
    else:
        missing.append("views/ (only the solver draws them)")

    summary = json.loads((outdir / "summary.json").read_text(encoding="utf-8"))
    card_now = card if card is not None else (
        json.loads((outdir / "card.json").read_text(encoding="utf-8")) if "card.json" in present else None)
    problems = star_card.validate_summary_blocks(summary, unsteady=True)
    if "render.json" in present:
        try:
            render = json.loads((outdir / "render.json").read_text(encoding="utf-8"))
            problems += star_card.validate_render(render, card_now)
        except (ValueError, star_card.CardError) as e:
            sys.exit("work/%s/render.json refused: %s" % (alias, e))
        sig_p = outdir / "signals" / "signals.json"
        rprobes = render.get("probes") or {}
        if rprobes and sig_p.is_file():
            sig = json.loads(sig_p.read_text(encoding="utf-8"))
            have = sig.get("probes") if isinstance(sig.get("probes"), dict) else {}
            added = sorted(k for k in rprobes if k not in have)
            if added:
                have.update({k: {kk: vv for kk, vv in rprobes[k].items() if kk != "part"} for k in added})
                sig["probes"] = have
                wjson(sig_p, sig)
                log.append("signals/signals.json: probes %s from render.json" % ", ".join(added))
    else:
        problems.append("render.json: absent (only output_exporter in STAR writes it)")
    for p in problems:
        log.append("PROBLEM: " + p)
        sys.stderr.write("PROBLEM: %s\n" % p)

    last_step, nrows, header = read_csv_steps(outdir / "history_unsteady.csv")
    rl = (outdir / "run_log.txt").read_text(encoding="utf-8") if "run_log.txt" in present else ""
    rl_steps = log_value(rl, "steps")
    it = {"setup_txt": None, "summary_json": summary.get("run", {}).get("steps"),
          "history_csv": last_step, "run_log": int(rl_steps) if rl_steps else None}
    seen = [v for v in it.values() if v is not None]
    it_equal = len(set(seen)) == 1 if len(seen) >= 2 else None
    cells = {"setup_txt": None, "summary_json": summary.get("mesh", {}).get("cells")}
    stale = {"iterations": it, "cells": cells,
             "enforced": {"iterations": len(seen) >= 2, "cells": False},
             "iterations_equal": it_equal, "cells_equal": None,
             "note": "setup_txt is null: no setup.txt in the run. cells has one witness only, so it is not enforced. "
                     "'iterations' counts time steps of the unsteady loop.",
             "written_by": VERSION}
    wjson(outdir / "staleness.json", stale)

    env = summary.get("environment") if isinstance(summary.get("environment"), dict) else {}
    solver = {"solver": "Simcenter STAR-CCM+", "version": env.get("version"), "build": env.get("build"),
              "platform": env.get("platform")}
    runlog = run / "run.log"
    if runlog.is_file():
        m = re.search(r"Simcenter STAR-CCM\+ (\S+) Build (\S+) \(([^/)]+)", runlog.read_text(encoding="latin-1"))
        if m:
            solver.update(version=m.group(1), build=m.group(2), platform=m.group(3))
    inputs = []
    for p in [runlog] + [run / c["file"] for c in chain if (run / c["file"]).is_file()]:
        if p.is_file():
            inputs.append({"path": p.relative_to(run).as_posix(), "sha256": sha(p)})
    for c in (card or {}).get("inputs", [])[:2]:
        inputs.append({k: c[k] for k in ("path", "sha256", "role")})
    for name in ("history_unsteady.csv", "summary.json"):
        inputs.append({"path": "work/%s/%s" % (alias, name), "sha256": sha(case / name)})

    for p in sorted(outdir.rglob("*")):
        if p.is_file() and p.suffix in (".txt", ".json", ".csv"):
            if LEAK.search(p.read_text(encoding="utf-8", errors="replace")):
                log.append("WARNING: %s matches the absolute-path / host pattern" % p.relative_to(outdir).as_posix())

    command = "python star_package.py %s%s" % (run.name, " --allow-dirty" if a.allow_dirty else "")
    if card is not None:
        command += " --spec %s%s --camera-card %s" % (
            card["inputs"][0]["path"], " --spec-sha256 %s" % a.spec_sha256 if a.spec_sha256 else "",
            card["inputs"][1]["path"])
    log += ["problems=%d" % len(problems), "files_present=" + ", ".join(present),
            "files_missing=" + ", ".join(missing),
            "tree_dirty=%s" % bool(dirty_lines)]
    (outdir / "package_log.txt").write_text("\n".join(log) + "\n", encoding="utf-8", newline="\n")

    left = [{"path": p.relative_to(outdir).as_posix(), "sha256": sha(p)}
            for p in sorted(outdir.rglob("*")) if p.is_file()]
    wjson(outdir / "adapter.json", {
        "adapter": "starccm", **solver, "precision": env.get("precision"),
        "written_by": VERSION,
        "command": command,
        "repo": {"head": head, "dirty": bool(dirty_lines),
                 "note": "head is the commit of the repository tree that holds this script when the package was written; "
                         "each code file carries its own git_blob and whether that blob is in head"},
        "dirty": bool(dirty_lines),
        "inputs": inputs,
        "files": left,
        "files_note": "Every file of the package except adapter.json itself and SHA256SUMS, which lists all.",
        "missing": missing,
        "problems": problems,
        "code_sha256": code_sha,
        "code_sha256_definition": "sha256 of the lines '<sha256>  <file>' of chain, in order, each ended by LF",
        "chain": chain,
        "steps": [
            {"order": 1, "command": None, "input": [c["file"] for c in chain],
             "output": ["work/%s/" % alias],
             "note": "the solver command line was not captured in the run folder"},
            {"order": 2, "command": command, "input": [i["path"] for i in inputs], "output": ["pkg_%s/" % alias]}]})
    sums = ["%s  pkg_%s/%s" % (sha(p), alias, p.relative_to(outdir).as_posix())
            for p in sorted(outdir.rglob("*")) if p.is_file() and p.name != "SHA256SUMS"]
    (outdir / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    print("pkg_%s: %d files | dirty %s | code %s | missing: %s"
          % (alias, len(sums) + 1, bool(dirty_lines),
             ", ".join("%s@%s%s" % (c["file"], c["git_blob"][:7], "" if c["in_head"] else "(not in HEAD)") for c in chain),
             ", ".join(missing) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
