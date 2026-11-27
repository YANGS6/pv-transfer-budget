# -*- coding: utf-8 -*-
"""Regenerate the four data figures of the expanded manuscript from canonical CSVs."""

import os as _os
import sys as _sys
from pathlib import Path as _Path

_CODE_DIR = _Path(__file__).resolve().parents[1]
for _p in (str(_CODE_DIR), str(_CODE_DIR / "01_core")):
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
from common_paths import (  # noqa: E402
    CODE_DIR, DATA_DIR, FIG_DIR, RAW_DIR, RES_DIR, ROOT,
)
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RES = RES_DIR
FIG = FIG_DIR
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
NAMES = {
    "ah_tongfeng_1": "Tongfeng-1", "ah_tongfeng_2": "Tongfeng-2",
    "gd_xiaolan": "Xiaolan", "gd_zhongshan": "Zhongshan",
    "hn_aieryanke": "Aier", "hn_dongfanghong": "Dongfanghong",
}
FILES = ["e2_expand_val_nrmse.csv", "e2_expand_mid.csv", "e2_expand_long.csv"]


def load():
    d = pd.concat([pd.read_csv(RES / f, encoding="utf-8-sig") for f in FILES], ignore_index=True)
    return d[d.budget.isin(BUDGETS)]


def gains(d):
    b = d[d.source == "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    t = d[d.source != "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    return ((t - b) / b * 100), b, t


def budget_fig(d):
    """Figure 3: transfer gain vs. budget.

    Encoding: equal spacing across the eight discrete levels; vertical bars give
    the six-site min-max range (no interpolation between budgets); the five-site
    series is drawn only where it differs (150/180 d).
    """
    from matplotlib.ticker import MultipleLocator

    g, _, _ = gains(d)
    sites = list(NAMES)
    mat = np.array([[g.get((s, k), np.nan) for k in BUDGETS] for s in sites])
    six = np.nanmean(mat, 0)
    five = np.nanmean(mat[[i for i, s in enumerate(sites) if s != "hn_aieryanke"]], 0)
    n = len(BUDGETS)
    x = np.arange(n)

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.edgecolor": "#b6b6b6", "axes.linewidth": 0.9})
    fig, ax = plt.subplots(figsize=(9.6, 5.0), constrained_layout=True)

    lo, hi = np.nanmin(mat, 0), np.nanmax(mat, 0)
    for i in range(n):
        ax.plot([x[i], x[i]], [lo[i], hi[i]], color="#9a9a9a", lw=4.6, alpha=0.28,
                solid_capstyle="round", zorder=1)
    ax.plot([], [], color="#9a9a9a", lw=4.6, alpha=0.28,
            label="Site range (min\u2013max, 6 sites)")

    ax.axhline(0, color="#7d7d7d", lw=1.0, zorder=2)
    ax.plot(x, six, "-", color="#161616", lw=2.5, zorder=4, solid_capstyle="round",
            label="Six-site mean")
    ax.plot(x, six, "o", ms=7.5, mfc="#161616", mec="white", mew=1.5, zorder=5)
    for i in (6, 7):
        ax.plot([x[i] + 0.17], [five[i]], "o", ms=7.0, mfc="white", mec="#2b6f9e",
                mew=1.7, zorder=5)
    ax.plot([], [], "o", ms=7.0, mfc="white", mec="#2b6f9e", mew=1.7,
            label="Five-site mean (differs only at 150/180 d)")

    def _lab(xi, yi, text, color, dx=0, dy=0, ha="center"):
        ax.annotate(text, (xi, yi), xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va="center", fontsize=9.2, color=color, zorder=8,
                    bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="none", alpha=0.95))

    _lab(x[0], six[0], f"{six[0]:.1f}%", "#161616", dx=13, dy=-11, ha="left")
    _lab(x[1], six[1], f"{six[1]:.1f}%", "#161616", dx=-14, dy=6, ha="right")
    _lab(x[2], six[2], f"{six[2]:.1f}%", "#161616", dx=-14, dy=7, ha="right")

    yb = 5.4
    ax.plot([x[3], x[6]], [yb, yb], color="#555555", lw=1.0, zorder=6)
    for xi in (x[3], x[6]):
        ax.plot([xi, xi], [yb - 0.5, yb + 0.5], color="#555555", lw=1.0, zorder=6)
    ax.annotate("plateau: \u22123.9% to \u22122.0%", ((x[3] + x[6]) / 2, yb + 0.55),
                ha="center", va="bottom", fontsize=9.0, color="#444444", zorder=6)

    _lab(x[7], six[7], f"{six[7]:.1f}%", "#161616", dx=14, dy=9, ha="left")
    _lab(x[7] + 0.17, five[7], f"{five[7]:.1f}%", "#2b6f9e", dx=13, dy=-8, ha="left")
    _lab(x[6] + 0.17, five[6], f"{five[6]:.1f}%", "#2b6f9e", dx=13, dy=-9, ha="left")

    ax.axvspan(-0.5, 2.5, color="#e8a33d", alpha=0.06, zorder=0, lw=0)
    ax.plot([-0.5, 2.5], [8.3, 8.3], color="#c99433", lw=1.1, clip_on=False, zorder=3)
    ax.annotate("cold start  \u2264 30 days", xy=(1.0, 7.7), ha="center", va="top",
                fontsize=9.2, color="#8a6620")

    ax.set_xticks(x)
    ax.set_xticklabels([str(v) for v in BUDGETS], fontsize=9.8)
    ax.set_xlim(-0.5, n - 0.30)
    ax.set_ylim(-29, 9.5)
    ax.yaxis.set_major_locator(MultipleLocator(5))
    ax.set_xlabel("Target-history budget (days; the eight levels are not equally spaced)",
                  fontsize=10.2, labelpad=6)
    ax.set_ylabel("Change in daylight nRMSE vs. scratch (%)", fontsize=10.2, labelpad=6)
    ax.grid(axis="y", color="#e8e8e8", lw=0.9, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.155), ncol=3, frameon=False,
              fontsize=9.0, handletextpad=0.9, columnspacing=2.4)

    fig.savefig(FIG / "fig03_budget_curve.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return FIG / "fig03_budget_curve.png"


def abs_fig(d):
    b = d[d.source == "none"].groupby("budget")["nrmse_day"].mean()
    t = d[d.source != "none"].groupby("budget")["nrmse_day"].mean()
    x = np.asarray(BUDGETS, float)
    fig, ax = plt.subplots(figsize=(9.6, 5.4))
    ax.plot(x, [b.get(k) for k in BUDGETS], "o-", color="#202B33", lw=2.2, ms=5, label="Scratch GRU")
    ax.plot(x, [t.get(k) for k in BUDGETS], "s--", color="#2878A5", lw=2.0, ms=5,
            label="Transfer (mean of 3 sources)")
    ax.set_xscale("log")
    ax.set_xticks(x, [str(v) for v in BUDGETS]); ax.minorticks_off()
    ax.set_xlabel("Target-history budget (days)")
    ax.set_ylabel("Mean daylight nRMSE (p.u.)")
    ax.grid(axis="y", color="#dddddd", lw=0.6)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    p = FIG / "fig04_absolute_error.png"; fig.savefig(p, dpi=300, bbox_inches="tight"); plt.close(fig)
    return p


def grid_fig(d):
    g, _, _ = gains(d)
    fig, axes = plt.subplots(2, 3, figsize=(10.4, 5.9), sharey=True)
    colors = ["#2878A5", "#59A14F", "#E15759", "#B07AA1", "#F28E2B", "#76B7B2"]
    for ax, (site, col) in zip(axes.flat, zip(NAMES, colors)):
        vals = [g.get((site, k), np.nan) for k in BUDGETS]
        ax.bar(np.asarray(BUDGETS, float), vals, width=[3, 4, 8, 12, 14, 16, 18, 20],
               color=col, alpha=0.85)
        ax.axhline(0, color="#333333", lw=0.8)
        ax.set_title(NAMES[site], fontsize=9)
        ax.set_xscale("log")
        ax.set_xticks([7, 30, 90, 180], ["7", "30", "90", "180"], fontsize=7)
        ax.minorticks_off()
        ax.grid(axis="y", color="#eeeeee", lw=0.5)
    for ax in axes[:, 0]:
        ax.set_ylabel("Change vs scratch (%)")
    for ax in axes[1, :]:
        ax.set_xlabel("Budget (days)")
    fig.tight_layout()
    p = FIG / "fig05_per_site_grid.png"; fig.savefig(p, dpi=300, bbox_inches="tight"); plt.close(fig)
    return p


def spread_fig(d):
    gp = d[d.source != "none"].groupby(["target", "budget", "source"])["nrmse_day"].mean().unstack()
    sp = (gp.max(1) - gp.min(1)).groupby(level="budget").mean()
    x = np.asarray(BUDGETS, float)
    fig, ax = plt.subplots(figsize=(9.0, 5.2))
    ax.plot(x, [sp.get(k) for k in BUDGETS], "o-", color="#202B33", lw=2.0, ms=5)
    ax.set_xscale("log")
    ax.set_xticks(x, [str(v) for v in BUDGETS]); ax.minorticks_off()
    ax.set_xlabel("Target-history budget (days)")
    ax.set_ylabel("Mean source-to-source range (nRMSE)")
    ax.grid(axis="y", color="#dddddd", lw=0.6)
    fig.tight_layout()
    p = FIG / "fig06_source_spread.png"; fig.savefig(p, dpi=300, bbox_inches="tight"); plt.close(fig)
    return p


def main():
    d = load()
    for p in [budget_fig(d), abs_fig(d), grid_fig(d), spread_fig(d)]:
        print(p)
    g, b, t = gains(d)
    print("six:", {k: round(float(np.nanmean([g.get((s, k), np.nan) for s in NAMES])), 1) for k in BUDGETS})
    print("five:", {k: round(float(np.nanmean([g.get((s, k), np.nan) for s in NAMES if s != "hn_aieryanke"])), 1) for k in BUDGETS})


if __name__ == "__main__":
    main()