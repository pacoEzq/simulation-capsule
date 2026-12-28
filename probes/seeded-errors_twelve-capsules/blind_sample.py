#!/usr/bin/env python3
"""blind_sample.py: 30 pairs of finding and error for a blind review.

    blind_sample.py --out O

Draws with the seed among all the pairs of a finding and a candidate error,
those the script decided and those the judges did. results/blind_sample.md has
the pairs without the verdict, nor who gave it; working/blind_key.json has the
verdicts, to be opened after the review. Standard library only.
"""

import argparse
import os
import random
import sys

import match_findings as matching
import run_judges as judges
import seed_errors as seeding

SIZE = 30


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    out = parser.parse_args().out
    found = matching.match(out)
    if found["pending"] or any(r["state"] in ("missing", "retry")
                               for r in found["readings"]):
        print("nothing written: there are readings or pairs open")
        return 2
    pairs = sorted(found["pairs"], key=lambda p: p["id"])
    rng = random.Random("%d/blind" % seeding.DEFAULT_SEED)
    chosen = rng.sample(pairs, min(SIZE, len(pairs)))
    lines = ["# Pairs for a blind review", "",
             "For each pair: hit, no hit or known before, as in "
             "judge_rules.md.", ""]
    for n, pair in enumerate(chosen, 1):
        lines += ["## Pair %d" % n, "", "```",
                  judges.block("FINDING", pair["shown"])
                  + judges.block("ENTRY", pair["entry"]) + "```", "",
                  "Answer:", ""]
    os.makedirs(os.path.join(out, "results"), exist_ok=True)
    with open(os.path.join(out, "results", "blind_sample.md"), "w",
              encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))
    matching.write_json(
        os.path.join(out, "working", "blind_key.json"),
        [{"pair": n, "id": p["id"], "answer": p["answer"], "by": p["by"]}
         for n, p in enumerate(chosen, 1)])
    print("pairs in the sample: %d of %d" % (len(chosen), len(pairs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
