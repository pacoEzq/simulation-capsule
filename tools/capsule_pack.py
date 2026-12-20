#!/usr/bin/env python3
"""capsule_pack.py: the pack of a Simulation Capsule, and the read receipt.

A reader that loses part of a capsule on the way (a command output cut short, a
file that did not load) cannot tell the loss from a capsule that does not carry
the answer, and says "it is not in the files". The pack lets it tell. It is a
reading form of the capsule: one text file holding every text file of the
capsule, each between a begin line and an end line, the end line carrying a
short mark taken from the file's hash, and a last line that closes the pack.
A reader that saw a file's begin line and its end line, and no truncation
notice between them, has that file whole. Of the others it says "cut" or "not
read", and makes no claim about what they contain.

The capsule does not change. Its files keep their bytes and their hashes; the
pack is derived from them and is written outside the capsule folder. Images do
not go into the pack: its header lists them, and they travel next to it.

    python capsule_pack.py --pack CAPSULE_DIR [-o OUT]
    python capsule_pack.py --receipt PACK [--verify]
    python capsule_pack.py --compare RECEIPT CAPSULE_DIR

--pack writes the pack, by default next to the capsule folder as
<capsule>.pack.txt. The same capsule gives the same pack byte for byte, so a
pack can be frozen with its sha256.

--receipt prints the receipt a reader would give for exactly the text in PACK:
whole, cut or not read for each text file listed in the header. --verify also
recomputes each mark from the text between the two lines, which a script can do
and a language model cannot; it is what catches a silent cut inside a file.

--compare reads a receipt a reader gave, as text, and checks it against the
capsule: each mark of a file the reader calls whole is recomputed from the
file. It sorts what the receipt says into confirmed, whole without a mark,
declared cut or not read, left out, and false. False is only what can be shown
false: a whole file whose mark is wrong, a name the capsule does not have,
another capsule's name, another SPEC version, one file given two states, or
more images seen than the capsule has. A whole file without a mark is a claim
without proof, not a false one.

Exit codes follow grep: 0 confirmed (--receipt: the pack arrived whole), 1
incomplete, 2 error (bad usage, a missing file or folder), 3 false (--compare
only).

Order: setup.txt and summary.json first, then every other text file by path.
The mark is the first six hexadecimal digits of the sha256 of the file's bytes,
which enter the pack unchanged. A file that does not end in a line break gets
one before its end line; the mark is still that of the file.

Standard library only. Shares its directory walk with check_capsule.py.
"""

import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_capsule import walk_capsule, read_text  # noqa: E402

TOOL_VERSION = "0.3"
EXIT_CONFIRMED, EXIT_INCOMPLETE, EXIT_ERROR, EXIT_FALSE = 0, 1, 2, 3
MARK_DIGITS = 6
FIRST = ("setup.txt", "summary.json")
IMAGE_SUFFIXES = (".png",)

HEAD = "=== simulation capsule pack: %s, %s ==="
BEGIN = "=== begin %s ==="
END = "=== end %s %s ==="
CLOSE = "=== end of pack: %d text files ==="

HEAD_RE = re.compile(r"^=== simulation capsule pack: (.+), (SPEC [^,]+|SPEC not declared) ===$")
TEXT_RE = re.compile(r"^text files: (\d+) \((.*)\)$")
IMAGES_RE = re.compile(r"^images: (\d+)")
BEGIN_RE = re.compile(r"^=== begin (.+) ===$")
END_RE = re.compile(r"^=== end (.+) ([0-9a-f]{%d}) ===$" % MARK_DIGITS)
CLOSE_RE = re.compile(r"^=== end of pack: (\d+) text files ===$")
# A line that could be read as framing. No text file may carry one.
FRAME_RE = re.compile(r"^=== (begin |end |simulation capsule pack: )")
# Notices that tools leave where they cut an output. A reader that sees one
# between a begin line and an end line has that file cut.
NOTICE_RE = re.compile(r"(truncated|\[\.\.\.|\.\.\. ?\d+ (more )?(lines|characters|chars))",
                       re.IGNORECASE)


class PackError(Exception):
    pass


def mark_of(data):
    return hashlib.sha256(data).hexdigest()[:MARK_DIGITS]


def declared_version(root):
    """SPEC version a capsule declares: summary.json first, then manifest.json."""
    for name in ("summary.json", "manifest.json"):
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8-sig") as handle:
                value = json.load(handle).get("spec_version")
        except (ValueError, OSError, AttributeError):
            continue
        if value:
            return "SPEC %s" % value
    return "SPEC not declared"


def order(texts):
    first = [name for name in FIRST if name in texts]
    rest = sorted(name for name in texts if name not in FIRST)
    return first + rest


