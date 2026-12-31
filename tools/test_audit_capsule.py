#!/usr/bin/env python3
"""Self test for audit_capsule.py, with the Ahmed body capsule as fixture.

Four things are proved here.

1. The audit regression. The published Ahmed capsule (the audited one
   without its disclosure.json), audited with the four STAR-CCM+ session
   keys, gives back the disclosure.json of the audited capsule byte for
   byte: 12 findings, all open.

2. The chain of Part 10b. sanitize, the sentence rewritten by hand,
   audit --previous, five resolve, clear and check give back the cleared
   capsule byte for byte, disclosure.json included, and check passes with
   12 findings and none open. Sanitizing never edits its source.

3. The order matters. With the hand edit after the second audit, six
   findings stay open instead of five, clear refuses and check fails on
   the sha256 of summary.json.

4. Coverage. Every failure that check can report fires on at least one
   mutated copy of the cleared capsule, and every refusal of resolve,
   clear and sanitize fires once. A check that never fires has not been
   verified, it has only been quiet.

Fixtures: capsule_ahmed25_re1e6_audited and capsule_ahmed25_re1e6_cleared,
each as a directory or as a zip that unpacks into that directory (a
suffix such as _v2 before .zip is accepted). They are looked for in
--fixtures DIR, then in fixtures/ beside this file, then beside this file.

Run: python test_audit_capsule.py [--fixtures DIR] [--tool audit_capsule.py]
Exit 0 when all four hold, 1 when one fails, 2 when a fixture is missing.
Standard library only, temporary files, nothing written outside the system
temp directory. The fixtures are only read.
"""

import argparse
import filecmp
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
AUDITED = "capsule_ahmed25_re1e6_audited"
CLEARED = "capsule_ahmed25_re1e6_cleared"

# The STAR-CCM+ recipe of --redact-key, as in Part 10b.
KEYS = ("File size", "Number of Partitions",
        "Number of Restored Partitions", "MPI Version")

# The five essential findings and the text that selects each one.
MATCHES = ("geometry block", "46 values with units", "28 object names",
           "reference block", "images show the body")

BY, ON = "pacoEzq", "2026-12-27"

# Every failure line that check can print, by its opening words.
CHECK_FAILURES = (
    "cleared_for is not one of",
    "file not listed:",
    "manifest.json is listed without a sha256",
    "sha256 does not match:",
    "listed file is not in the capsule:",
    "is outside the vocabulary",
    "finding outside the vocabulary:",
    "accepted without a reason:",
    "cleared is true with",
    "cleared is true without",
)


class Tool:
    def __init__(self, path):
        self.path = path

    def run(self, *args, cwd=None):
        proc = subprocess.run([sys.executable, "-I", self.path] + list(args),
                              cwd=cwd, capture_output=True, text=True)
        return proc.returncode, proc.stdout + proc.stderr


def find_fixture(name, places):
    for place in places:
        if not place:
            continue
        folder = os.path.join(place, name)
        if os.path.isdir(folder):
            return folder
        hits = sorted(glob.glob(os.path.join(place, name + ".zip"))
                      + glob.glob(os.path.join(place, name + "_v*.zip")))
        if hits:
            return hits[-1]
    return None


def unpack(source, name, into):
    """Copy a fixture into the workspace as a directory called name."""
    target = os.path.join(into, name)
    if os.path.isdir(source):
        shutil.copytree(source, target)
        return target
    with zipfile.ZipFile(source) as archive:
        for entry in archive.namelist():
            if not entry.startswith(name + "/"):
                raise ValueError("%s holds %s outside %s/"
                                 % (os.path.basename(source), entry, name))
        archive.extractall(into)
    return target


def tree_digest(root):
    out = {}
    for folder, _, names in os.walk(root):
        for item in names:
            path = os.path.join(folder, item)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            with open(path, "rb") as handle:
                out[rel] = hashlib.sha256(handle.read()).hexdigest()
    return out


def same_tree(a, b):
    da, db = tree_digest(a), tree_digest(b)
    return sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))


def load(capsule):
    with open(os.path.join(capsule, "disclosure.json"), encoding="utf-8") as f:
        return json.load(f)


