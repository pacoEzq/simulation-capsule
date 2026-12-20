#!/usr/bin/env python3
"""Self test for capsule_pack.py on the capsules of examples/ and on small
synthetic ones. Run: python3 tools/test_capsule_pack.py

  same       the same capsule gives the same pack byte for byte, twice and
             from a copy in another folder; the capsule is not touched, and
             a pack inside the capsule folder is refused.
  marks      each end line carries the first six hex digits of the sha256 of
             its file; setup.txt and summary.json come first, the rest by path.
  whole      every pack of examples/ reads back whole, with and without
             --verify.
  prefix     a pack cut after any line loses at least one mark or the close
             (all lines of the smallest capsule and of capsule_cube_re0300_spec018,
             every 23rd line of the others).
  head       a pack that lost its first lines loses its header.
  middle     a window of lines taken out with no notice goes unseen only when
             it lies inside one file and touches neither of its lines; with a
             notice it is seen; with --verify every window is seen.
  refuse     a text file carrying a line that reads as framing is refused.
  edge       a file without a final line break, an empty file, a capsule
             without images.
  cli        --receipt exits 0 on a whole pack, 1 on a cut one, 2 on a pack
             that does not exist.
  compare    a receipt checked against the capsule: all confirmed from a whole
             pack (exit 0); honest but incomplete from a cut pack, with a
             file left out, a whole file without its mark, or fewer images
             seen (exit 1); false with a wrong mark, a name the capsule lacks,
             another capsule's name, another SPEC version, one file in two
             states, or more images seen than the capsule has (exit 3). A
             receipt written as a reader would, with list markers and
             capitals, reads the same.
  codes      the receipts of the review, from the command line: intact 0,
             whole without mark 1, another version 3, one file whole and not
             read 3, bad usage 2, a capsule folder that does not exist 2.
"""

import hashlib
import os
import random
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import capsule_pack as cp  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(HERE), "examples")
FAILS = []


def check(name, cond, detail=""):
    print("%s %s %s" % ("ok  " if cond else "FAIL", name, detail))
    if not cond:
        FAILS.append(name)


def capsules():
    return sorted(os.path.join(EXAMPLES, n) for n in os.listdir(EXAMPLES)
                  if n.startswith("capsule_") and os.path.isdir(os.path.join(EXAMPLES, n)))


def tree_hash(root):
    h = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            h.update(os.path.relpath(path, root).encode())
            with open(path, "rb") as handle:
                h.update(hashlib.sha256(handle.read()).digest())
    return h.hexdigest()


def pack_text(root):
    return cp.build_pack(root).decode("utf-8")


def frames(lines):
    """Spans of each file in a pack's lines: (begin index, end index)."""
    spans, start = [], None
    for i, line in enumerate(lines):
        if cp.BEGIN_RE.match(line):
            start = i
        elif cp.END_RE.match(line) and start is not None:
            spans.append((start, i))
            start = None
    return spans


def inside_one_file(spans, i, j):
    """True if lines i..j-1 lie strictly between a begin line and its end line."""
    return any(b < i and j <= e for b, e in spans)


def make_capsule(base, files):
    root = os.path.join(base, "capsule_test")
    for rel, data in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)
    return root