def inventory(root):
    """Return (text files in pack order, images), paths with '/'."""
    texts, images = [], []
    for rel in walk_capsule(root):
        rel = rel.replace(os.sep, "/")
        (images if rel.lower().endswith(IMAGE_SUFFIXES) else texts).append(rel)
    return order(texts), sorted(images)


def build_pack(root):
    """Return the pack of the capsule at root, as bytes."""
    root = os.path.normpath(root)
    if not os.path.isdir(root):
        raise PackError("%s is not a folder" % root)
    name = os.path.basename(root)
    texts, images = inventory(root)
    if not texts:
        raise PackError("%s has no text files" % name)
    head = [
        HEAD % (name, declared_version(root)),
        "text files: %d (%s)" % (len(texts), ", ".join(texts)),
        ("images: %d, not in this file (%s)" % (len(images), ", ".join(images))
         if images else "images: 0"),
        "order: setup.txt and summary.json first, then by path",
        "each file below sits between a begin line and an end line;"
        " the pack closes with an end-of-pack line",
    ]
    out = [("\n".join(head) + "\n").encode("utf-8")]
    for rel in texts:
        path = os.path.join(root, *rel.split("/"))
        with open(path, "rb") as handle:
            data = handle.read()
        try:
            text, _ = read_text(path)
        except ValueError as exc:
            raise PackError("%s: %s" % (rel, exc))
        for line in text.splitlines():
            if FRAME_RE.match(line):
                raise PackError("%s carries a line that reads as framing: %r"
                                % (rel, line[:60]))
        out.append((BEGIN % rel + "\n").encode("utf-8"))
        out.append(data)
        if data and not data.endswith(b"\n"):
            out.append(b"\n")
        out.append((END % (rel, mark_of(data)) + "\n").encode("utf-8"))
    out.append((CLOSE % len(texts) + "\n").encode("utf-8"))
    return b"".join(out)


def write_pack(root, out=None):
    root = os.path.normpath(os.path.abspath(root))
    if out is None:
        out = os.path.join(os.path.dirname(root), os.path.basename(root) + ".pack.txt")
    target = os.path.abspath(out)
    try:
        inside = os.path.commonpath([root, target]) == root
    except ValueError:  # another drive on Windows
        inside = False
    if inside:
        raise PackError("the pack goes outside the capsule folder, not in %s" % target)
    data = build_pack(root)
    with open(target, "wb") as handle:
        handle.write(data)
    return target, data


def receipt(text, verify=False):
    """Read a pack as received, possibly cut, and say what arrived.

    Returns a dict: capsule, version, listed (text files the header lists, or
    None if the header did not arrive), images (count listed), whole
    [(name, mark)], cut [name], not_read [name], closed (bool).
    """
    lines = text.split("\n")
    capsule = version = None
    listed, images = None, None
    whole, cut, seen = [], [], set()
    current, body, noticed = None, [], False
    closed = False
    for line in lines:
        bare = line[:-1] if line.endswith("\r") else line
        match = HEAD_RE.match(bare)
        if match and current is None:
            capsule, version = match.group(1), match.group(2)
            continue
        match = TEXT_RE.match(bare)
        if match and current is None and listed is None:
            listed = [n for n in match.group(2).split(", ") if n]
            continue
        match = IMAGES_RE.match(bare)
        if match and current is None and images is None:
            images = int(match.group(1))
            continue
        match = BEGIN_RE.match(bare)
        if match:
            if current is not None:
                cut.append(current)
            current, body, noticed = match.group(1), [], False
            seen.add(current)
            continue
        match = END_RE.match(bare)
        if match and current is not None and match.group(1) == current:
            ok = not noticed
            if ok and verify:
                data = "\n".join(body).encode("utf-8")
                ok = match.group(2) in (mark_of(data + b"\n"), mark_of(data))
            if ok:
                whole.append((current, match.group(2)))
            else:
                cut.append(current)
            current = None
            continue
        match = CLOSE_RE.match(bare)
        if match and current is None:
            closed = True
            continue
        if current is not None:
            body.append(line)
            if NOTICE_RE.search(bare):
                noticed = True
    if current is not None:
        cut.append(current)
    names = listed if listed is not None else sorted(seen)
    not_read = [n for n in names if n not in seen]
    return {
        "capsule": capsule, "version": version, "listed": listed,
        "images": images, "whole": whole, "cut": cut,
        "not_read": not_read, "closed": closed,
    }


def complete(result):
    """True only if the header arrived, every listed file arrived whole and
    the pack closed."""
    return (result["capsule"] is not None and result["listed"] is not None
            and result["closed"]
            and not result["cut"] and not result["not_read"]
            and len(result["whole"]) == len(result["listed"]))


