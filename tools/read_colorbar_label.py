#!/usr/bin/env python3
"""Read the label drawn beside each colorbar of a capsule and compare it with
the `field` that manifest.json declares for it (SPEC 3.3).

    python read_colorbar_label.py <capsule_dir> [--keep DIR]

SPEC 3.3 asks that a colorbar be labelled with the key of its field. The
validator checks the key that manifest.json declares (`colorbar_field`); it
cannot read text in an image without dependencies, so the label that was
drawn is read here, by whoever exports the capsule, before it leaves.

For every image with a colorbar and a `field` in manifest.json the tool finds
the bar in the pixels, cuts the band around it, and reads the band with
Tesseract. One line per image:

    match    the field key was read
    differs  the readings agree on a word that is not the key
    unread   nothing was read with confidence, or only the key without its
             case or its underscores, or a piece of it, or no bar was found

`unread` is not a finding: it says the tool did not see, not that the label
is wrong. The exit status is 1 when a label differs, 2 when the tool cannot
run (no manifest.json, or no `tesseract` on the path), and 0 otherwise.

Needs the `tesseract` program, version 4 or later, and nothing else beyond
the standard library. `--keep DIR` leaves there the band given to Tesseract
for each image, as a PGM file, to see what it was asked to read.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_capsule  # noqa: E402

THICKNESS_MIN = 6      # rows of the same colors that make a strip a bar
STEPS_MIN = 12         # colors a bar shows along its length
STEP_SHARE = 16        # no step of a bar is longer than 1/16 of the image
LENGTH_SHARE = 10      # a bar is at least 1/10 of the image long
CONFIDENCE = 60        # below it Tesseract's word is not taken as read
SCALES = (2, 3)        # the band is read enlarged, at each of these
MODES = ("6", "11")    # and as a block of text and as scattered words


def depth_below(rows):
    """For every pixel, how many rows down hold the same color, itself
    counted: a colorbar is the same colors along its whole thickness."""
    depth = [[1] * len(rows[0]) for _ in rows]
    for y in range(len(rows) - 2, -1, -1):
        here, below, line, under = rows[y], rows[y + 1], depth[y], depth[y + 1]
        for x in range(len(here)):
            if here[x] == below[x]:
                line[x] = under[x] + 1
    return depth


def bar_in_row(row, line, width):
    """The longest stretch of the row that reads as a colorbar: at least
    STEPS_MIN short steps of color, each the same THICKNESS_MIN rows down."""
    cap = max(6, width // STEP_SHARE)
    best = None
    steps = []           # (start, end, color) of each short step of the group

    def close():
        nonlocal best
        # A bar goes through its colors once, but for a few it rounds alike; a
        # row of a field drawn cell by cell comes back to the ones it had.
        if len(steps) >= STEPS_MIN \
                and 20 * len({step[2] for step in steps}) >= 19 * len(steps):
            start, end = steps[0][0], steps[-1][1]
            if end - start >= width // LENGTH_SHARE and (
                    best is None or end - start > best[1] - best[0]):
                best = (start, end)
        del steps[:]

    x = 0
    while x < width:
        if line[x] < THICKNESS_MIN:
            close()
            x += 1
            continue
        end = x + 1
        while end < width and row[end] == row[x] \
                and line[end] >= THICKNESS_MIN:
            end += 1
        if end - x > cap:
            close()
        else:
            steps.append((x, end, row[x]))
        x = end
    close()
    return best


def find_bar(rows):
    """(x0, y0, x1, y1), ends excluded, of the widest horizontal colorbar,
    or None."""
    width = len(rows[0])
    depth = depth_below(rows)
    best = None
    for y, row in enumerate(rows):
        if y and best and y < best[3]:
            continue
        found = bar_in_row(row, depth[y], width)
        if found is None:
            continue
        x0, x1 = found
        thick = min(depth[y][x0:x1])
        if best is None or x1 - x0 > best[2] - best[0]:
            best = (x0, y, x1, y + thick)
    return best


def locate(rows):
    """The colorbar of an image and how it lies: ("horizontal", box) or
    ("vertical", box), the box in image coordinates; (None, None) when no
    strip of the image reads as a bar."""
    flat = find_bar(rows)
    turned = [list(column) for column in zip(*rows)]
    upright = find_bar(turned)
    if upright is not None:
        y0, x0, y1, x1 = upright
        upright = (x0, y0, x1, y1)
    if flat is None and upright is None:
        return None, None
    if upright is None or (flat is not None and
                           flat[2] - flat[0] >= upright[3] - upright[1]):
        return "horizontal", flat
    return "vertical", upright


def band(rows, lie, box):
    """The pixels around the bar where its label and its ticks are drawn,
    as rows of gray values. The bar itself is painted over with the gray
    most common around it, so that its colors are not read as lettering."""
    height, width = len(rows), len(rows[0])
    x0, y0, x1, y1 = box
    if lie == "horizontal":
        margin = max(3 * (y1 - y0), 48)
        left, right = max(0, x0 - 24), min(width, x1 + 24)
        top, bottom = max(0, y0 - margin), min(height, y1 + margin)
    else:
        margin = max(4 * (x1 - x0), 64)
        left, right = max(0, x0 - margin), min(width, x1 + margin)
        top, bottom = max(0, y0 - 48), min(height, y1 + 24)
    gray = []
    for y in range(top, bottom):
        row = rows[y]
        line = []
        for x in range(left, right):
            if x0 <= x < x1 and y0 <= y < y1:
                line.append(None)
            else:
                r, g, b = row[x][:3]
                line.append((299 * r + 587 * g + 114 * b) // 1000)
        gray.append(line)
    around = sorted(v for line in gray for v in line if v is not None)
    fill = around[len(around) // 2] if around else 255
    return [[fill if v is None else v for v in line] for line in gray]


def write_pgm(path, gray, scale):
    """A binary PGM, each pixel enlarged scale times: Tesseract reads small
    lettering better when it is larger."""
    width, height = len(gray[0]) * scale, len(gray) * scale
    with open(path, "wb") as handle:
        handle.write(b"P5\n%d %d\n255\n" % (width, height))
        for line in gray:
            wide = bytes(v for v in line for _ in range(scale))
            for _ in range(scale):
                handle.write(wide)


def read_words(path, mode):
    """The words Tesseract reads in the image, each with its confidence."""
    out = subprocess.run(
        ["tesseract", path, "stdout", "--psm", mode, "tsv"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    words = []
    for line in out.stdout.decode("utf-8", "replace").splitlines()[1:]:
        cells = line.split("\t")
        if len(cells) < 12 or not cells[11].strip():
            continue
        try:
            confidence = float(cells[10])
        except ValueError:
            continue
        words.append((cells[11].strip(), confidence))
    return words


def bare(text):
    """A word without its case and without what is not a letter or a digit:
    what is left when Tesseract loses an underscore or a capital."""
    return "".join(c for c in text.lower() if c.isalnum())


def judge(field, readings):
    """(verdict, what was read), from several readings of the same band.

    A tick is a number and names nothing, so only words that hold letters
    are weighed. The key read once with confidence is a match. A label
    differs only when half the readings agree on a word that is not the key
    and not a piece of it: Tesseract breaks a long key at its underscores,
    and a piece of the key is no evidence of another label."""
    letters = min(2, sum(ch.isalpha() for ch in field)) or 1
    votes, near = {}, ""
    for words in readings:
        sure = [w.strip(".,;:") for w, c in words if c >= CONFIDENCE
                and sum(ch.isalpha() for ch in w) >= letters]
        if field in sure or (" " in field and field in " ".join(sure)):
            return "match", field
        for word in set(sure):
            if not bare(word) or bare(word) in bare(field):
                near = near or word
            else:
                votes[word] = votes.get(word, 0) + 1
    agreed = sorted(w for w, n in votes.items() if 2 * n >= len(readings))
    if agreed:
        return "differs", " ".join(agreed)
    return "unread", near


def declared(manifest):
    """(file, field) for every image of the manifest that records a colorbar
    and whose entries name one field, in the order it is found. An image
    with no field, or with two, is the validator's to report."""
    pairs = []
    for image, records in check_capsule.colorbar_images(manifest):
        fields = {h["field"] for _, h in records
                  if isinstance(h.get("field"), str) and h["field"]}
        if len(fields) == 1 and image.lower().endswith(".png"):
            pairs.append((image, fields.pop()))
    return pairs


