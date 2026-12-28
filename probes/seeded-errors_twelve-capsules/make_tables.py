#!/usr/bin/env python3
"""make_tables.py: the results, per template, and what readers share on the
clean copies.

    make_tables.py --out O

results/templates.md        readings that find the error over readings made,
                            and what the validator says
results/clean_copies.md     what two or more readers point out in the same
                            clean copy, to be checked against the files
working/counts.json         counts per copy, capsule and reader: working data,
                            in no table of results

Refuses to write anything while a reading or a pair is open. Standard library
only.
"""

import argparse
import collections
import json
import os
import re
import sys

import match_findings as matching
import seed_errors as seeding


def validator_rows(out):
    """{template: text} from validator_table.md."""
    rows = {}
    with open(os.path.join(out, "validator_table.md"), encoding="utf-8") as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 8 and cells[0] in seeding.TEMPLATES:
                n, fails, informs, already, silent = cells[1:6]
                text = "fails %s, informs %s, silent %s, of %s" % (
                    fails, informs, silent, n)
                if already != "-":
                    text += " (the notice is already in the clean copy in %s)" \
                        % already
                rows[cells[0]] = text
    if len(rows) != len(seeding.TEMPLATES):
        raise SystemExit("validator_table.md lacks templates")
    return rows


def shared(found, clean):
    """Groups of findings of two or more readers on one clean copy. Two
    findings go together if they name two places in common, or the same single
    place when one of them names no more."""
    by_copy = collections.defaultdict(list)
    for o in found["outcomes"]:
        if o["copy"] in clean and o["places"]:
            by_copy[o["copy"]].append(o)
    groups = []
    for name in sorted(by_copy):
        mine = by_copy[name]
        places = [{re.sub(r", frozenset\(.*?\)\)$", ")", p)
                   for p in o["places"]} for o in mine]
        group = list(range(len(mine)))
        for i in range(len(mine)):
            for j in range(i):
                if len(places[i] & places[j]) >= min(
                        2, len(places[i]), len(places[j])):
                    old, new = group[i], group[j]
                    group = [new if g == old else g for g in group]
        for g in sorted(set(group)):
            members = [o for o, k in zip(mine, group) if k == g]
            if len({o["reader"] for o in members}) > 1:
                groups.append((name, members))
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    out = parser.parse_args().out
    found = matching.match(out)
    unfinished = [r for r in found["readings"]
                  if r["state"] in ("missing", "retry")]
    if unfinished or found["pending"]:
        print("nothing written: %d readings and %d pairs are open" % (
            len(unfinished), len(found["pending"])))
        return 2

    entries = {e["id"]: e for e in seeding.load_manifest(out)["copies"]}
    texts = {(r["copy"], r["reader"]): r["findings"] for r in found["readings"]}
    hits = {(o["copy"], o["reader"], o["template"]) for o in found["outcomes"]
            if o["outcome"] == "hit"}
    made, seen = collections.Counter(), collections.Counter()
    for e in entries.values():
        for record in e["errors"]:
            for reader in matching.READERS:
                made[record["template"]] += 1
                seen[record["template"]] += (
                    e["id"], reader, record["template"]) in hits
    validator = validator_rows(out)
    ties = [tie for _, tie in found["decided"].values()]
    votes = os.path.join(out, "raw", "votes")
    again = 0
    for pair in found["decided"]:
        for judge in matching.READERS:
            again += matching.settle(votes, "%s-%s" % (pair, judge),
                                     matching.parse_vote)[2] > 1
    lines = ["# Seeded errors that readers find, per template", "",
             "| template | readings that find it | validator |", "|---|---|---|"]
    lines += ["| %s | %d of %d | %s |" % (t, seen[t], made[t], validator[t])
              for t in seeding.TEMPLATES]
    lines += ["", "Pairs that went to the judges: %d; ties: %d. Retries of "
              "answers that were not valid: %d of readers, %d of judges." % (
                  len(ties), sum(ties),
                  sum(r["answers"] > 1 for r in found["readings"]), again)]
    results = os.path.join(out, "results")
    os.makedirs(results, exist_ok=True)
    with open(os.path.join(results, "templates.md"), "w", encoding="utf-8",
              newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")

    clean = {n for n, e in entries.items() if not e["errors"]}
    groups = shared(found, clean)
    lines = ["# What two or more readers point out in the same clean copy", "",
             "Each one is checked against the files before it is reported as a "
             "confirmed defect.", ""]
    for name, members in groups:
        lines += ["## %s" % entries[name]["capsule"], ""]
        known = any(o["outcome"] == "known before" for o in members)
        for o in members:
            finding = texts[o["copy"], o["reader"]][o["finding"]]
            lines.append("- %s" % matching.squeeze(finding.get("what", "")))
        lines += ["- in known_clean.md: %s" % ("yes" if known else "no"),
                  "- checked against the files: pending", ""]
    if not groups:
        lines.append("None.")
    with open(os.path.join(results, "clean_copies.md"), "w", encoding="utf-8",
              newline="\n") as handle:
        handle.write("\n".join(lines).rstrip("\n") + "\n")

    counts = {k: collections.defaultdict(collections.Counter)
              for k in ("copy", "capsule", "reader")}
    for o in found["outcomes"]:
        for key, name in (("copy", o["copy"]), ("reader", o["reader"]),
                          ("capsule", entries[o["copy"]]["capsule"])):
            counts[key][name][o["outcome"]] += 1
    matching.write_json(os.path.join(out, "working", "counts.json"), counts)
    print("templates %d, readings %d, shared on clean copies %d" % (
        len(seeding.TEMPLATES), len(found["readings"]), len(groups)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
