# -*- coding: utf-8 -*-
"""Regenerate figure 8 (external vs main matrix) from the FIXED external run."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RES = r"E:\project\2026-last\results"
FIG = r"E:\project\2026-last\figures"
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]


def main_gains():
    d = pd.read_csv(os.path.join(RES, "e2_expand_seedfix.csv"), encoding="utf-8-sig")
    b = d[d.source == "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    t = d[d.source != "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    g = (t - b) / b * 100
    return {B: g.xs(B, level="budget") for B in BUDGETS}


def main():
    ext = pd.read_csv(os.path.join(RES, "e2c_external.csv"), encoding="utf-8-sig")
    mg = main_gains()
    xs, em, elo, ehi, mm = [], [], [], [], []
    for B in BUDGETS:
        s = ext[ext.budget == B]
        b = s[s.source == "none"].groupby("target")["nrmse_day"].mean()
        t = s[s.source != "none"].groupby("target")["nrmse_day"].mean()
        g = (t - b) / b * 100
        xs.append(B); em.append(g.mean()); elo.append(g.min()); ehi.append(g.max())
        mm.append(float(np.nanmean(mg[B])))

    fig, ax = plt.subplots(figsize=(9.4, 5.2))
    x = np.asarray(BUDGETS, float)
    ax.fill_between(x, elo, ehi, color="#999999", alpha=0.18, label="External 8-station range")
    ax.plot(x, em, "s-", color="#4E79A7", lw=2.2, ms=6, label="External benchmark (8 sites, LOO)")
    ax.plot(x, mm, "o--", color="#202B33", lw=2.0, ms=5, label="Main matrix (6 sites)")
    for xi, v in zip(x, em):
        ax.annotate(f"{v:.1f}%", (xi, v), xytext=(0, 8), textcoords="offset points",
                    ha="center", fontsize=7.5, color="#4E79A7")
    ax.axhline(0, color="#444444", lw=0.9)
    ax.set_xscale("log")
    ax.set_xticks(x, [str(v) for v in BUDGETS]); ax.minorticks_off()
    ax.set_xlabel("Target-history budget (days)")
    ax.set_ylabel("Change in daylight nRMSE vs. scratch (%)")
    ax.grid(axis="y", color="#dddddd", lw=0.6)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    p = os.path.join(FIG, "fig_external_vs_main.png")
    fig.savefig(p, dpi=300, bbox_inches="tight")
    print(p)
    print("ext:", dict(zip(BUDGETS, np.round(em, 1))))
    print("main:", dict(zip(BUDGETS, np.round(mm, 1))))


if __name__ == "__main__":
    main()
