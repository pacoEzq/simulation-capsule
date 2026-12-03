#!/usr/bin/env python3
"""capsule_ledger.py: measure the token cost of a Simulation Capsule.

The series reports a token ledger in every part: what the new artifact weighs,
what the capsule weighs, and what share of the budget that is. Until now those
figures were counted by hand, once per part, in whatever shell was open. This
measures them, so the number in a post and the number in the repository come
from the same place.

Character counts are exact. Tokens are a conversion, declared per kind of
file, because numeric CSV packs denser than prose and an image does not have
characters at all. Since SPEC 0.18 the rates are measured ones: the tokens
count_tokens reported with claude-fable-5-2 on 2026-11-30 for the 158
distinct files of the 25 capsules of this repository at 3e0a61f, divided
into their characters, kind by kind. The Claude 5.5 models gave the same
counts where they were compared.

                              claude (default)   estimated, until 0.17
    text report (setup.txt)   2.06               3.5   characters per token
    JSON                      2.13               4.0
    numeric CSV               1.48               2.5
    source code and other     2.06, not measured 3.5
    PNG at 1024 px            1000 tokens each   1200

An image is not a flat cost: the 59 measured ran from 520 to 1371 tokens,
1009 on average, so the image figure is always flagged. On the thirteen
capsules of examples/ the converted total falls within 3% of the count for
twelve and 7.5% above it for the one with most images.

--rates estimated converts at the rates every figure before Part 9 was
published with, so those tables can be regenerated. --rates o200k gives the
column of another tokenizer, measured on text on 2026-11-27; its image
figure is the Claude one, not measured.

Usage:
    python capsule_ledger.py examples/*/
    python capsule_ledger.py examples/*/ --markdown
    python capsule_ledger.py examples/*/ --json
    python capsule_ledger.py examples/*/ --budget 95000 --window 200000
    python capsule_ledger.py examples/*/ --rates estimated

Standard library only. Shares its directory walk with check_capsule.py so that
the ledger and the validator can never disagree about what is in a capsule.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_capsule import walk_capsule, read_text  # noqa: E402

TOOL_VERSION = "2.0"
DEFAULT_BUDGET = 95000
DEFAULT_WINDOW = 200000

# Label of each kind of file.
KINDS = {
    "setup_report": "setup report",
    "json": "JSON",
    "csv": "numeric CSV",
    "code": "source",
    "image": "image",
    "other": "text",
}

# Characters per token for each kind of text, and tokens per image. "claude"
# is count_tokens with claude-fable-5-2 on 2026-11-30, totals per kind over
# the 158 distinct files of the repository at 3e0a61f; source and other text
# were not in the sample and take the rate of the setup report. "estimated"
# are the rates the series declared until SPEC 0.17. "o200k" is the tiktoken
# encoding on the text of twelve capsules, 2026-11-27. Each set carries the
# budget its figures were published against, the default of --budget.
DEFAULT_RATES = "claude"
RATES = {
    "claude": {
        "setup_report": 2.06, "json": 2.13, "csv": 1.48,
        "code": 2.06, "other": 2.06, "image": 1000, "budget": 95000,
        "source": "claude-fable-5-2, count_tokens, measured 2026-11-30",
    },
    "estimated": {
        "setup_report": 3.5, "json": 4.0, "csv": 2.5,
        "code": 3.5, "other": 3.5, "image": 1200, "budget": 60000,
        "source": "declared until SPEC 0.17, not measured",
    },
    "o200k": {
        "setup_report": 3.44, "json": 2.86, "csv": 1.58,
        "code": 3.44, "other": 3.44, "image": 1000, "budget": 95000,
        "source": "o200k, text measured 2026-11-27, images not measured",
    },
}

# Which part of the series introduces each artifact.
PART = {
    "setup.txt": "T1",
    "summary.json": "T2",
    "planes": "T3",
    "samples.csv": "T4",
    "features.json": "T5",
    "views": "T6",
    "diff": "T6b",
    "diff.json": "T6b",
    "manifest.json": "T7",
    "signals": "T8",
    "modes": "T9",
    "snapshots": "T8/T9",
    "disclosure.json": "T10",
}


def classify(rel):
    """Return (kind, layer) for a path relative to the capsule root."""
    parts = rel.replace("\\", "/").split("/")
    layer = parts[0] if len(parts) > 1 else parts[0]
    name = parts[-1].lower()
    if name == "setup.txt":
        kind = "setup_report"
    elif name.endswith(".png"):
        kind = "image"
    elif name.endswith(".json"):
        kind = "json"
    elif name.endswith(".csv"):
        kind = "csv"
    elif name.endswith((".java", ".py")):
        kind = "code"
    else:
        kind = "other"
    return kind, layer


def two_significant(value):
    """Round to two significant figures, the series reporting rule."""
    if value <= 0:
        return 0
    magnitude = 10 ** (len(str(int(value))) - 2)
    if magnitude < 1:
        magnitude = 1
    return int(round(value / magnitude) * magnitude)


def measure_file(root, rel, rates=DEFAULT_RATES):
    """Return a record for one artifact."""
    path = os.path.join(root, rel)
    kind, layer = classify(rel)
    size = os.path.getsize(path)
    record = {
        "path": rel.replace("\\", "/"),
        "layer": layer,
        "kind": kind,
        "part": PART.get(layer, PART.get(os.path.basename(rel), "")),
        "bytes": size,
        "characters": None,
        "crlf": False,
        "tokens": None,
        "estimated": False,
    }
    if kind == "image":
        record["tokens"] = RATES[rates]["image"]
        record["estimated"] = True
        return record
    try:
        text, _ = read_text(path)
    except (ValueError, OSError):
        record["tokens"] = 0
        record["note"] = "unreadable as text, counted as zero"
        return record
    record["characters"] = len(text)
    record["crlf"] = "\r\n" in text
    rate = RATES[rates][kind]
    record["tokens"] = int(round(len(text) / rate))
    return record


def measure_capsule(root, budget, window, rates=DEFAULT_RATES):
    entries = walk_capsule(root)
    records = [measure_file(root, rel, rates) for rel in entries]
    by_layer = {}
    for record in records:
        bucket = by_layer.setdefault(record["layer"], {
            "layer": record["layer"], "part": record["part"],
            "files": 0, "characters": 0, "tokens": 0, "estimated": False})
        bucket["files"] += 1
        bucket["characters"] += record["characters"] or 0
        bucket["tokens"] += record["tokens"]
        bucket["estimated"] |= record["estimated"]
    total_tokens = sum(r["tokens"] for r in records)
    total_chars = sum(r["characters"] or 0 for r in records)
    return {
        "capsule": os.path.basename(os.path.normpath(root)),
        "tool_version": TOOL_VERSION,
        "rates": rates,
        "files": len(records),
        "characters": total_chars,
        "tokens": total_tokens,
        "tokens_2sf": two_significant(total_tokens),
        "budget_share": total_tokens / budget if budget else None,
        "window_share": total_tokens / window if window else None,
        "crlf": any(r["crlf"] for r in records),
        "artifacts": records,
        "layers": sorted(by_layer.values(), key=lambda b: b["layer"]),
    }


def format_text(results, budget, window):
    lines = []
    for result in results:
        lines.append("capsule: %s" % result["capsule"])
        lines.append("  %-28s %10s %10s %8s"
                     % ("layer", "chars", "tokens", "part"))
        for layer in result["layers"]:
            chars = "%d" % layer["characters"] if layer["characters"] else "n/a"
            label = layer["layer"]
            if "." not in label:
                label += "/"
            lines.append("  %-28s %10s %10d %8s"
                         % (label, chars, layer["tokens"], layer["part"]))
        lines.append("  %-28s %10d %10d"
                     % ("TOTAL", result["characters"], result["tokens"]))
        lines.append("  %s tokens at two significant figures, %.0f%% of the "
                     "%d token budget, %.0f%% of the %d token window"
                     % (f"{result['tokens_2sf']:,}",
                        100 * result["budget_share"], budget,
                        100 * result["window_share"], window))
        if result["crlf"]:
            lines.append("  note: CRLF line endings inflate the character "
                         "count by one per line")
        lines.append("")
    return "\n".join(lines)


def conversion_note(rates):
    """The sentence that says which conversion a table was made with."""
    if rates == "estimated":
        return ("Character counts measured. Tokens converted at the declared "
                "rate per artifact type: 3.5 characters per token for the "
                "setup report and source, 4.0 for JSON, 2.5 for numeric CSV, "
                "and a flat 1,200 tokens per 1024 px image, which is model "
                "dependent. These are the rates of the series until SPEC "
                "0.17, not measured.")
    r = RATES[rates]
    return ("Character counts measured. Tokens converted at measured rates "
            "(%s): %.2f characters per token for the setup report, source "
            "and other text, %.2f for JSON, %.2f for numeric CSV, and %s "
            "tokens per 1024 px image, which is model dependent."
            % (r["source"], r["setup_report"], r["json"], r["csv"],
               f"{r['image']:,}"))


def format_markdown(results, budget, window, rates=DEFAULT_RATES):
    lines = ["## Token cost by artifact", "", conversion_note(rates), ""]
    layers = []
    for result in results:
        for layer in result["layers"]:
            if layer["layer"] not in layers:
                layers.append(layer["layer"])
    layers.sort(key=lambda name: (PART.get(name, "ZZ"), name))

    header = "| Artifact | Part | " + " | ".join(
        r["capsule"].replace("capsule_", "") for r in results) + " |"
    lines.append(header)
    lines.append("|" + "---|" * (len(results) + 2))
    for name in layers:
        cells = []
        for result in results:
            found = [l for l in result["layers"] if l["layer"] == name]
            cells.append(f"{found[0]['tokens']:,}" if found else "")
        label = name if "." in name else name + "/"
        lines.append("| `%s` | %s | %s |"
                     % (label, PART.get(name, ""), " | ".join(cells)))
    measured = [sum(a["tokens"] for a in r["artifacts"]
                    if not a["estimated"]) for r in results]
    estimated = [sum(a["tokens"] for a in r["artifacts"]
                     if a["estimated"]) for r in results]
    text_row, image_row = (("Text, measured", "Images, estimated")
                           if rates == "estimated" else
                           ("Text, at measured rates",
                            "Images, at %s each" % f"{RATES[rates]['image']:,}"))
    lines.append("| %s | | %s |"
                 % (text_row, " | ".join(f"{v:,}" for v in measured)))
    lines.append("| %s | | %s |"
                 % (image_row, " | ".join(f"{v:,}" for v in estimated)))
    lines.append("| **Total** | | %s |" % " | ".join(
        f"**{r['tokens_2sf']:,}**" for r in results))
    lines.append("| Share of a %s token budget | | %s |" % (f"{budget:,}", " | ".join(
        "%.0f%%" % (100 * r["budget_share"]) for r in results)))
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Measure the token cost of one or more Simulation "
                    "Capsules.")
    parser.add_argument("capsules", nargs="+")
    parser.add_argument("--budget", type=int, default=None,
                        help="token budget; by default the one of the rates, "
                             "95000, or 60000 with --rates estimated")
    parser.add_argument("--window", type=int, default=DEFAULT_WINDOW)
    parser.add_argument("--markdown", action="store_true",
                        help="emit a table ready to paste into a post")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--per-file", action="store_true",
                        help="list every artifact instead of every layer")
    parser.add_argument("--rates", choices=sorted(RATES),
                        default=DEFAULT_RATES,
                        help="the conversion to tokens: measured for Claude "
                             "(default), the estimate of the series until "
                             "SPEC 0.17, or another tokenizer")
    parser.add_argument("--fail-over", type=int, metavar="N",
                        help="exit 1 if any capsule exceeds N tokens, so the "
                             "budget can be enforced rather than reported")
    args = parser.parse_args(argv)
    if args.budget is None:
        args.budget = RATES[args.rates]["budget"]

    results = []
    for root in args.capsules:
        if not os.path.isdir(root):
            sys.stderr.write("not a directory: %s\n" % root)
            return 2
        results.append(measure_capsule(root, args.budget, args.window,
                                       args.rates))

    over = [r for r in results
            if args.fail_over and r["tokens"] > args.fail_over]

    if args.as_json:
        print(json.dumps(results, indent=2))
    elif args.markdown:
        print(format_markdown(results, args.budget, args.window, args.rates))
    elif args.per_file:
        for result in results:
            print("capsule: %s" % result["capsule"])
            for record in result["artifacts"]:
                chars = record["characters"]
                print("  %-34s %9s %8d  %s"
                      % (record["path"],
                         f"{chars:,}" if chars is not None else "n/a",
                         record["tokens"],
                         "estimated" if record["estimated"] else "measured"))
            print()
    else:
        print(format_text(results, args.budget, args.window))

    for result in over:
        sys.stderr.write("over budget: %s costs %d tokens, the limit is %d\n"
                         % (result["capsule"], result["tokens"],
                            args.fail_over))
    return 1 if over else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # piping into head is normal usage
        os._exit(0)
