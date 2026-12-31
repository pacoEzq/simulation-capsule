#!/usr/bin/env python3
"""audit_capsule.py: audit, sanitize and check a Simulation Capsule before it leaves.

  audit    <capsule_dir> [--cleared-for public] [--redact-key KEY ...]
           [--previous disclosure.json] [--write]
           list what each file exposes and what nobody decided to send;
           with --write, leave disclosure.json in the capsule (cleared: false);
           with --previous, keep the decisions already taken and record as
           removed what the earlier audit found and this one no longer does
  resolve  <capsule_dir> --match TEXT --resolution accepted --reason "..."
           record a person's decision on the findings that contain TEXT
  sanitize <capsule_dir> <out_dir> [--redact-key KEY ...]
           write a copy without accidental exposure; the source is never edited
  clear    <capsule_dir> --by ALIAS --on YYYY-MM-DD
           sign the clearance; refused while a finding is open
  check    <capsule_dir>
           check disclosure.json against the files it clears (form, not judgment)

--redact-key names a line of setup.txt by its key, for what a solver writes
about the session and no question needs. The list is the recipe of each solver.

Standard library only. No solver is needed: the tool reads the capsule and nothing else.
A finding names the kind of thing found and where, never its value: a record that
repeated the date it flagged would carry that date out with the capsule.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys

KEYS = ("geometry", "operating_point", "method", "performance", "provenance")
MODES = ("stated", "inferable")
AUDIENCES = ("internal", "under_agreement", "public")
RESOLUTIONS = ("open", "removed", "accepted", "withheld")

# PNG chunks that describe the making of the file and not its pixels.
PNG_METADATA = (b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME")
PNG_SIG = b"\x89PNG\r\n\x1a\n"

# What each kind of file exposes before anyone looks: the starting row of the
# exposure matrix. A person edits it; the tool only proposes.
DEFAULT_EXPOSES = [
    (r"^setup\.txt$", {"geometry": "inferable", "operating_point": "stated",
                       "method": "stated", "provenance": "stated"}),
    (r"^summary\.json$", {"operating_point": "stated", "method": "stated",
                          "performance": "stated", "provenance": "stated"}),
    (r"^manifest\.json$", {"method": "stated", "provenance": "stated"}),
    (r"^features\.json$", {"performance": "stated"}),
    (r"^samples\.csv$", {"geometry": "inferable", "performance": "stated"}),
    (r"^(views|snapshots|diff)/.*\.png$", {"geometry": "stated", "performance": "stated"}),
    (r"^(planes|modes)/.*\.png$", {"geometry": "stated", "performance": "stated"}),
    (r"^(planes|modes)/.*\.csv$", {"geometry": "inferable", "performance": "stated"}),
    (r"^(signals|modes|diff)/", {"performance": "stated"}),
    (r"^diff\.json$", {"performance": "stated"}),
]

DATE = re.compile(
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, \d{4}(?:, [\d:]+ ?[AP]M)?"
    r"|\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?")
ABS_PATH = re.compile(r"(?:[A-Za-z]:\\[^\s\"<>]+|/(?:home|u|usr|opt|tmp|mnt|data|scratch|Users)/[^\s\"<>,]*)")
INFRA = re.compile(r"\b(workstation|cluster|laptop|hostname|queue|licen[cs]e server)\b", re.I)
UNIT_VALUE = re.compile(r"\b\d[\d.eE+\-]*\s?(?:m/s|kg/m\^3|Pa-s|Pa|K|m|kg/s|W|N)\b")
UNIT_KEY = re.compile(r"_(?:m|m_per_s|kg_per_m3|pa_s|pa|k|kg_per_s|w|n|s|hz)$")
NAME_LIST = re.compile(r"\[([A-Za-z_][\w.: ,\-]*)\]")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def capsule_files(root):
    out = []
    for folder, _, names in os.walk(root):
        for name in names:
            rel = os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")
            if rel != "disclosure.json":
                out.append(rel)
    return sorted(out)


def png_chunks(data):
    if data[:8] != PNG_SIG:
        raise ValueError("not a PNG")
    i = 8
    while i < len(data):
        (n,) = struct.unpack(">I", data[i:i + 4])
        yield data[i + 4:i + 8], data[i:i + 12 + n]
        i += 12 + n


def pixel_digest(data):
    """sha256 of the chunks that decide the pixels: header, palette, transparency, data."""
    h = hashlib.sha256()
    for kind, raw in png_chunks(data):
        if kind in (b"IHDR", b"PLTE", b"tRNS", b"IDAT"):
            h.update(raw)
    return h.hexdigest()


def default_exposes(rel):
    for pattern, exposes in DEFAULT_EXPOSES:
        if re.search(pattern, rel):
            return dict(exposes)
    return {}


def finding(rel, key, what):
    return {"file": rel, "kind": key, "what": what, "resolution": "open"}


def audit(root, keys=()):
    keys = [k.lower() for k in keys]
    artifacts, findings = [], []
    for rel in capsule_files(root):
        path = os.path.join(root, rel)
        exposes = default_exposes(rel)
        if rel.endswith(".png"):
            data = open(path, "rb").read()
            for kind, raw in png_chunks(data):
                if kind in PNG_METADATA:
                    what = "a %s chunk with %s" % (kind.decode(), "a date" if kind == b"tIME" else "metadata")
                    exposes["provenance"] = "stated"
                    findings.append(finding(rel, "provenance", what))
        else:
            text = open(path, encoding="utf-8", errors="replace").read()
            lines = text.splitlines()
            for n, line in enumerate(lines, 1):
                for rx, label in ((DATE, "a date"), (ABS_PATH, "an absolute path")):
                    if rx.search(line) and rel != "manifest.json":
                        findings.append(finding(rel, "provenance", "line %d: %s" % (n, label)))
                head, sep, _ = line.partition(":")
                if sep and head.strip().lower() in keys and "<removed>" not in line:
                    findings.append(finding(rel, "provenance",
                                            "line %d: session key %s" % (n, head.strip())))
                m = INFRA.search(line)
                if m:
                    findings.append(finding(rel, "provenance",
                                            "line %d names the computing environment" % n))
            if rel == "setup.txt":
                units = UNIT_VALUE.findall(text)
                if units:
                    findings.append(finding(rel, "operating_point",
                                            "%d values with units" % len(units)))
                names = sorted({x.strip() for group in NAME_LIST.findall(text)
                                for x in group.split(",") if re.match(r"^[A-Za-z_][\w.]*$", x.strip())})
                given = [x for x in names if re.search(r"[_.\d]", x)]
                if given:
                    findings.append(finding(rel, "provenance",
                                            "%d object names given by the author" % len(given)))
            if rel == "summary.json":
                try:
                    doc = json.loads(text)
                except ValueError:
                    doc = {}
                geo = doc.get("geometry")
                if isinstance(geo, dict) and geo:
                    exposes["geometry"] = "stated"
                    findings.append(finding(rel, "geometry",
                                            "geometry block states %d proportions of the body: %s"
                                            % (len(geo), ", ".join(geo))))
                ref = doc.get("reference")
                if isinstance(ref, dict):
                    dims = [k for k in ref if UNIT_KEY.search(k.lower())]
                    if dims:
                        findings.append(finding(rel, "operating_point",
                                                "reference block carries %d dimensional values: %s"
                                                % (len(dims), ", ".join(dims))))
        entry = {"file": rel}
        if rel != "manifest.json":  # written after this file, so its bytes cannot be pinned here
            entry["sha256"] = sha256(path)
        entry["exposes"] = exposes
        artifacts.append(entry)
    images = [a["file"] for a in artifacts if a["file"].endswith(".png")]
    for folder in sorted({f.split("/")[0] for f in images if "/" in f}):
        n = sum(1 for f in images if f.startswith(folder + "/"))
        findings.append(finding(folder + "/", "geometry",
                                "%d images show the body or its section" % n))
    return artifacts, findings


def load_disclosure(capsule):
    path = os.path.join(capsule, "disclosure.json")
    if not os.path.exists(path):
        sys.exit("no disclosure.json in " + capsule)
    return path, json.load(open(path, encoding="utf-8"))


def save_disclosure(path, doc):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def cmd_audit(args):
    artifacts, findings = audit(args.capsule, args.redact_key)
    if args.previous:
        old = json.load(open(args.previous, encoding="utf-8")).get("findings", [])
        seen = {(f["file"], f["kind"], f["what"]): f for f in findings}
        for f in old:
            now = seen.get((f.get("file"), f.get("kind"), f.get("what")))
            if now is not None:
                for k in ("resolution", "reason"):
                    if k in f:
                        now[k] = f[k]
            else:
                gone = dict(f)
                if gone.get("resolution") != "withheld":
                    gone["resolution"] = "removed"
                    gone.pop("reason", None)
                findings.append(gone)
    name = os.path.basename(os.path.normpath(args.capsule))
    doc = {"capsule": name, "cleared_for": args.cleared_for,
           "cleared": False, "artifacts": artifacts, "findings": findings}
    order = {k: i for i, k in enumerate(KEYS)}
    print("%s: %d files, %d findings" % (name, len(artifacts), len(findings)))
    for a in artifacts:
        row = "  ".join("%s=%s" % (k, a["exposes"][k]) for k in KEYS if k in a["exposes"])
        print("  %-36s %s" % (a["file"], row))
    for f in sorted(findings, key=lambda f: (order[f["kind"]], f["file"])):
        print("  [%s] %-8s %s: %s" % (f["kind"], f["resolution"], f["file"], f["what"]))
    if args.write:
        out = os.path.join(args.capsule, "disclosure.json")
        save_disclosure(out, doc)
        print("wrote", out)
    return 0


def cmd_resolve(args):
    path, doc = load_disclosure(args.capsule)
    if args.resolution == "accepted" and not args.reason:
        sys.exit("accepted needs --reason")
    hits = [f for f in doc.get("findings", []) if args.match in f["file"] + " " + f["what"]]
    if not hits:
        sys.exit("no finding matches: " + args.match)
    for f in hits:
        f["resolution"] = args.resolution
        f.pop("reason", None)
        if args.reason:
            f["reason"] = args.reason
        print("  %s: %s: %s" % (args.resolution, f["file"], f["what"]))
    doc["cleared"] = False
    for k in ("cleared_by", "cleared_on"):
        doc.pop(k, None)
    save_disclosure(path, doc)
    return 0


def cmd_clear(args):
    path, doc = load_disclosure(args.capsule)
    still_open = sum(f.get("resolution") == "open" for f in doc.get("findings", []))
    if still_open:
        sys.exit("refused: %d findings open" % still_open)
    out = {}
    for k, v in doc.items():
        if k in ("cleared_by", "cleared_on"):
            continue
        out[k] = True if k == "cleared" else v
        if k == "cleared":
            out["cleared_by"], out["cleared_on"] = args.by, args.on
    save_disclosure(path, out)
    print("cleared for %s by %s on %s" % (out.get("cleared_for"), args.by, args.on))
    return 0


def cmd_sanitize(args):
    if os.path.exists(args.out):
        sys.exit("refusing to write into an existing path: " + args.out)
    shutil.copytree(args.capsule, args.out)
    stale = os.path.join(args.out, "disclosure.json")
    if os.path.exists(stale):
        os.remove(stale)  # a clearance belongs to the bytes it was written for
    keys = [k.lower() for k in args.redact_key]
    report = []
    for rel in capsule_files(args.out):
        path = os.path.join(args.out, rel)
        if rel.endswith(".png"):
            data = open(path, "rb").read()
            kept, dropped = [PNG_SIG], []
            for kind, raw in png_chunks(data):
                if kind in PNG_METADATA:
                    dropped.append(kind.decode())
                else:
                    kept.append(raw)
            if dropped:
                clean = b"".join(kept)
                if pixel_digest(clean) != pixel_digest(data):
                    sys.exit("pixel data changed in " + rel)
                open(path, "wb").write(clean)
                report.append("%s: removed %s, pixel data identical" % (rel, ", ".join(dropped)))
        elif rel.endswith(".txt"):
            raw = open(path, "rb").read()
            eol = b"\r\n" if b"\r\n" in raw else b"\n"
            lines = raw.decode("utf-8").split(eol.decode())
            for n, line in enumerate(lines):
                head, sep, _ = line.partition(":")
                hit = sep and (head.strip().lower() in keys
                               or DATE.search(line) or ABS_PATH.search(line))
                if hit and "<removed>" not in line:
                    lines[n] = head + ": <removed>"
                    report.append("%s line %d: %s" % (rel, n + 1, head.strip()))
            open(path, "wb").write(eol.join(x.encode("utf-8") for x in lines))
    print("sanitized copy in %s, %d changes" % (args.out, len(report)))
    for line in report:
        print("  " + line)
    return 0


def cmd_check(args):
    path = os.path.join(args.capsule, "disclosure.json")
    if not os.path.exists(path):
        sys.exit("no disclosure.json in " + args.capsule)
    doc = json.load(open(path, encoding="utf-8"))
    bad = []
    if doc.get("cleared_for") not in AUDIENCES:
        bad.append("cleared_for is not one of " + ", ".join(AUDIENCES))
    listed = {a.get("file"): a for a in doc.get("artifacts", [])}
    on_disk = capsule_files(args.capsule)
    for rel in on_disk:
        if rel not in listed:
            bad.append("file not listed: " + rel)
        elif rel == "manifest.json":
            if "sha256" in listed[rel]:
                bad.append("manifest.json is listed without a sha256, and here it has one")
        elif listed[rel].get("sha256") != sha256(os.path.join(args.capsule, rel)):
            bad.append("sha256 does not match: " + rel)
    for rel in listed:
        if rel not in on_disk:
            bad.append("listed file is not in the capsule: " + str(rel))
        for k, v in listed[rel].get("exposes", {}).items():
            if k not in KEYS or v not in MODES:
                bad.append("%s: exposes %s=%s is outside the vocabulary" % (rel, k, v))
    still_open = 0
    for f in doc.get("findings", []):
        if f.get("kind") not in KEYS or f.get("resolution") not in RESOLUTIONS:
            bad.append("finding outside the vocabulary: " + str(f.get("what")))
        if f.get("resolution") == "accepted" and not f.get("reason"):
            bad.append("accepted without a reason: " + str(f.get("what")))
        still_open += f.get("resolution") == "open"
    if doc.get("cleared") is True:
        if still_open:
            bad.append("cleared is true with %d findings open" % still_open)
        for k in ("cleared_by", "cleared_on"):
            if not doc.get(k):
                bad.append("cleared is true without " + k)
    print("disclosure check: %d files, %d findings, %d open, cleared %s"
          % (len(on_disk), len(doc.get("findings", [])), still_open, doc.get("cleared")))
    for line in bad:
        print("  FAIL " + line)
    print("PASS" if not bad else "FAIL (%d)" % len(bad))
    return 1 if bad else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit")
    a.add_argument("capsule")
    a.add_argument("--cleared-for", default="public", choices=AUDIENCES)
    a.add_argument("--redact-key", action="append", default=[])
    a.add_argument("--previous")
    a.add_argument("--write", action="store_true")
    a.set_defaults(run=cmd_audit)
    r = sub.add_parser("resolve")
    r.add_argument("capsule")
    r.add_argument("--match", required=True)
    r.add_argument("--resolution", required=True, choices=RESOLUTIONS)
    r.add_argument("--reason")
    r.set_defaults(run=cmd_resolve)
    k = sub.add_parser("clear")
    k.add_argument("capsule")
    k.add_argument("--by", required=True)
    k.add_argument("--on", required=True)
    k.set_defaults(run=cmd_clear)
    s = sub.add_parser("sanitize")
    s.add_argument("capsule")
    s.add_argument("out")
    s.add_argument("--redact-key", action="append", default=[])
    s.set_defaults(run=cmd_sanitize)
    c = sub.add_parser("check")
    c.add_argument("capsule")
    c.set_defaults(run=cmd_check)
    args = p.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
