#!/usr/bin/env python3
"""Plot how the drag of the eight runs of the first pass settles.

Reads ../data/convergence.csv (Cd every 50 iterations of each run, counted from the start of that run; a run begins from the final state of the run before it on the ladder)
and ../data/psi_ladder.csv, writes ../figures/convergence.{png,svg}: |Cd - Cd_end| on a log axis.
The dotted line marks 50,000 iterations, where the first version of this study stopped.
Paths are resolved relative to this file.
"""
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
FIG = HERE.parent / "figures"
FIG.mkdir(exist_ok=True)

RUNS = [("psi_1", r"$\psi = 1$", "#0b2a5c", "-"),
        ("psi_0.1", r"$\psi = 0.1$", "#2f6fc8", "-"),
        ("psi_0.02", r"$\psi = 0.02$", "#86b6ea", "-"),
        ("psi_0", r"$\psi = 0$", "#d9780a", "-"),
        ("tvb_off", "TVB off", "#6b6b6b", "--")]


def main():
    plt.rcParams.update({"font.size": 11, "axes.labelsize": 12, "legend.frameon": False})
    hist = defaultdict(list)
    with open(DATA / "convergence.csv", newline="") as f:
        for r in csv.DictReader(f):
            hist[r["run"]].append((int(r["iteration_of_run"]), float(r["cd"])))
    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=300)
    for run, lab, col, ls in RUNS:
        it, cd = zip(*hist[run])
        end = cd[-1]
        ax.plot([i / 1000 for i in it[:-1]], [max(abs(c - end), 1e-9) for c in cd[:-1]], ls, color=col,
                linewidth=1.3, label=lab)
    ax.axvline(50, color="#6b6b6b", linewidth=0.8, linestyle=":")
    ax.text(51.5, 2.2e-2, "first version\nstopped here", fontsize=9, va="top", color="#6b6b6b")
    ax.set_yscale("log")
    ax.set_ylim(1e-8, 3e-2)
    ax.set_xlim(0, 150)
    ax.set_xlabel("iterations of the run (thousands)")
    ax.set_ylabel(r"$|C_d - C_{d,\mathrm{end}}|$")
    ax.grid(True, color="#dddddd", linewidth=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(FIG / "convergence.png")
    fig.savefig(FIG / "convergence.svg")
    plt.close(fig)
    for run, *_ in RUNS:
        it, cd = zip(*hist[run])
        at50 = min(range(len(it)), key=lambda k: abs(it[k] - 50000))
        print(f"{run:9s} end {it[-1]:7d} it  Cd {cd[-1]:.6f}  at 50k {cd[at50]:.6f}  diff {cd[-1] - cd[at50]:+.2e}")


if __name__ == "__main__":
    main()