def read_capsule(root, keep=None):
    """One (verdict, file, field, read) for each image declared."""
    with open(os.path.join(root, "manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    results = []
    work = tempfile.mkdtemp(prefix="colorbar_label_")
    try:
        for name, field in declared(manifest):
            try:
                _, _, rows = check_capsule.decode_png_rows(
                    os.path.join(root, name))
            except (ValueError, OSError) as exc:
                results.append(("unread", name, field,
                                "cannot decode: %s" % exc))
                continue
            lie, box = locate(rows)
            if lie is None:
                results.append(("unread", name, field, "no colorbar found"))
                continue
            stem = name.replace("/", "_").rsplit(".", 1)[0]
            gray = band(rows, lie, box)
            readings = []
            for scale in SCALES:
                path = os.path.join(keep or work,
                                    "%s_x%d.pgm" % (stem, scale))
                write_pgm(path, gray, scale)
                readings.extend(read_words(path, mode) for mode in MODES)
            verdict, read = judge(field, readings)
            results.append((verdict, name, field, read))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read the label of each colorbar and compare it with "
                    "the field manifest.json declares (SPEC 3.3).")
    parser.add_argument("capsule", help="capsule directory")
    parser.add_argument("--keep", metavar="DIR",
                        help="leave the band read for each image in DIR")
    args = parser.parse_args(argv)
    if not os.path.isfile(os.path.join(args.capsule, "manifest.json")):
        print("no manifest.json in %s: nothing declares a field"
              % args.capsule)
        return 2
    if shutil.which("tesseract") is None:
        print("tesseract is not on the path: no label can be read")
        return 2
    if args.keep:
        os.makedirs(args.keep, exist_ok=True)
    results = read_capsule(args.capsule, args.keep)
    if not results:
        print("no image declares a colorbar and a field")
        return 0
    for verdict, name, field, read in results:
        tail = ""
        if verdict == "differs":
            tail = ", the label reads %r" % read
        elif read:
            tail = " (%s)" % read
        print("%-8s %s: field %r%s" % (verdict, name, field, tail))
    differs = sum(1 for r in results if r[0] == "differs")
    unread = sum(1 for r in results if r[0] == "unread")
    print("%d image(s): %d match, %d differ, %d unread"
          % (len(results), len(results) - differs - unread, differs, unread))
    return 1 if differs else 0


if __name__ == "__main__":
    sys.exit(main())
