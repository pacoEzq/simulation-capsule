"""Cube at Re 300: streamwise velocity on the wake axis (y = z = 0).

Compares the converged base flow (quarter domain), the steady run on the
full domain (last iterate) and the transient time mean (t*U/D 725-867).

Usage:
    python3 fig_cube_re300_base_vs_mean.py [BASE.csv STEADY.csv MEAN.csv] [-o OUT.png]

Each CSV has a header row and two columns: x/D, u/U.
Without arguments the script reads cube_re300_axis_{base,steady,mean}.csv
from its own folder and writes cube-re300-base-vs-mean-axis.png there.
"""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
DEFAULTS = [HERE / f"cube_re300_axis_{k}.csv" for k in ("base", "steady", "mean")]
LABELS = [
    "Base flow (quarter domain, converged)",
    "Steady run (full domain, last iterate)",
    r"Transient time mean ($tU/D$ = 725–867)",
]
STYLES = [
    dict(color="#1f77b4", linestyle="--", linewidth=1.6),
    dict(color="#d62728", linestyle="-", linewidth=1.6),
    dict(color="black", linestyle=":", linewidth=2.0),
]


def read_profile(path):
    xs, us = [], []
    with open(path, newline="") as f:
        reader = csv.reader(f)
        next(reader)  # header
        for row in reader:
            if row:
                xs.append(float(row[0]))
                us.append(float(row[1]))
    return xs, us


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", nargs="*", type=Path, help="base, steady and mean CSV")
    ap.add_argument("-o", "--out", type=Path,
                    default=HERE / "cube-re300-base-vs-mean-axis.png")
    args = ap.parse_args()
    paths = args.csv or DEFAULTS
    if len(paths) != 3:
        ap.error("give three CSV files (base, steady, mean) or none")

    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.axhline(0.0, color="0.6", linewidth=0.6, zorder=0)
    for path, label, style in zip(paths, LABELS, STYLES):
        x, u = read_profile(path)
        ax.plot(x, u, label=label, **style)

    ax.set_xlim(0.5, 5.0)
    ax.set_xlabel("x/D")
    ax.set_ylabel("u/U on the wake axis")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(args.out, dpi=150)


if __name__ == "__main__":
    main()
