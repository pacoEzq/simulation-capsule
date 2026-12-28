#!/usr/bin/env python3
"""run_judges.py: ask the four judges about the pairs the script leaves open.

    PROBE_KEYFILE=... run_judges.py --out O --cap 55

Applies judge_rules.md. Same four models, same log of usage and same cap as
run_readers.py, and it needs every reading done. The pairs go in groups of
PAIRS_PER_GROUP, in an order drawn with the seed; the cap is checked before each
group with the worst case of the group. What the judges give as "no hit" passes
to the table of known_clean.md, which may leave pairs for a second round.
Standard library only.
"""

import argparse
import json
import os
import random
import sys

import match_findings as matching
import run_readers as readers
import seed_errors as seeding

PAIRS_PER_GROUP = 40

INTRO = """\
You judge one finding of a reader. The reader was given a set of files that
describes one finished flow simulation and was asked where the files contradict
themselves. You do not receive those files, nor any part of them.
"""
ENTRY = """\
Below are the finding, as the reader wrote it, and one entry. The entry records
a value that was changed in one file: its place, the old value, the new value
that the reader saw, and the witnesses, which are the places that still agree
with the old value.
"""
ITEM = """\
Below are the finding, as the reader wrote it, and one entry. Here the entry is
an incoherence that the files already had before any change was made to them.
"""


def rules(out):
    """The three answers, word for word, from judge_rules.md."""
    with open(os.path.join(out, "judge_rules.md"), encoding="utf-8") as handle:
        text = handle.read()
    return text.split("## The three answers\n")[1].split("\n## ")[0].strip()


def block(title, value):
    if not isinstance(value, str):
        value = json.dumps(value, indent=1, ensure_ascii=False)
    return "===== %s =====\n%s\n" % (title, value)


def judge_text(out, pair):
    parts = [INTRO, ENTRY if pair["kind"] == "error" else ITEM,
             rules(out) + "\n", "Answer with that JSON object and nothing "
             "else.\n", block("FINDING", pair["shown"]),
             block("ENTRY", pair["entry"])]
    if pair["items"]:
        parts.append(block(
            "INCOHERENCES THE FILES ALREADY HAD, NAMED IN PART BY THE FINDING",
            "\n".join("- " + i for i in pair["items"])))
    return "\n".join(parts)


def jobs_of(out, prices, pairs):
    jobs = []
    for pair in pairs:
        content = [{"type": "text", "text": judge_text(out, pair)}]
        for judge, model in readers.MODELS.items():
            request = readers.params(model, readers.JUDGE_MAX_TOKENS, content)
            jobs.append({"name": "%s-%s" % (pair["id"], judge),
                         "params": request,
                         "worst": readers.worst_of(prices, request)})
    return jobs


def run(ledger):
    out = ledger.out
    if any(r["state"] in ("missing", "retry")
           for r in matching.match(out)["readings"]):
        raise readers.Refused("the readings are not complete")
    ledger.collect()
    while True:
        pairs = sorted(matching.match(out)["pending"], key=lambda p: p["id"])
        if not pairs:
            break
        random.Random("%d/judges" % seeding.DEFAULT_SEED).shuffle(pairs)
        ledger.say("pairs to judge: %d" % len(pairs))
        for i in range(0, len(pairs), PAIRS_PER_GROUP):
            jobs = jobs_of(out, ledger.prices, pairs[i:i + PAIRS_PER_GROUP])
            left = ledger.run("votes", jobs, matching.parse_vote)
            if left:
                raise readers.Refused("%d votes without an answer; run it "
                                      "again" % len(left))
    ties = [tie for _, tie in matching.decisions(out).values()]
    ledger.say("pairs judged: %d, ties: %d, spent: %.4f dollars" % (
        len(ties), sum(ties), ledger.spent()))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--cap", type=float, required=True)
    args = parser.parse_args()
    try:
        return run(readers.Ledger(args.out, args.cap,
                                  readers.Service(readers.read_key())))
    except (readers.Refused, readers.NotSent) as reason:
        print("stopped: %s" % reason)
        return 2


if __name__ == "__main__":
    sys.exit(main())
