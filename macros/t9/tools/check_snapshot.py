#!/usr/bin/env python3
"""Checks one t9/ExportSnapshots.java snapshot CSV against its nominal node lattice.
Standard library only.

The CSV has three '#' comment lines (t*U_inf/D, grid definition, instantaneous-values note),
then a header row (x_D, y_D, ...), then one data row per sampled point. The grid is the
(nx+1) x (ny+1) vertices of an nx x ny-cell PlaneProbePart; vertices inside the D=1 cylinder
(x_D^2 + y_D^2 < 0.25) are legitimately absent from the export, and the CSV's own
'# grid: nodes ... omitted' comment records how many. Reports, over the data rows: blank lines,
rows with the wrong field count, NaN/empty values in any field, duplicate (x_D, y_D) pairs (exact
match after stripping), points whose (x_D, y_D) do not snap (within half a grid cell) onto the
nominal node lattice defined by --nx/--ny/--x0/--x1/--y0/--y1 (node counts, not cell counts; or
parsed from the CSV's own '# grid: ...' comment line when present), and lattice vertices that are
absent from the data but do not satisfy x_D^2 + y_D^2 < 0.25 (an unexplained, not cylinder-cutout,
omission). Prints one line per category with its count and, for duplicates/off-grid/bad-omission
points, up to 5 example rows (1-based data row numbers where applicable). Exits 0 only if the row
count is exactly nx*ny - k (k = nodes omitted per the header) and every other category is empty;
exits 1 otherwise.

The T9 grid is 241 x 121 nodes over x_D [-2, 10], y_D [-3, 3] (spacing 0.05); it is read from the
snapshot's own '# grid:' comment, so no flags are needed. The snapshot_index.csv next to the CSV
(or --index PATH; --no-index skips it) is validated too: header file,step,tU_D; one row per
snapshot_[0-9]*.csv in the directory, each file present; step and tU_D strictly increasing with
constant spacing; and, when the checked CSV is listed, its '# t*U_inf/D' agrees with its row.
"""
import argparse
import csv
import math
import re
import sys
from pathlib import Path

GRID_COMMENT = re.compile(
    r"nodes (\d+) x (\d+),\s*x_D in \[([^,]+),\s*([^\]]+)\],\s*y_D in \[([^,]+),\s*([^\]]+)\],"
    r"\s*(\d+) nodes inside the body omitted")


def parse_grid_from_comments(lines):
    for line in lines:
        m = GRID_COMMENT.search(line)
        if m:
            nx, ny, x0, x1, y0, y1, k = m.groups()
            return float(x0), float(x1), float(y0), float(y1), int(nx), int(ny), int(k)
    return None


def is_nan_or_empty(cell):
    c = cell.strip()
    return c == "" or c.lower() in ("nan", "-nan")


BODY_TOL = 1e-9  # same tolerance as t9/ExportSnapshots.java: wall vertices sit at r^2 = 0.25
TIME_TOL = 1e-5  # tU_D is written with 6 decimals


