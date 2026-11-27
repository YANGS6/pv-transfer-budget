# -*- coding: utf-8 -*-
"""Rebuild the paper tables (表 1 / 4 / 5 / 6 / 7 / 8) from 03_results/raw.

All inputs are the archived per-cell CSVs; nothing is refitted. Run via
`.\run_all.ps1 -RebuildDerived` or directly:

    python 04_code/05_statistics/build_paper_tables.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
ROOT = CODE_DIR.parent
RAW = ROOT / "03_results" / "raw"
OUT = ROOT / "03_results"

BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
SITES = ["ah_tongfeng_1", "ah_tongfeng_2", "gd_xiaolan", "gd_zhongshan",
         "hn_aieryanke", "hn_dongfanghong"]
CN = {"ah_tongfeng_1": "铜峰一期", "ah_tongfeng_2": "铜峰二期", "gd_xiaolan": "小榄",
      "gd_zhongshan": "中山", "hn_aieryanke": "爱尔眼科", "hn_dongfanghong": "东方红"}


def load_main():
    d = pd.concat([pd.read_csv(RAW / f, encoding="utf-8-sig")
                   for f in ("e2_expand_val_nrmse.csv", "e2_expand_mid.csv",
                             "e2_expand_long.csv")], ignore_index=True)
    return d[d.budget.isin(BUDGETS)]


def per_budget(d):
    rows = []
    for B in BUDGETS:
        full = d[d.budget == B]
        six_b = full[full.source == "none"].groupby("target")["nrmse_day"].mean()
        six_t = full[full.source != "none"].groupby("target")["nrmse_day"].mean()
        g6 = (six_t - six_b) / six_b * 100
        if B >= 150:                      # 爱尔缺一折 -> 五站完整案例
            keep = [s for s in six_b.index if s != "hn_aieryanke"]
            sub = full[full.target.isin(keep)]
            b = sub[sub.source == "none"].groupby("target")["nrmse_day"].mean()
            t = sub[sub.source != "none"].groupby("target")["nrmse_day"].mean()
            g = (t - b) / b * 100
        else:
            b, t, g = six_b, six_t, g6
        rows.append(dict(
            budget_days=B,
            scratch_nrmse=round(float(b.mean()), 4),
            transfer_nrmse=round(float(t.mean()), 4),
            gain_five_site_pct=round(float(g.mean()), 2),
            gain_six_site_pct=round(float(g6.mean()), 2),
            site_min_pct=round(float(g.min()), 2),
            site_max_pct=round(float(g.max()), 2),
            n_sites=int(len(g)),
            basis="five-site complete case" if B >= 150 else "six-site complete"))
    return pd.DataFrame(rows)


def main():
    d = load_main()
    t4 = per_budget(d)
    t4.to_csv(OUT / "table04_budget_summary.csv", index=False, encoding="utf-8-sig")

    # 表 1：总表
    pd.DataFrame(dict(budget_days=BUDGETS,
                      six_site_gain_pct=t4.gain_six_site_pct.values,
                      five_site_gain_pct=t4.gain_five_site_pct.values)
                 ).to_csv(OUT / "table01_headline_gains.csv", index=False, encoding="utf-8-sig")

    # 表 6：逐站
    rows = []
    for B in BUDGETS:
        full = d[d.budget == B]
        b = full[full.source == "none"].groupby("target")["nrmse_day"].mean()
        t = full[full.source != "none"].groupby("target")["nrmse_day"].mean()
        g = (t - b) / b * 100
        for s in SITES:
            if s in g.index:
                rows.append(dict(site=CN[s], site_id=s, budget_days=B,
                                 gain_pct=round(float(g[s]), 2),
                                 n_folds=int(full[full.target == s].fold.nunique())))
    pd.DataFrame(rows).to_csv(OUT / "table06_per_site.csv", index=False, encoding="utf-8-sig")

    # 表 5：DM 四格（族大小 × 折间假设）
    fam = pd.read_csv(RAW / "dm_families.csv", encoding="utf-8-sig")
    dall = pd.read_csv(RAW / "dm_all.csv", encoding="utf-8-sig")
    dm = pd.read_csv(RAW / "dm_brown_summary.csv", encoding="utf-8-sig")
    rows = []
    for _, r in fam.iterrows():
        B = int(r.budget)
        rows.append(dict(
            budget_days=B, cells=int(r.cells),
            per_run_sig_pct=round(float((dall[dall.budget == B].p < 0.05).mean() * 100), 1),
            holm_indep_72cell=int(r.holm72_A), holm_indep_18cell=int(r.holm18_A),
            holm_corr_72cell=int(r.holm72_C), holm_corr_18cell=int(r.holm18_C),
            uncorrected_72cell=int(r.raw_A),
            median_rho=round(float(dm[dm.budget == B].rho_mean.median()), 3)))
    pd.DataFrame(rows).to_csv(OUT / "table05_dm_tests.csv", index=False, encoding="utf-8-sig")

    # 表 7 / 8：直接沿用上游产物
    for src, dst in (("decision_rule_final.csv", "table07_decision_rule.csv"),
                     ("e2c_external_summary_final.csv", "table08_external_benchmark.csv")):
        p = RAW / src
        if p.exists():
            pd.read_csv(p, encoding="utf-8-sig").to_csv(OUT / dst, index=False, encoding="utf-8-sig")

    print("表 1 / 4 / 5 / 6 / 7 / 8 已重建 ->", OUT)
    print(t4[["budget_days", "scratch_nrmse", "gain_five_site_pct",
              "gain_six_site_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()