#!/usr/bin/env python3
"""Plot the limiter ladder of the 2D cylinder at Re 700.

Reads ../data/psi_ladder.csv and ../data/centerline.csv, writes to ../figures:
  centerline_velocity.{png,svg}  u/U on the wake axis for seven settings
  lr_vs_psi.{png,svg}            recirculation length against the TVB factor psi
  delta_vs_psi.{png,svg}         change of Lr and Cd against psi = 1, one scale
Paths are resolved relative to this file.
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
FIG = HERE.parent / "figures"
FIG.mkdir(exist_ok=True)

BLUE = "#1f5fbf"
ORANGE = "#d9780a"
GREY = "#6b6b6b"
X_ZERO = 2.5e-5   # where psi = 0 is drawn, left of the break in the log axis
X_OFF = 1.0e-5    # where "TVB off" is drawn


def read(name):
    with open(DATA / name, newline="") as f:
        return list(csv.DictReader(f))


def xpos(r):
    if r["tvb"] == "off":
        return X_OFF
    return X_ZERO if float(r["psi"]) == 0 else float(r["psi"])


def psi_axis(ax, ylabel):
    ax.set_xscale("log")
    ax.set_xlim(6e-6, 1.6)
    ax.set_xticks([X_OFF, X_ZERO, 1e-4, 1e-3, 1e-2, 1e-1, 1])
    ax.set_xticklabels(["TVB\noff", "0", r"$10^{-4}$", r"$10^{-3}$", r"$10^{-2}$",
                        r"$10^{-1}$", "1"])
    ax.minorticks_off()
    ax.set_xlabel(r"TVB factor $\psi$ (TVB on)")
    ax.set_ylabel(ylabel)
    ax.grid(True, color="#dddddd", linewidth=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.axvline(5.5e-5, color=GREY, linewidth=0.8, linestyle=":")


def save(fig, name):
    fig.savefig(FIG / f"{name}.png")
    fig.savefig(FIG / f"{name}.svg")
    plt.close(fig)


def centerline(rows):
    cols = read("centerline.csv")
    x = [float(r["x_over_d"]) for r in cols]
    lr = {r["run"]: float(r["lr_over_d"]) for r in rows}
    runs = [("psi_1", r"$\psi = 1$", "#0b2a5c", "-"),
            ("psi_0.05", r"$\psi = 0.05$", "#1f5fbf", "-"),
            ("psi_0.01", r"$\psi = 0.01$", "#4f8fdc", "-"),
            ("psi_0.001", r"$\psi = 0.001$", "#86b6ea", "-"),
            ("psi_0.0001", r"$\psi = 0.0001$", "#b9d5f3", "-"),
            ("psi_0", r"$\psi = 0$", "#7a7a7a", "--"),
            ("tvb_off", "TVB off", ORANGE, "-")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.6, 3.9), dpi=300,
                               gridspec_kw={"width_ratios": [1.55, 1]})
    for run, lab, col, ls in runs:
        u = [float(r[run]) for r in cols]
        for ax in (a, b):
            ax.plot(x, u, ls, color=col, linewidth=1.5, label=lab)
        b.plot(0.5 + lr[run], 0, "o", color=col, markersize=4.5, zorder=5)
    for ax in (a, b):
        ax.axhline(0, color="black", linewidth=0.7)
        ax.grid(True, color="#dddddd", linewidth=0.6)
        ax.set_xlabel(r"$x / D$")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    a.set_xlim(0, 60)
    a.set_ylim(-1.6, 1.0)
    a.set_ylabel(r"$u / U$ on the wake axis")
    a.legend(loc="upper left", fontsize=8.5, ncol=2, columnspacing=1.0, handlelength=1.6,
             bbox_to_anchor=(0.02, 1.0))
    b.set_xlim(34, 47)
    b.set_ylim(-0.25, 0.25)
    b.set_title("where the axis velocity changes sign", fontsize=9.5)
    fig.tight_layout()
    save(fig, "centerline_velocity")


def ladder(rows):
    down = [r for r in rows if r["branch"] == "down"]
    up = [r for r in rows if r["branch"] == "up"]
    ref = next(r for r in down if r["run"] == "psi_1")
    lr0, cd0 = float(ref["lr_over_d"]), float(ref["cd"])
    on = [r for r in down if r["tvb"] == "on" and float(r["psi"]) > 0]
    ends = [r for r in down if r not in on]

    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=300)
    ax.plot([xpos(r) for r in on], [float(r["lr_over_d"]) for r in on], "o-", color=BLUE,
            markersize=6.5, linewidth=1.2, label=r"stepping $\psi$ down")
    ax.plot([xpos(r) for r in ends], [float(r["lr_over_d"]) for r in ends], "o", color=BLUE,
            markersize=6.5)
    ax.plot([xpos(r) for r in up], [float(r["lr_over_d"]) for r in up], "o",
            markerfacecolor="none", markeredgecolor=ORANGE, markersize=11.5,
            markeredgewidth=1.5, label=r"stepping back up from $\psi = 0$")
    psi_axis(ax, r"recirculation length $L_r / D$")
    ax.set_ylim(34, 46)
    ax.legend(loc="upper left")
    fig.tight_layout()
    save(fig, "lr_vs_psi")

    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=300)
    for key, v0, mark, col, lab in (("lr_over_d", lr0, "o", BLUE, r"$L_r$"),
                                    ("cd", cd0, "s", ORANGE, r"$C_d$")):
        ax.plot([xpos(r) for r in on], [100 * (float(r[key]) - v0) / v0 for r in on],
                mark + "-", color=col, markersize=6.5, linewidth=1.2, label=lab)
        ax.plot([xpos(r) for r in ends], [100 * (float(r[key]) - v0) / v0 for r in ends],
                mark, color=col, markersize=6.5)
    psi_axis(ax, r"change against $\psi = 1$ (%)")
    ax.set_ylim(-22, 2)
    ax.legend(loc="center right")
    fig.tight_layout()
    save(fig, "delta_vs_psi")

    print(f"{'run':14s} {'Lr/D':>7s} {'dLr %':>7s} {'Cd':>9s} {'dCd %':>7s}")
    for r in rows:
        a, c = float(r["lr_over_d"]), float(r["cd"])
        print(f"{r['run']:14s} {a:7.3f} {100 * (a - lr0) / lr0:+7.2f} {c:9.5f} "
              f"{100 * (c - cd0) / cd0:+7.2f}")


def main():
    plt.rcParams.update({"font.size": 11, "axes.labelsize": 12, "legend.frameon": False})
    rows = read("psi_ladder.csv")
    centerline(rows)
    ladder(rows)


if __name__ == "__main__":
    main()
