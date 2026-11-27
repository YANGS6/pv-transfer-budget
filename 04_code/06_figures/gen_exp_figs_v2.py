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
    g, _, _ = gains(d)
    mat = np.array([[g.get((s, k), np.nan) for k in BUDGETS] for s in NAMES])
    six = np.nanmean(mat, 0)
    five = np.nanmean(np.array([[g.get((s, k), np.nan) for k in BUDGETS]
                                for s in NAMES if s != "hn_aieryanke"]), 0)
    x = np.asarray(BUDGETS, float)
    fig, ax = plt.subplots(figsize=(9.6, 5.4))
    ax.fill_between(x, np.nanmin(mat, 0), np.nanmax(mat, 0), color="#999999", alpha=0.18,
                    label="Six-target site range")
    for s in NAMES:
        ax.plot(x, [g.get((s, k), np.nan) for k in BUDGETS], "-", color="#bbbbbb", lw=0.9)
    ax.plot(x, six, "o-", color="#202B33", lw=2.2, ms=5, label="Six-target mean")
    ax.plot(x, five, "o--", mfc="white", color="#2878A5", lw=1.9, ms=5,
            label="Five-target sensitivity (excludes Aier)")
    for xi, v in zip(x, six):
        if np.isfinite(v):
            ax.annotate(f"{v:.1f}%", (xi, v), xytext=(0, 9), textcoords="offset points",
                        ha="center", fontsize=7.5, color="#202B33")
    ax.axhline(0, color="#444444", lw=0.9)
    ax.set_xscale("log")
    ax.set_xticks(x, [str(v) for v in BUDGETS]); ax.minorticks_off()
    ax.set_xlabel("Target-history budget (days)")
    ax.set_ylabel("Change in daylight nRMSE vs. scratch (%)")
    ax.grid(axis="y", color="#dddddd", lw=0.6)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    p = FIG / "fig03_budget_curve.png"; fig.savefig(p, dpi=300, bbox_inches="tight"); plt.close(fig)
    return p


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