# -*- coding: utf-8 -*-
"""Build paper-facing result tables from the archived canonical CSVs."""
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
for item in (str(CODE_DIR), str(CODE_DIR / "01_core")):
    if item not in sys.path:
        sys.path.insert(0, item)

import pandas as pd
from common_paths import RES_DIR

SITES = [
    "ah_tongfeng_1", "ah_tongfeng_2", "gd_xiaolan",
    "gd_zhongshan", "hn_aieryanke", "hn_dongfanghong",
]
SITE_NAMES = {
    "ah_tongfeng_1": "铜峰一期", "ah_tongfeng_2": "铜峰二期",
    "gd_xiaolan": "小榄", "gd_zhongshan": "中山",
    "hn_aieryanke": "爱尔眼科", "hn_dongfanghong": "东方红",
}
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]


def main_matrix():
    canonical = RES_DIR / "e2_expand_seedfix.csv"
    if canonical.exists():
        return pd.read_csv(canonical, encoding="utf-8-sig")
    files = ["e2_expand_val_nrmse.csv", "e2_expand_mid.csv", "e2_expand_long.csv"]
    return pd.concat(
        [pd.read_csv(RES_DIR / name, encoding="utf-8-sig") for name in files],
        ignore_index=True,
    )


def main():
    data = main_matrix()
    rows = []
    per_site = []
    for budget in BUDGETS:
        part = data[data.budget == budget]
        base = part[part.source == "none"].groupby("target").nrmse_day.mean()
        transfer = part[part.source != "none"].groupby("target").nrmse_day.mean()
        gain = (transfer - base) / base * 100
        gain5 = gain.drop(index="hn_aieryanke", errors="ignore") if budget >= 150 else gain
        gain6 = gain
        rows.append({
            "budget_days": budget,
            "scratch_nrmse": round(float(base.mean()), 4),
            "transfer_nrmse": round(float(transfer.mean()), 4),
            "gain_five_site_pct": round(float(gain5.mean()), 2),
            "gain_six_site_pct": round(float(gain6.mean()), 2),
            "site_min_pct": round(float(gain.min()), 2),
            "site_max_pct": round(float(gain.max()), 2),
            "n_sites": int(gain.count()),
            "basis": "six-site available folds; five-site complete case also reported"
            if budget >= 150 else "six-site complete",
        })
        for site in SITES:
            if site in gain.index:
                per_site.append({
                    "site": SITE_NAMES[site],
                    "site_id": site,
                    "budget_days": budget,
                    "gain_pct": round(float(gain[site]), 2),
                    "n_folds": int(part[part.target == site].fold.nunique()),
                })

    summary = pd.DataFrame(rows)
    summary.to_csv(RES_DIR.parent / "table04_budget_summary.csv",
                   index=False, encoding="utf-8-sig")
    pd.DataFrame(per_site).to_csv(RES_DIR.parent / "table06_per_site.csv",
                                  index=False, encoding="utf-8-sig")
    pd.DataFrame({
        "budget_days": BUDGETS,
        "six_site_gain_pct": summary.gain_six_site_pct,
        "five_site_gain_pct": summary.gain_five_site_pct,
    }).to_csv(RES_DIR.parent / "table01_headline_gains.csv",
              index=False, encoding="utf-8-sig")

    dm = pd.read_csv(RES_DIR / "dm_brown_summary.csv", encoding="utf-8-sig")
    sensitivity = pd.read_csv(RES_DIR / "dm_sensitivity.csv", encoding="utf-8-sig")
    conservative = sensitivity[
        sensitivity.variant == "C_folds_fully_correlated"
    ].set_index("budget")
    runs = pd.read_csv(RES_DIR / "dm_all.csv", encoding="utf-8-sig")
    dm_rows = []
    for budget in sorted(dm.budget.unique()):
        cells = dm[dm.budget == budget]
        dm_rows.append({
            "budget_days": int(budget),
            "cells": len(cells),
            "per_run_sig_pct": round(float(
                (runs[runs.budget == budget].p < 0.05).mean() * 100
            ), 1),
            "holm_sig_folds_independent": int(cells.sig_holm.sum()),
            "uncorrected_sig": int((cells.p_comb < 0.05).sum()),
            "holm_sig_folds_correlated": int(conservative.loc[budget, "holm"]),
            "median_rho": round(float(cells.rho_mean.median()), 3),
        })
    pd.DataFrame(dm_rows).to_csv(
        RES_DIR.parent / "table05_dm_tests.csv", index=False, encoding="utf-8-sig"
    )
    pd.read_csv(RES_DIR / "decision_rule_final.csv", encoding="utf-8-sig").to_csv(
        RES_DIR.parent / "table07_decision_rule.csv", index=False, encoding="utf-8-sig"
    )
    ext = pd.read_csv(
        RES_DIR.parent / "diagnostics" / "e2c_external_summary_final.csv",
        encoding="utf-8-sig",
    )
    ext.to_csv(RES_DIR.parent / "table08_external_benchmark.csv",
               index=False, encoding="utf-8-sig")
    index_path = RES_DIR.parent.parent / "02_figures" / "_figure_index.csv"
    figure_index = pd.read_csv(index_path, encoding="utf-8-sig")
    figure_index["bytes"] = figure_index["file"].map(
        lambda name: (index_path.parent / name).stat().st_size
    )
    figure_index.to_csv(index_path, index=False, encoding="utf-8-sig")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