def check_index(index_path, csv_path, comment_lines):
    """Returns a list of problem strings for snapshot_index.csv (empty list: clean)."""
    problems = []
    if not index_path.is_file():
        return ["index file not found: " + index_path.name]
    rows = [l for l in index_path.read_text().splitlines() if l.strip() != ""]
    if not rows or rows[0].strip() != "file,step,tU_D":
        return ["index header is not 'file,step,tU_D'"]
    entries = []
    for n, line in enumerate(rows[1:], start=1):
        cells = line.split(",")
        try:
            if len(cells) != 3:
                raise ValueError
            entries.append((cells[0], int(cells[1]), float(cells[2])))
        except ValueError:
            problems.append(f"index row {n} malformed: {line!r}")
    if problems:
        return problems
    files = sorted(p.name for p in index_path.parent.glob("snapshot_[0-9]*.csv"))
    if len(entries) != len(files):
        problems.append(f"index has {len(entries)} rows but {len(files)} snapshot files are present")
    names = [e[0] for e in entries]
    if names != sorted(names) or len(set(names)) != len(names):
        problems.append("index file names are not unique and in order")
    for name in names:
        if not (index_path.parent / name).is_file():
            problems.append(f"index lists a missing file: {name}")
            break
    steps = [e[1] for e in entries]
    times = [e[2] for e in entries]
    if any(b <= a for a, b in zip(steps, steps[1:])):
        problems.append("step is not strictly increasing")
    if any(b <= a for a, b in zip(times, times[1:])):
        problems.append("tU_D is not strictly increasing")
    if len(times) > 1:
        d0 = times[1] - times[0]
        worst = max(abs((b - a) - d0) for a, b in zip(times, times[1:]))
        if worst > TIME_TOL:
            problems.append(f"tU_D spacing is not constant (first {d0:.6f}, worst deviation {worst:.2e})")
        s0 = steps[1] - steps[0]
        if any((b - a) != s0 for a, b in zip(steps, steps[1:])):
            problems.append("step spacing is not constant")
    for e in entries:
        if e[0] == csv_path.name:
            for l in comment_lines:
                if l.startswith("# t*U_inf/D"):
                    t = float(l.split("=")[1])
                    if abs(t - e[2]) > TIME_TOL:
                        problems.append(f"{e[0]}: header tU/D {t} != index {e[2]}")
    print(f"index: {len(entries)} rows, tU_D {times[0] if times else '-'} .. {times[-1] if times else '-'}"
          + (f", spacing {times[1] - times[0]:.6f}" if len(times) > 1 else ""))
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv_path", type=Path)
    ap.add_argument("--nx", type=int, help="node count along x (e.g. 241), not cell count")
    ap.add_argument("--ny", type=int, help="node count along y (e.g. 121), not cell count")
    ap.add_argument("--x0", type=float)
    ap.add_argument("--x1", type=float)
    ap.add_argument("--y0", type=float)
    ap.add_argument("--y1", type=float)
    ap.add_argument("--k", type=int, help="nodes inside the body expected to be omitted")
    ap.add_argument("--index", type=Path, help="snapshot_index.csv (default: next to csv_path)")
    ap.add_argument("--no-index", action="store_true", help="skip the snapshot_index.csv check")
    args = ap.parse_args()

    raw_lines = args.csv_path.read_text().splitlines()
    comment_lines = [l for l in raw_lines if l.startswith("#")]
    parsed = parse_grid_from_comments(comment_lines)
    if parsed is None and None in (args.nx, args.ny, args.x0, args.x1, args.y0, args.y1, args.k):
        sys.exit("check_snapshot: no '# grid: ...' comment found; "
                  "pass --nx --ny --x0 --x1 --y0 --y1 --k.")
    x0, x1, y0, y1, nx, ny, k = parsed if parsed else (None,) * 7
    x0 = args.x0 if args.x0 is not None else x0
    x1 = args.x1 if args.x1 is not None else x1
    y0 = args.y0 if args.y0 is not None else y0
    y1 = args.y1 if args.y1 is not None else y1
    nx = args.nx if args.nx is not None else nx
    ny = args.ny if args.ny is not None else ny
    k = args.k if args.k is not None else k
    dx = (x1 - x0) / (nx - 1)
    dy = (y1 - y0) / (ny - 1)

    body_lines = [l for l in raw_lines if not l.startswith("#")]
    if not body_lines:
        sys.exit("check_snapshot: no header/data lines found.")
    header = body_lines[0].split(",")
    data_lines = body_lines[1:]

    try:
        xi = header.index("x_D")
        yi = header.index("y_D")
    except ValueError:
        sys.exit("check_snapshot: header has no x_D/y_D column: " + str(header))

    blanks = []
    wrong_count = []
    nan_rows = []
    seen = {}
    duplicates = []
    off_grid = []
    present = set()
    good = 0

    for n, line in enumerate(data_lines, start=1):
        if line.strip() == "":
            blanks.append(n)
            continue
        cells = line.split(",")
        if len(cells) != len(header):
            wrong_count.append(n)
            continue
        if any(is_nan_or_empty(c) for c in cells):
            nan_rows.append(n)
            continue
        xd_s, yd_s = cells[xi].strip(), cells[yi].strip()
        try:
            xd, yd = float(xd_s), float(yd_s)
        except ValueError:
            nan_rows.append(n)
            continue

        key = (xd_s, yd_s)
        if key in seen:
            duplicates.append((n, seen[key], xd_s, yd_s))
            continue
        seen[key] = n

        ix = round((xd - x0) / dx)
        iy = round((yd - y0) / dy)
        on_grid = (0 <= ix < nx and 0 <= iy < ny
                   and abs(xd - (x0 + ix * dx)) <= 0.49 * dx
                   and abs(yd - (y0 + iy * dy)) <= 0.49 * dy)
        if not on_grid:
            off_grid.append((n, xd_s, yd_s))
            continue

        present.add((ix, iy))
        good += 1

    # Every lattice vertex absent from the data must be inside the D=1 cylinder; anything else
    # is an unexplained deficit, same rule as t9/ExportSnapshots.java's writeWithHeader.
    bad_omissions = []
    omitted = 0
    for iy in range(ny):
        for ix in range(nx):
            if (ix, iy) in present:
                continue
            omitted += 1
            vx = x0 + ix * dx
            vy = y0 + iy * dy
            if vx * vx + vy * vy >= 0.25 + BODY_TOL:
                bad_omissions.append((ix, iy, vx, vy))

    total = len(data_lines)
    expected = nx * ny - (k if k is not None else omitted)

    def report(name, items, example_fmt):
        print(f"{name}: {len(items)}")
        for item in items[:5]:
            print("  " + example_fmt(item))

    print(f"rows: {total} (expected {expected} = {nx} x {ny} nodes - {omitted} omitted)")
    if k is not None and k != omitted:
        print(f"header says {k} nodes omitted, but {omitted} lattice vertices are actually absent")
    report("blank lines", blanks, lambda n: f"line {n}")
    report("wrong field count", wrong_count, lambda n: f"line {n}")
    report("NaN/empty values", nan_rows, lambda n: f"line {n}")
    report("duplicate (x_D, y_D)", duplicates,
           lambda t: f"line {t[0]} duplicates line {t[1]} at ({t[2]}, {t[3]})")
    report("off-grid (x_D, y_D)", off_grid, lambda t: f"line {t[0]} at ({t[1]}, {t[2]})")
    report("unexplained omissions (not inside the body)", bad_omissions,
           lambda t: f"vertex ix={t[0]} iy={t[1]} at (x_D={t[2]}, y_D={t[3]})")
    print(f"good rows (on-grid, unique, numeric): {good}")

    index_problems = []
    if not args.no_index:
        index_path = args.index if args.index else args.csv_path.parent / "snapshot_index.csv"
        index_problems = check_index(index_path, args.csv_path, comment_lines)
        report("index problems", index_problems, lambda t: t)

    ok = (total == expected and not index_problems and not blanks and not wrong_count and not nan_rows
          and not duplicates and not off_grid and not bad_omissions
          and (k is None or k == omitted))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
