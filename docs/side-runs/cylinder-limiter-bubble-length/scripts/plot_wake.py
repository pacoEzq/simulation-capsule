#!/usr/bin/env python3
"""Draw the recirculation bubble behind the cylinder for four limiter settings.

Reads ../data/wake_*.csv (cell values, lengths in diameters, velocities over U)
and ../data/psi_ladder.csv, writes ../figures/wake_bubble.png.
The runs solve the upper half of the flow, the lower half is drawn as its mirror image.
Paths are resolved relative to this file.
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Circle  # noqa: E402
from scipy.interpolate import LinearNDInterpolator  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
FIG = HERE.parent / "figures"
FIG.mkdir(exist_ok=True)

CASES = [("psi_0.05", r"TVB on, $\psi = 0.05$"),
         ("psi_0.001", r"TVB on, $\psi = 0.001$"),
         ("psi_0", r"TVB on, $\psi = 0$"),
         ("tvb_off", "TVB off")]
X0, X1, YMAX = -3.0, 51.0, 6.0
STEP = 0.04  # grid spacing of the picture, in diameters


def ladder():
    with open(DATA / "psi_ladder.csv", newline="") as f:
        return {r["run"]: r for r in csv.DictReader(f)}


def field(name):
    """Interpolate the cell values of one run onto a regular grid, both halves."""
    d = np.loadtxt(DATA / f"wake_{name}.csv", delimiter=",", skiprows=1)
    x, y, u, v = d.T
    pts = np.column_stack([np.r_[x, x], np.r_[y, -y]])
    gx = np.arange(X0, X1 + STEP / 2, STEP)
    gy = np.arange(-YMAX, YMAX + STEP / 2, STEP)
    GX, GY = np.meshgrid(gx, gy)
    U = LinearNDInterpolator(pts, np.r_[u, u])(GX, GY)
    V = LinearNDInterpolator(pts, np.r_[v, -v])(GX, GY)
    inside = GX ** 2 + GY ** 2 < 0.25
    U[inside] = np.nan
    V[inside] = np.nan
    return gx, gy, U, V


def main():
    plt.rcParams.update({"font.size": 10, "axes.labelsize": 11})
    lad = ladder()
    norm = TwoSlopeNorm(vmin=-1.5, vcenter=0.0, vmax=1.5)
    cmap = plt.get_cmap("RdBu_r", 256)
    fig, axes = plt.subplots(len(CASES), 1, figsize=(7.6, 7.9), dpi=300, sharex=True)
    for ax, (name, title) in zip(axes, CASES):
        gx, gy, U, V = field(name)
        im = ax.imshow(U, origin="lower", extent=(gx[0], gx[-1], gy[0], gy[-1]),
                       cmap=cmap, norm=norm, interpolation="bilinear", aspect="equal")
        ax.streamplot(gx, gy, np.nan_to_num(U), np.nan_to_num(V), density=(2.2, 0.55),
                      color="#333333", linewidth=0.35, arrowsize=0.45)
        ax.contour(gx, gy, U, levels=[0.0], colors="black", linewidths=1.1)
        ax.add_patch(Circle((0, 0), 0.5, facecolor="white", edgecolor="black",
                            linewidth=0.8, zorder=5))
        lr = float(lad[name]["lr_over_d"])
        xe = 0.5 + lr
        ax.plot([xe, xe], [-1.6, 1.6], color="black", linewidth=1.0)
        ax.text(xe + 0.45, 2.0, rf"$L_r = {lr:.2f}\,D$", fontsize=9.5, va="bottom", ha="left",
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.5))
        ax.text(X0 + 0.6, YMAX - 0.6, title, fontsize=10, va="top", ha="left",
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=2.0))
        ax.set_xlim(X0, X1)
        ax.set_ylim(-YMAX, YMAX)
        ax.set_yticks([-5, 0, 5])
        ax.set_ylabel(r"$y / D$")
    axes[-1].set_xlabel(r"$x / D$")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.93, bottom=0.07, hspace=0.12)
    cax = fig.add_axes([0.30, 0.965, 0.40, 0.012])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[-1.5, -1, -0.5, 0, 0.5, 1, 1.5])
    cb.ax.tick_params(labelsize=8, length=2)
    fig.text(0.285, 0.971, r"$u / U$", ha="right", va="center", fontsize=10)
    fig.savefig(FIG / "wake_bubble.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