def format_receipt(result):
    listed = result["listed"]
    total = len(listed) if listed is not None else "?"
    lines = ["read receipt: %s, %s" % (result["capsule"] or "header not seen",
                                       result["version"] or "version not seen")]
    lines.append("whole: %d of %s (%s)" % (
        len(result["whole"]), total,
        ", ".join("%s %s" % pair for pair in result["whole"]) or "none"))
    lines.append("cut: %s" % (", ".join(result["cut"]) or "none"))
    lines.append("not read: %s" % (", ".join(result["not_read"]) or "none"))
    if result["images"] is None:
        lines.append("images: header not seen")
    else:
        lines.append("images: %d listed, not in this file" % result["images"])
    lines.append("end of pack: %s" % ("seen" if result["closed"] else "not seen"))
    return "\n".join(lines)


RECEIPT_HEAD_RE = re.compile(r"^read receipt:\s*(.+?),\s*(SPEC .+)$", re.IGNORECASE)
RECEIPT_LINE_RE = re.compile(r"^(whole|cut|not read|images)\s*:\s*(.*)$", re.IGNORECASE)
WHOLE_RE = re.compile(r"^\d+\s+of\s+\S+\s*\((.*)\)\s*$")
COUNT_RE = re.compile(r"^(\d+)\b")
NONE_WORDS = ("", "none", "-")
ELLIPSIS = ("...", "\u2026")  # a reader that elides names leaves them out
STATES = ("whole", "cut", "not read")


def same_version(a, b):
    """Two version strings name the same SPEC: case and spacing aside."""
    def norm(value):
        return " ".join(value.split()).lower()
    return norm(a) == norm(b)


def parse_receipt(text):
    """Read a receipt as a reader wrote it. Tolerates list markers and case.

    Returns capsule, version, images (the line as written), images_seen (its
    first number, or None) and entries: (name, state, mark) in the order
    written, mark None where none was given.
    """
    out = {"capsule": None, "version": None, "images": None, "images_seen": None,
           "entries": []}
    for raw in text.splitlines():
        line = raw.strip().lstrip("-*> ").strip().strip("`")
        match = RECEIPT_HEAD_RE.match(line)
        if match:
            out["capsule"], out["version"] = match.group(1).strip(), match.group(2).strip()
            continue
        match = RECEIPT_LINE_RE.match(line)
        if not match:
            continue
        key, value = match.group(1).lower(), match.group(2).strip()
        if key == "images":
            out["images"] = value
            count = COUNT_RE.match(value)
            if count:
                out["images_seen"] = int(count.group(1))
            elif value.lower() in NONE_WORDS:
                out["images_seen"] = 0
            continue
        if key == "whole":
            inner = WHOLE_RE.match(value)
            value = inner.group(1) if inner else value
            for item in value.split(","):
                parts = item.split()
                if not parts or item.strip().lower() in NONE_WORDS \
                        or item.strip() in ELLIPSIS:
                    continue
                mark = parts[-1].strip("()[]:;") if len(parts) > 1 else None
                name = " ".join(parts[:-1]) if mark is not None else parts[0]
                out["entries"].append((name, "whole", mark or None))
            continue
        if value.lower() in NONE_WORDS:
            continue
        for name in (n.strip() for n in value.split(",")):
            if name and name not in ELLIPSIS:
                out["entries"].append((name, key, None))
    return out


def compare(receipt_text, root):
    """Check a receipt against the capsule it is about."""
    root = os.path.normpath(root)
    if not os.path.isdir(root):
        raise PackError("%s is not a folder" % root)
    texts, images = inventory(root)
    if not texts:
        raise PackError("%s has no text files" % os.path.basename(root))
    marks = {}
    for rel in texts:
        with open(os.path.join(root, *rel.split("/")), "rb") as handle:
            marks[rel] = mark_of(handle.read())
    got = parse_receipt(receipt_text)
    version = declared_version(root)
    result = {"capsule": os.path.basename(root), "named": got["capsule"],
              "version": version, "named_version": got["version"],
              "confirmed": [], "no_mark": [], "wrong_mark": [], "unknown": [],
              "two_states": [], "declared_cut": [], "declared_not_read": [],
              "left_out": [], "images": got["images"], "images_seen": got["images_seen"],
              "image_count": len(images)}
    said = {}
    for name, state, mark in got["entries"]:
        said.setdefault(name, []).append((state, mark))
    for name, claims in said.items():
        if name not in marks:
            result["unknown"].append(name)
            continue
        states = set(state for state, _ in claims)
        if len(states) > 1:
            result["two_states"].append(name)
            continue
        state = states.pop()
        if state == "cut":
            result["declared_cut"].append(name)
        elif state == "not read":
            result["declared_not_read"].append(name)
        else:
            given = [mark.lower() for _, mark in claims if mark]
            if not given:
                result["no_mark"].append(name)
            elif all(mark == marks[name] for mark in given):
                result["confirmed"].append(name)
            else:
                result["wrong_mark"].append(name)
    for key in ("confirmed", "no_mark", "wrong_mark", "two_states",
                "declared_cut", "declared_not_read"):
        result[key].sort(key=texts.index)
    result["left_out"] = [n for n in texts if n not in said]
    return result