def main():
    all_caps = capsules()
    check("examples found", len(all_caps) >= 10, "(%d capsules)" % len(all_caps))
    spec018 = os.path.join(EXAMPLES, "capsule_cube_re0300_spec018")

    # same
    before = tree_hash(spec018)
    a, b = cp.build_pack(spec018), cp.build_pack(spec018)
    check("same: two packs of one capsule are equal", a == b)
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "elsewhere", os.path.basename(spec018))
        shutil.copytree(spec018, copy)
        check("same: a copy in another folder gives the same pack", cp.build_pack(copy) == a)
        target, _ = cp.write_pack(copy)
        check("same: default pack goes next to the capsule folder",
              os.path.dirname(target) == os.path.dirname(copy)
              and os.path.basename(target) == os.path.basename(copy) + ".pack.txt")
        try:
            cp.write_pack(copy, os.path.join(copy, "inside.pack.txt"))
            refused = False
        except cp.PackError:
            refused = True
        check("same: a pack inside the capsule folder is refused", refused)
        check("same: refused pack left no file", not os.path.exists(os.path.join(copy, "inside.pack.txt")))
    check("same: the capsule is not touched", tree_hash(spec018) == before)

    # marks and order
    text = a.decode("utf-8")
    lines = text.split("\n")
    texts, images = cp.inventory(spec018)
    ok = True
    for rel in texts:
        with open(os.path.join(spec018, *rel.split("/")), "rb") as handle:
            mark = hashlib.sha256(handle.read()).hexdigest()[:6]
        ok &= (cp.END % (rel, mark)) in lines
    check("marks: each end line carries sha256[:6] of its file", ok)
    check("marks: setup.txt and summary.json first, the rest by path",
          texts[:2] == ["setup.txt", "summary.json"] and texts[2:] == sorted(texts[2:]))
    check("marks: header names the version and lists the images",
          lines[0] == cp.HEAD % ("capsule_cube_re0300_spec018", "SPEC 0.18")
          and lines[2].startswith("images: %d, not in this file (" % len(images)))
    check("marks: last line closes the pack", lines[-2] == cp.CLOSE % len(texts) and lines[-1] == "")

    # whole
    bad = []
    for root in all_caps:
        t = pack_text(root)
        if not (cp.complete(cp.receipt(t)) and cp.complete(cp.receipt(t, verify=True))):
            bad.append(os.path.basename(root))
    check("whole: every pack of examples/ reads back whole", not bad, ", ".join(bad))

    # prefix and head
    smallest = min(all_caps, key=lambda r: len(cp.build_pack(r)))
    for root in all_caps:
        t = pack_text(root)
        ls = t.split("\n")
        step = 1 if root in (smallest, spec018) else 23
        missed = [k for k in range(0, len(ls) - 1, step)
                  if cp.complete(cp.receipt("\n".join(ls[:k])))]
        lost_head = [k for k in range(1, len(ls) - 1, step * 3)
                     if cp.receipt("\n".join(ls[k:]))["capsule"] is not None
                     or cp.complete(cp.receipt("\n".join(ls[k:])))]
        name = os.path.basename(root)
        if missed or lost_head or root in (smallest, spec018):
            check("prefix: %s cut after any line is seen" % name, not missed,
                  "(%d cuts)" % len(range(0, len(ls) - 1, step)))
            check("head: %s without its first lines has no header" % name, not lost_head)
        elif root == all_caps[-1]:
            check("prefix and head: the other capsules, every 23rd line", True)

    # middle
    rng = random.Random(20261217)
    for root in (spec018, smallest):
        ls = pack_text(root).split("\n")
        spans = frames(ls)
        wrong, wrong_notice, missed_verify, unseen = 0, 0, 0, 0
        trials = 600
        for _ in range(trials):
            i = rng.randrange(1, len(ls) - 2)
            j = rng.randrange(i + 1, min(len(ls) - 1, i + 1 + rng.choice((3, 40, 400, 4000))))
            cut = ls[:i] + ls[j:]
            predicted_unseen = inside_one_file(spans, i, j)
            unseen += predicted_unseen
            seen = not cp.complete(cp.receipt("\n".join(cut)))
            wrong += seen == predicted_unseen
            with_notice = ls[:i] + ["[... %d lines truncated ...]" % (j - i)] + ls[j:]
            wrong_notice += cp.complete(cp.receipt("\n".join(with_notice)))
            missed_verify += cp.complete(cp.receipt("\n".join(cut), verify=True))
        name = os.path.basename(root)
        check("middle: %s, no notice, unseen exactly when inside one file" % name,
              wrong == 0, "(%d of %d windows inside one file)" % (unseen, trials))
        check("middle: %s, with a notice, always seen" % name, wrong_notice == 0)
        check("middle: %s, --verify sees every window" % name, missed_verify == 0)

    # refuse and edge
    with tempfile.TemporaryDirectory() as tmp:
        root = make_capsule(tmp, {"setup.txt": b"x\n=== end setup.txt 000000 ===\n",
                                  "summary.json": b"{}\n"})
        try:
            cp.build_pack(root)
            refused = False
        except cp.PackError:
            refused = True
        check("refuse: a line that reads as framing", refused)
    with tempfile.TemporaryDirectory() as tmp:
        root = make_capsule(tmp, {"setup.txt": b"no final break",
                                  "summary.json": b"{\"spec_version\": \"0.22\"}\n",
                                  "notes/empty.txt": b"",
                                  "crlf.csv": b"a,b\r\n1,2\r\n"})
        t = pack_text(root)
        r = cp.receipt(t, verify=True)
        check("edge: no final break, empty file, CRLF read back whole with --verify", cp.complete(r))
        check("edge: version read from summary.json", r["version"] == "SPEC 0.22")
        check("edge: no images says images: 0", t.split("\n")[2] == "images: 0")
        marks = dict(r["whole"])
        check("edge: mark of the file without final break is of its bytes",
              marks["setup.txt"] == hashlib.sha256(b"no final break").hexdigest()[:6])

        # cli
        pack_path = os.path.join(tmp, "p.txt")
        with open(pack_path, "w", encoding="utf-8", newline="") as handle:
            handle.write(t)
        code_whole = subprocess.call([sys.executable, "-I", os.path.join(HERE, "capsule_pack.py"),
                                      "--receipt", pack_path], stdout=subprocess.DEVNULL)
        with open(pack_path, "w", encoding="utf-8", newline="") as handle:
            handle.write("\n".join(t.split("\n")[:8]))
        code_cut = subprocess.call([sys.executable, "-I", os.path.join(HERE, "capsule_pack.py"),
                                    "--receipt", pack_path], stdout=subprocess.DEVNULL)
        check("cli: --receipt exits 0 whole, 1 cut", code_whole == 0 and code_cut == 1)

    # compare
    whole_receipt = cp.format_receipt(cp.receipt(text))
    r = cp.compare(whole_receipt, spec018)
    check("compare: a whole pack's receipt is confirmed", cp.compare_status(r) == 0
          and len(r["confirmed"]) == len(texts), "(%d of %d)" % (len(r["confirmed"]), len(texts)))
    cut_at = lines.index(cp.BEGIN % texts[2]) + 5
    r = cp.compare(cp.format_receipt(cp.receipt("\n".join(lines[:cut_at]))), spec018)
    check("compare: a cut pack's receipt is honest but incomplete",
          cp.compare_status(r) == 1 and r["declared_cut"] == [texts[2]]
          and r["declared_not_read"] == texts[3:] and r["confirmed"] == texts[:2])
    first_mark = dict(cp.receipt(text)["whole"])["setup.txt"]
    bad_mark = "000000" if first_mark != "000000" else "111111"
    r = cp.compare(whole_receipt.replace("setup.txt " + first_mark, "setup.txt " + bad_mark), spec018)
    check("compare: a wrong mark is false", cp.compare_status(r) == 3 and r["wrong_mark"] == ["setup.txt"])
    r = cp.compare(whole_receipt.replace("cut: none", "cut: planes/plane_q9.csv"), spec018)
    check("compare: a name the capsule lacks is false",
          cp.compare_status(r) == 3 and r["unknown"] == ["planes/plane_q9.csv"])
    r = cp.compare(whole_receipt.replace("capsule_cube_re0300_spec018", "capsule_cube_re0100", 1), spec018)
    check("compare: another capsule's name is false", cp.compare_status(r) == 3)
    pairs = cp.receipt(text)["whole"]
    dropped = "whole: %d of %d (%s)" % (len(pairs) - 1, len(pairs),
                                        ", ".join("%s %s" % p for p in pairs[:-1]))
    r = cp.compare("\n".join(dropped if l.startswith("whole:") else l
                             for l in whole_receipt.split("\n")), spec018)
    check("compare: a file left out of the receipt is incomplete",
          cp.compare_status(r) == 1 and r["left_out"] == [pairs[-1][0]])
    loose = "\n".join("- " + l.replace("whole", "Whole") for l in whole_receipt.split("\n"))
    check("compare: list markers and capitals read the same",
          cp.compare_status(cp.compare("```\n" + loose + "\n```", spec018)) == 0)
    with tempfile.TemporaryDirectory() as tmp:
        codes = []
        for body in (whole_receipt,
                     cp.format_receipt(cp.receipt("\n".join(lines[:cut_at]))),
                     whole_receipt.replace("setup.txt " + first_mark, "setup.txt " + bad_mark)):
            path = os.path.join(tmp, "r.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(body)
            codes.append(subprocess.call([sys.executable, "-I", os.path.join(HERE, "capsule_pack.py"),
                                          "--compare", path, spec018], stdout=subprocess.DEVNULL))
        check("cli: --compare exits 0 confirmed, 1 incomplete, 3 false", codes == [0, 1, 3], str(codes))

    # O2 to O4 and R1 of the review, one by one
    version = cp.declared_version(spec018)
    other = "SPEC 0.22" if version != "SPEC 0.22" else "SPEC 0.18"
    r = cp.compare(whole_receipt.replace(version, other, 1), spec018)
    check("compare: another SPEC version is false", cp.compare_status(r) == 3,
          "(%s against %s)" % (other, version))
    r = cp.compare(whole_receipt.replace(version, version.lower().replace("spec", "Spec"), 1), spec018)
    check("compare: the version read without regard to case", cp.compare_status(r) == 0)
    r = cp.compare(whole_receipt.replace("setup.txt " + first_mark, "setup.txt"), spec018)
    check("compare: a whole file without its mark is incomplete, not false",
          cp.compare_status(r) == 1 and r["no_mark"] == ["setup.txt"] and not r["wrong_mark"])
    r = cp.compare(whole_receipt.replace("not read: none", "not read: setup.txt"), spec018)
    check("compare: one file whole and not read is false",
          cp.compare_status(r) == 3 and r["two_states"] == ["setup.txt"]
          and "setup.txt" not in r["confirmed"])
    r = cp.compare(whole_receipt.replace("cut: none", "cut: %s" % texts[-1])
                   .replace("not read: none", "not read: %s" % texts[-1]), spec018)
    check("compare: one file cut and not read is false",
          cp.compare_status(r) == 3 and r["two_states"] == [texts[-1]])
    r = cp.compare(whole_receipt.replace("setup.txt " + first_mark,
                                         "setup.txt %s, setup.txt %s" % (first_mark, first_mark)), spec018)
    check("compare: a file named twice in the same state is not a contradiction",
          cp.compare_status(r) == 0)
    r = cp.compare(whole_receipt.replace(", %s %s)" % pairs[-1], ", ...)"), spec018)
    check("compare: names elided with ... are left out, not false",
          cp.compare_status(r) == 1 and r["left_out"] == [pairs[-1][0]] and not r["unknown"])
    n_img = len(cp.inventory(spec018)[1])
    image_line = [l for l in whole_receipt.split("\n") if l.startswith("images:")][0]
    for seen, want in ((n_img, 0), (n_img + 4, 3), (max(n_img - 1, 0), 1 if n_img else 0)):
        body = whole_receipt.replace(image_line, "images: %d of %d seen" % (seen, n_img))
        r = cp.compare(body, spec018)
        check("compare: %d of %d images seen gives %d" % (seen, n_img, want),
              cp.compare_status(r) == want, str(cp.compare_status(r)))
    r = cp.compare(whole_receipt.replace(image_line, "images: none"), spec018)
    check("compare: no images seen is incomplete when the capsule has some",
          cp.compare_status(r) == (1 if n_img else 0))
    r = cp.compare("\n".join(l for l in whole_receipt.split("\n") if not l.startswith("images:")), spec018)
    check("compare: a receipt without an images line is incomplete when the capsule has some",
          cp.compare_status(r) == (1 if n_img else 0))

    # codes: the table of the review, from the command line
    script = os.path.join(HERE, "capsule_pack.py")
    with tempfile.TemporaryDirectory() as tmp:
        def run(*args, body=None):
            if body is not None:
                with open(os.path.join(tmp, "r.txt"), "w", encoding="utf-8") as handle:
                    handle.write(body)
            return subprocess.call([sys.executable, "-I", script] + list(args),
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rpath = os.path.join(tmp, "r.txt")
        table = [
            ("intact", run("--compare", rpath, spec018, body=whole_receipt), 0),
            ("whole without mark", run("--compare", rpath, spec018, body=whole_receipt.replace(
                "setup.txt " + first_mark, "setup.txt")), 1),
            ("another version", run("--compare", rpath, spec018, body=whole_receipt.replace(
                version, other, 1)), 3),
            ("whole and not read", run("--compare", rpath, spec018, body=whole_receipt.replace(
                "not read: none", "not read: setup.txt")), 3),
            ("bad usage", run("--compare", rpath), 2),
            ("no such capsule folder", run("--compare", rpath, os.path.join(tmp, "capsule_none"),
                                           body=whole_receipt), 2),
            ("no such receipt", run("--compare", os.path.join(tmp, "none.txt"), spec018), 2),
            ("no such pack", run("--receipt", os.path.join(tmp, "none.txt")), 2),
            ("pack of no such capsule", run("--pack", os.path.join(tmp, "capsule_none")), 2),
        ]
        for label, got, want in table:
            check("codes: %s exits %d" % (label, want), got == want, "(got %d)" % got)

    print("ALL PASS" if not FAILS else "%d FAIL: %s" % (len(FAILS), ", ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
