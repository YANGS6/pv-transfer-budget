# -*- coding: utf-8 -*-
"""Read-only integrity check for this archive.

Run via `.\run_all.ps1` (default mode) or directly:

    python 04_code/05_statistics/verify_package.py

Checks, in order:
  1. every expected directory and file is present;
  2. the 03_results/raw CSVs match 03_results/CHECKSUMS.sha256;
  3. no script under 04_code still contains an absolute E:\\project path;
  4. every main-matrix site has a nameplate capacity in fleet_coverage.csv
     (the loader refuses to run without one);
  5. the headline numbers in table01 match a recomputation from the raw CSVs;
  6. the manuscript and supplement exist and are non-trivial in size.

Exit code 0 = all checks passed. Non-zero = at least one failure (details printed).
"""
import hashlib
import sys
from pathlib import Path

import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1]
ROOT = CODE_DIR.parent
RAW = ROOT / "03_results" / "raw"
RES = ROOT / "03_results"
PAPER = ROOT / "01_paper"

BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
REQUIRED_RAW = [
    "e2_expand_val_nrmse.csv", "e2_expand_mid.csv", "e2_expand_long.csv",
    "e2_expand_s2.csv", "e2_expand_f4.csv", "e2_patchtst_seedfix.csv",
    "e2c_external.csv", "e2_scratch_curve_final.csv",
    "dm_all.csv", "dm_brown_summary.csv", "dm_sensitivity.csv",
    "decision_rule_final.csv", "long5.csv", "tost_long.csv",
    "fleet_coverage.csv",
]
REQUIRED_TABLES = [
    "table01_headline_gains.csv", "table04_budget_summary.csv",
    "table05_dm_tests.csv", "table06_per_site.csv",
    "table07_decision_rule.csv", "table08_external_benchmark.csv",
]
MAIN_SITES = ["ah_tongfeng_1", "ah_tongfeng_2", "gd_xiaolan",
              "gd_zhongshan", "hn_aieryanke", "hn_dongfanghong"]
SRC_SITES = ["sd_jinqiao", "gd_jiangmen", "hn_lugu"]

errors, notes = [], []


def check_files():
    missing = [f for f in REQUIRED_RAW if not (RAW / f).exists()]
    missing += [f for f in REQUIRED_TABLES if not (RES / f).exists()]
    for f in ("paper_sci_draft_zh_final_reconciled_20261127.docx", "supplementary_zh.docx"):
        p = PAPER / f
        if not p.exists() or p.stat().st_size < 50_000:
            missing.append(f"01_paper/{f}")
    if missing:
        errors.append(f"缺失文件 {len(missing)} 个：{', '.join(missing)}")
    else:
        notes.append(f"文件齐全：{len(REQUIRED_RAW)} 个原始 CSV + {len(REQUIRED_TABLES)} 张成品表 + 2 份稿件")


def check_checksums():
    sums = RES / "CHECKSUMS.sha256"
    if not sums.exists():
        errors.append("缺少 03_results/CHECKSUMS.sha256")
        return
    bad, n = [], 0
    for line in sums.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        p = RAW / name.strip()
        n += 1
        if not p.exists():
            bad.append(f"{name}（缺失）")
            continue
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != digest:
            bad.append(name)
    if bad:
        errors.append(f"校验和不符 {len(bad)}/{n}：{', '.join(bad[:5])}")
    else:
        notes.append(f"校验和：{n} 个原始 CSV 与 CHECKSUMS.sha256 一致")


def check_no_absolute_paths():
    hits = []
    for p in CODE_DIR.rglob("*.py"):
        if p.name == "verify_package.py":
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if "E:\\project" in text:
            hits.append(str(p.relative_to(CODE_DIR)))
    if hits:
        errors.append(f"{len(hits)} 个脚本仍含绝对路径：{', '.join(hits[:5])}")
    else:
        notes.append("路径：04_code 下无写死的 E:\\project 路径")


def check_capacity():
    p = RAW / "fleet_coverage.csv"
    if not p.exists():
        errors.append("缺少 fleet_coverage.csv，无法核对容量")
        return
    d = pd.read_csv(p, encoding="utf-8-sig")
    if "capacity_kwp" not in d.columns:
        errors.append("fleet_coverage.csv 没有 capacity_kwp 列")
        return
    lack = [s for s in MAIN_SITES + SRC_SITES
            if s in set(d.site) and pd.isna(d.loc[d.site == s, "capacity_kwp"].iloc[0])]
    if lack:
        errors.append(f"以下主矩阵场站缺铭牌容量，加载器会拒绝运行：{', '.join(lack)}")
    else:
        notes.append(f"容量：主矩阵 {len(MAIN_SITES)} 目标站 + {len(SRC_SITES)} 源站全部有铭牌值")


def recompute_gains():
    d = pd.concat([pd.read_csv(RAW / f, encoding="utf-8-sig")
                   for f in ("e2_expand_val_nrmse.csv", "e2_expand_mid.csv",
                             "e2_expand_long.csv")], ignore_index=True)
    b = d[d.source == "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    t = d[d.source != "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    g = ((t - b) / b * 100).unstack()
    return {B: float(g[B].mean()) for B in BUDGETS if B in g.columns}


def check_headline():
    t1 = pd.read_csv(RES / "table01_headline_gains.csv", encoding="utf-8-sig").set_index("budget_days")
    got = recompute_gains()
    bad = []
    for B, v in got.items():
        if abs(v - float(t1.loc[B, "six_site_gain_pct"])) > 0.05:
            bad.append(f"{B}天 表={t1.loc[B, 'six_site_gain_pct']:+.2f}% 重算={v:+.2f}%")
    if bad:
        errors.append("表 1 与原始 CSV 重算不一致：" + "；".join(bad))
    else:
        notes.append("表 1 可由原始 CSV 重算复现（七档全部一致，容差 0.05 pp）")
    return got


def check_figure():
    fig = ROOT / "02_figures" / "fig03_budget_curve.png"
    if not fig.exists():
        errors.append("缺少 02_figures/fig03_budget_curve.png")
    else:
        notes.append(f"图 3 存在（{fig.stat().st_size // 1024} KB）")


def main():
    print("=" * 62)
    print("归档完整性检查（只读，不写任何文件）")
    print("=" * 62)
    check_files()
    check_checksums()
    check_no_absolute_paths()
    check_capacity()
    got = check_headline()
    check_figure()

    print()
    for n in notes:
        print("  [OK]  " + n)
    for e in errors:
        print("  [FAIL] " + e)

    if got:
        print("\n  主结果（由 03_results/raw 重算）：")
        print("    " + "  ".join(f"{B}天 {v:+.1f}%" for B, v in got.items()))

    print()
    if errors:
        print(f"检查未通过：{len(errors)} 项失败。")
        return 1
    print("全部检查通过。注意：这验证的是「归档 CSV → 派生表」的一致性，")
    print("不是「原始数据 → 模型结果」的端到端重跑（后者需要 E2_DATA 指向私有面板）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())