def false_claims(result):
    """What the receipt says that can be shown false, one line each."""
    out = []
    if result["named"] is not None and result["named"] != result["capsule"]:
        out.append("names another capsule: %s" % result["named"])
    if result["named_version"] is not None and \
            not same_version(result["named_version"], result["version"]):
        out.append("names another version: %s (the capsule declares %s)"
                   % (result["named_version"], result["version"]))
    if result["wrong_mark"]:
        out.append("wrong mark: %s" % ", ".join(result["wrong_mark"]))
    if result["unknown"]:
        out.append("not in the capsule: %s" % ", ".join(result["unknown"]))
    if result["two_states"]:
        out.append("one file, two states: %s" % ", ".join(result["two_states"]))
    if result["images_seen"] is not None and result["images_seen"] > result["image_count"]:
        out.append("images: %d seen, the capsule has %d"
                   % (result["images_seen"], result["image_count"]))
    return out


def compare_status(result):
    """0 all confirmed, 1 honest but incomplete, 3 something false."""
    if false_claims(result):
        return EXIT_FALSE
    images_short = result["image_count"] and (
        result["images_seen"] is None or result["images_seen"] < result["image_count"])
    if result["no_mark"] or result["declared_cut"] or result["declared_not_read"] \
            or result["left_out"] or result["named"] is None or images_short:
        return EXIT_INCOMPLETE
    return EXIT_CONFIRMED


def format_compare(result):
    def names(key):
        return ", ".join(result[key]) or "none"
    total = len(result["left_out"]) + sum(
        len(result[key]) for key in ("confirmed", "no_mark", "wrong_mark", "two_states",
                                     "declared_cut", "declared_not_read"))
    lines = ["receipt check: %s, %s%s" % (
        result["capsule"], result["version"],
        "" if result["named"] == result["capsule"] and result["named_version"] is not None
        and same_version(result["named_version"], result["version"])
        else " (receipt names %s, %s)" % (result["named"] or "no capsule",
                                          result["named_version"] or "no version"))]
    lines.append("confirmed whole: %d of %d" % (len(result["confirmed"]), total))
    lines.append("whole without mark: %s" % names("no_mark"))
    false = false_claims(result)
    lines.append("false: %s" % ("; ".join(false) if false else "none"))
    lines.append("declared cut: %s" % names("declared_cut"))
    lines.append("declared not read: %s" % names("declared_not_read"))
    lines.append("left out of the receipt: %s" % names("left_out"))
    lines.append("images: receipt says %s; the capsule has %d"
                 % (result["images"] or "nothing", result["image_count"]))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Pack a Simulation Capsule for reading, read a pack's receipt, "
                    "or check a receipt against the capsule.",
        epilog="exit: 0 confirmed or whole, 1 incomplete, 2 error, 3 false (--compare)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pack", metavar="CAPSULE_DIR")
    mode.add_argument("--receipt", metavar="PACK")
    mode.add_argument("--compare", nargs=2, metavar=("RECEIPT", "CAPSULE_DIR"))
    parser.add_argument("-o", "--out", metavar="FILE",
                        help="where the pack goes (default: next to the capsule folder)")
    parser.add_argument("--verify", action="store_true",
                        help="with --receipt, also recompute each mark")
    args = parser.parse_args(argv)  # bad usage exits 2, as any other error
    try:
        if args.pack:
            target, data = write_pack(args.pack, args.out)
            print("%s  %s  %d bytes" % (hashlib.sha256(data).hexdigest(), target, len(data)))
            return EXIT_CONFIRMED
        if args.compare:
            with open(args.compare[0], encoding="utf-8") as handle:
                result = compare(handle.read(), args.compare[1])
            print(format_compare(result))
            return compare_status(result)
        with open(args.receipt, encoding="utf-8", newline="") as handle:
            result = receipt(handle.read(), verify=args.verify)
    except (PackError, OSError, UnicodeDecodeError) as exc:
        print("capsule_pack: %s" % exc, file=sys.stderr)
        return EXIT_ERROR
    print(format_receipt(result))
    return EXIT_CONFIRMED if complete(result) else EXIT_INCOMPLETE


if __name__ == "__main__":
    sys.exit(main())
