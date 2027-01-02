#!/usr/bin/env python3
"""Self test of read_colorbar_label.py.

    python test_read_colorbar_label.py [--no-ocr]

Three parts. The first two need nothing but the standard library: the bar is
found where it is in three images of examples/ drawn by three renderers, and
the verdict is the one stated for readings written by hand. The third reads
the labels of three capsules with Tesseract and is skipped, saying so, where
the program is not installed or with `--no-ocr`: what Tesseract reads can
change with its version, and CI does not depend on it.
"""

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_capsule  # noqa: E402
import read_colorbar_label as reader  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(HERE), "examples")

# image, how its bar lies, and a point that is inside the bar
BARS = [
    ("capsule_cube_re0300_acu/planes/plane_y0.png", "vertical", (911, 260)),
    ("capsule_naca0012_aoa5_xtr/views/view_u_over_u_wake.png",
     "horizontal", (500, 890)),
    ("capsule_cylinder_re0100/planes/plane_z0.png", "horizontal",
     (760, 667)),
]

# field, readings, verdict
VERDICTS = [
    ("u_over_U", [[("u_over_U", 90.0), ("0.5", 95.0)]], "match"),
    ("u_over_U", [[("u/U", 80.0)], [("u/U", 70.0)]], "differs"),
    ("u_over_U", [[("u/U", 80.0)], [], [], []], "unread"),
    ("u_over_U", [[("u/U", 40.0)], [("u/U", 30.0)]], "unread"),
    ("cp", [[("Cp", 85.0)], [("Cp", 81.0)]], "unread"),
    ("cp", [[("Cp", 85.0)], [("cp", 94.0)]], "match"),
    ("u_over_U_mean", [[("u_over_U", 67.0), ("mean", 64.0)]] * 2, "unread"),
    ("u_over_U", [[("-O.5", 70.0), ("1.5", 96.0)]] * 2, "unread"),
    ("Pressure Coefficient",
     [[("Pressure", 92.0), ("Coefficient", 91.0)]], "match"),
    ("cp", [], "unread"),
]

# capsule, verdicts in the order the manifest declares the images
LABELS = [
    ("capsule_cube_re0300_acu", ["differs"] * 4 + ["match"]),
    ("capsule_cube_re0300_spec018", ["match"] * 5),
    ("capsule_naca0012_aoa5_xtr", ["match"] * 2),
]


def main():
    failures = []

    for name, lie, (px, py) in BARS:
        _, _, rows = check_capsule.decode_png_rows(
            os.path.join(EXAMPLES, name))
        found, box = reader.locate(rows)
        inside = box is not None and box[0] <= px < box[2] \
            and box[1] <= py < box[3]
        if found != lie or not inside:
            failures.append("%s: expected a %s bar holding (%d, %d), got "
                            "%s %s" % (name, lie, px, py, found, box))
        else:
            print("PASS  %s: a %s bar at %s" % (name, lie, box))

    wrong = [(field, verdict, reader.judge(field, readings)[0])
             for field, readings, verdict in VERDICTS
             if reader.judge(field, readings)[0] != verdict]
    if wrong:
        failures.append("verdicts (field, expected, got): %s" % wrong)
    else:
        print("PASS  %d readings written by hand get their verdict: the key "
              "is a match, a word agreed on is a difference, and one "
              "reading, a low confidence, a lost capital, a piece of the "
              "key or a tick are not" % len(VERDICTS))

    if "--no-ocr" in sys.argv[1:]:
        print("SKIP  --no-ocr: no label is read")
    elif shutil.which("tesseract") is None:
        print("SKIP  tesseract is not on the path: no label is read")
    else:
        for name, expected in LABELS:
            got = [r[0] for r in
                   reader.read_capsule(os.path.join(EXAMPLES, name))]
            if got != expected:
                failures.append("%s: expected %s, got %s"
                                % (name, expected, got))
            else:
                print("PASS  %s: %d label(s) read, %d differ"
                      % (name, len(got), got.count("differs")))

    if failures:
        for line in failures:
            print("FAIL  %s" % line)
        return 1
    print("\nself test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