def save(capsule, doc):
    with open(os.path.join(capsule, "disclosure.json"), "w",
              encoding="utf-8", newline="\n") as handle:
        json.dump(doc, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def count_open(capsule):
    return sum(f.get("resolution") == "open" for f in load(capsule)["findings"])


def reasons_of(cleared):
    doc = load(cleared)
    out = {}
    for text in MATCHES:
        hits = [f for f in doc["findings"]
                if text in f["file"] + " " + f["what"]]
        out[text] = hits[0]["reason"]
    return out


def redact_args():
    out = []
    for key in KEYS:
        out += ["--redact-key", key]
    return out


class Report:
    def __init__(self):
        self.failures = []

    def ok(self, cond, label, detail=""):
        if cond:
            print("PASS  " + label)
        else:
            self.failures.append(label + (": " + detail if detail else ""))
            print("FAIL  " + label + (": " + detail if detail else ""))
        return cond


def test_audit_regression(tool, ws, audited, rep):
    published = os.path.join(ws, "t1", AUDITED)
    shutil.copytree(audited, published)
    os.remove(os.path.join(published, "disclosure.json"))
    code, out = tool.run("audit", published, *redact_args(), "--write")
    rep.ok(code == 0, "audit of the published capsule runs", out)
    rep.ok(filecmp.cmp(os.path.join(published, "disclosure.json"),
                       os.path.join(audited, "disclosure.json"), shallow=False),
           "audit gives back the audited disclosure.json byte for byte")
    rep.ok(count_open(published) == 12,
           "the audited capsule has 12 findings open",
           str(count_open(published)))
    code, out = tool.run("check", published)
    rep.ok(code == 0 and "12 open" in out,
           "check passes an uncleared record with every finding open", out)


def chain(tool, ws, tag, audited, cleared, edit_first=True):
    base = os.path.join(ws, tag)
    os.makedirs(base)
    source = os.path.join(base, AUDITED)
    shutil.copytree(audited, source)
    copy = os.path.join(base, CLEARED)
    before = tree_digest(source)
    log = []
    log.append(tool.run("sanitize", source, copy, *redact_args()))
    hand = (os.path.join(cleared, "summary.json"),
            os.path.join(copy, "summary.json"))
    if edit_first:
        shutil.copyfile(*hand)
    log.append(tool.run("audit", copy, "--previous",
                        os.path.join(source, "disclosure.json"), "--write"))
    open_after_audit = count_open(copy)
    if not edit_first:
        shutil.copyfile(*hand)
    for text, reason in reasons_of(cleared).items():
        log.append(tool.run("resolve", copy, "--match", text,
                            "--resolution", "accepted", "--reason", reason))
    log.append(tool.run("clear", copy, "--by", BY, "--on", ON))
    log.append(tool.run("check", copy))
    return source, copy, before, open_after_audit, log


def test_chain(tool, ws, audited, cleared, rep):
    source, copy, before, opened, log = chain(tool, ws, "t2", audited, cleared)
    code, out = log[0]
    rep.ok(code == 0 and ", 6 changes" in out,
           "sanitize makes six changes", out)
    rep.ok(tree_digest(source) == before, "sanitize leaves its source as it was")
    png = "views/view_limit_cycle_diff.png"
    rep.ok(os.path.getsize(os.path.join(source, png)) == 6672
           and os.path.getsize(os.path.join(copy, png)) == 6653
           and "pixel data identical" in out,
           "the tIME chunk goes and the pixels stay (6672 to 6653 bytes)")
    rep.ok(opened == 5, "after the hand edit the second audit leaves 5 open",
           str(opened))
    rep.ok(log[-2][0] == 0, "clear signs with no finding open", log[-2][1])
    code, out = log[-1]
    rep.ok(code == 0 and "8 files, 12 findings, 0 open, cleared True" in out,
           "check passes: 8 files, 12 findings, 0 open", out)
    diff = same_tree(copy, cleared)
    rep.ok(not diff, "the chain gives back the cleared capsule byte for byte",
           ", ".join(diff))
    doc = load(copy)
    kinds = [f["resolution"] for f in doc["findings"]]
    rep.ok(kinds.count("removed") == 7 and kinds.count("accepted") == 5,
           "7 removed and 5 accepted")


def test_order(tool, ws, audited, cleared, rep):
    _, copy, _, opened, log = chain(tool, ws, "t3", audited, cleared,
                                    edit_first=False)
    rep.ok(opened == 6, "with the hand edit after the audit, 6 stay open",
           str(opened))
    code, out = log[-2]
    rep.ok(code != 0 and "refused: 1 findings open" in out,
           "clear refuses the finding that the late edit left open", out)
    code, out = log[-1]
    rep.ok(code != 0 and "sha256 does not match: summary.json" in out,
           "check fails on the sha256 of summary.json", out)


def mutants(cleared, ws):
    """Copies of the cleared capsule, each broken in one place."""
    made = {}

    def fresh(tag):
        path = os.path.join(ws, "t4", tag, CLEARED)
        shutil.copytree(cleared, path)
        return path, load(path)

    path, doc = fresh("audience")
    doc["cleared_for"] = "everyone"
    save(path, doc)
    made["audience"] = path

    path, doc = fresh("unlisted")
    with open(os.path.join(path, "notes.txt"), "w") as handle:
        handle.write("not in the record\n")
    made["unlisted"] = path

    path, doc = fresh("manifest")
    with open(os.path.join(path, "manifest.json"), "w") as handle:
        handle.write("{}\n")
    doc["artifacts"].append({"file": "manifest.json", "sha256": "0" * 64,
                             "exposes": {}})
    save(path, doc)
    made["manifest"] = path

    path, doc = fresh("tampered")
    with open(os.path.join(path, "setup.txt"), "ab") as handle:
        handle.write(b"\n")
    made["tampered"] = path

    path, doc = fresh("missing")
    os.remove(os.path.join(path, "views", "view_floor_footprint.png"))
    made["missing"] = path

    path, doc = fresh("exposes")
    doc["artifacts"][0]["exposes"]["geometry"] = "obvious"
    save(path, doc)
    made["exposes"] = path

    path, doc = fresh("vocabulary")
    doc["findings"][0]["resolution"] = "ignored"
    save(path, doc)
    made["vocabulary"] = path

    path, doc = fresh("reason")
    for f in doc["findings"]:
        if f["resolution"] == "accepted":
            f.pop("reason", None)
            break
    save(path, doc)
    made["reason"] = path

    path, doc = fresh("open")
    doc["findings"][0]["resolution"] = "open"
    doc["findings"][0].pop("reason", None)
    save(path, doc)
    made["open"] = path

    path, doc = fresh("unsigned")
    doc.pop("cleared_by")
    save(path, doc)
    made["unsigned"] = path
    return made


def test_coverage(tool, ws, audited, cleared, rep):
    fired = set()
    for tag, path in sorted(mutants(cleared, ws).items()):
        code, out = tool.run("check", path)
        if code == 0:
            rep.ok(False, "check fails on the mutant " + tag, out)
        for opening in CHECK_FAILURES:
            if opening in out:
                fired.add(opening)
    silent = [x for x in CHECK_FAILURES if x not in fired]
    rep.ok(not silent, "all %d failures of check fire on a mutant"
           % len(CHECK_FAILURES), "; ".join(silent))

    base = os.path.join(ws, "t5")
    os.makedirs(base)
    work = os.path.join(base, AUDITED)
    shutil.copytree(audited, work)
    code, out = tool.run("sanitize", work, work)
    rep.ok(code != 0 and "existing path" in out,
           "sanitize refuses to write into an existing path", out)
    code, out = tool.run("resolve", work, "--match", "geometry block",
                         "--resolution", "accepted")
    rep.ok(code != 0 and "accepted needs --reason" in out,
           "resolve refuses accepted without a reason", out)
    code, out = tool.run("resolve", work, "--match", "no such finding",
                         "--resolution", "removed")
    rep.ok(code != 0 and "no finding matches" in out,
           "resolve refuses a text that matches nothing", out)
    code, out = tool.run("clear", work, "--by", BY, "--on", ON)
    rep.ok(code != 0 and "refused: 12 findings open" in out,
           "clear refuses while findings are open", out)

    signed = os.path.join(base, CLEARED)
    shutil.copytree(cleared, signed)
    code, _ = tool.run("resolve", signed, "--match", "images show the body",
                       "--resolution", "withheld")
    doc = load(signed)
    rep.ok(code == 0 and doc["cleared"] is False
           and "cleared_by" not in doc and "cleared_on" not in doc,
           "a new decision takes the signature off")

    later = os.path.join(base, "later", CLEARED)
    os.makedirs(os.path.dirname(later))
    shutil.copytree(cleared, later)
    os.remove(os.path.join(later, "disclosure.json"))
    shutil.rmtree(os.path.join(later, "views"))
    code, _ = tool.run("audit", later, "--previous",
                       os.path.join(signed, "disclosure.json"), "--write")
    gone = [f for f in load(later)["findings"] if f["file"] == "views/"]
    rep.ok(code == 0 and len(gone) == 1 and gone[0]["resolution"] == "withheld",
           "audit --previous keeps withheld as withheld when the files are gone")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fixtures")
    p.add_argument("--tool", default=os.path.join(HERE, "audit_capsule.py"))
    args = p.parse_args()

    places = (args.fixtures, os.path.join(HERE, "fixtures"), HERE)
    sources = {n: find_fixture(n, places) for n in (AUDITED, CLEARED)}
    missing = [n for n, s in sources.items() if not s]
    if missing or not os.path.isfile(args.tool):
        for n in missing:
            print("MISSING  fixture %s (directory or zip)" % n)
        if not os.path.isfile(args.tool):
            print("MISSING  tool " + args.tool)
        return 2

    tool = Tool(os.path.abspath(args.tool))
    rep = Report()
    workspace = tempfile.mkdtemp(prefix="audit_selftest_")
    try:
        fixtures = os.path.join(workspace, "fixtures")
        os.makedirs(fixtures)
        audited = unpack(sources[AUDITED], AUDITED, fixtures)
        cleared = unpack(sources[CLEARED], CLEARED, fixtures)
        print("# 1. audit regression")
        test_audit_regression(tool, workspace, audited, rep)
        print("# 2. the chain of Part 10b")
        test_chain(tool, workspace, audited, cleared, rep)
        print("# 3. the order of the hand edit")
        test_order(tool, workspace, audited, cleared, rep)
        print("# 4. coverage")
        test_coverage(tool, workspace, audited, cleared, rep)
    finally:
        shutil.rmtree(workspace, ignore_errors=True)

    if rep.failures:
        print("\n%d failed" % len(rep.failures))
        return 1
    print("\nself test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
