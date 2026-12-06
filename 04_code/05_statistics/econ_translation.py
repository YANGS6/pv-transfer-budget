# -*- coding: utf-8 -*-
"""B：把 nRMSE 差值换算成物理量纲与货币量纲。

不引入任何本地电价/考核规则的硬编码：只做两件事——
  (1) 物理量纲：小时 RMSE(kW) = nRMSE × 白昼平均功率；
                日电量偏差 kWh/day = 小时 RMSE × sqrt(12)（逐小时误差独立假设）；
  (2) 货币量纲：对价格参数 p（元/kWh）做区间扫描，输出"若迁移的年数据/运维成本
      低于此值，则在该预算档值得做"。

输出 03_results/table09_economic_translation.csv
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "03_results" / "raw"
PANEL = (Path(os.environ["E2_DATA"]) if os.environ.get("E2_DATA")
         else Path(__file__).resolve().parents[3] / "data") / "panel" / "hourly"

SITES = ["ah_tongfeng_1", "ah_tongfeng_2", "gd_xiaolan",
         "gd_zhongshan", "hn_aieryanke", "hn_dongfanghong"]
CN = {"ah_tongfeng_1": "铜峰一期", "ah_tongfeng_2": "铜峰二期", "gd_xiaolan": "小榄",
      "gd_zhongshan": "中山", "hn_aieryanke": "爱尔眼科", "hn_dongfanghong": "东方红"}
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
DAYLIGHT_H = 12          # 07:00–18:00 共 12 个小时步
# 日电量偏差：若逐小时误差独立，日累计电量的误差标准差 = 小时 RMSE × sqrt(12)
DAY_SCALE = np.sqrt(DAYLIGHT_H)
PRICES = [0.2, 0.3, 0.5, 0.8]   # 元/kWh，参数扫描，不代表任何具体地区的电价


def daylight_power():
    out = {}
    for s in SITES:
        d = pd.read_csv(PANEL / f"{s}.csv", encoding="utf-8-sig", parse_dates=["timestamp"])
        d = d[(d.timestamp.dt.hour >= 7) & (d.timestamp.dt.hour <= 18)]
        out[s] = float(d.power_kw.dropna().mean())
    return out


def main():
    main_df = pd.concat([pd.read_csv(RAW / f, encoding="utf-8-sig")
                         for f in ("e2_expand_val_nrmse.csv", "e2_expand_mid.csv",
                                   "e2_expand_long.csv")], ignore_index=True)
    pday = daylight_power()

    rows = []
    for B in BUDGETS:
        d = main_df[main_df.budget == B]
        tot_s = tot_t = 0.0
        for s in SITES:
            g = d[d.target == s]
            if g.empty:
                continue
            ns = g[g.source == "none"].nrmse_day.mean()
            nt = g[g.source != "none"].nrmse_day.mean()
            if pd.isna(ns) or pd.isna(nt):
                continue
            kw_s = ns * pday[s]      # 从零臂的绝对 RMSE（kW）
            kw_t = nt * pday[s]      # 迁移臂
            kwh_s = kw_s * DAY_SCALE
            kwh_t = kw_t * DAY_SCALE
            tot_s += kwh_s
            tot_t += kwh_t
            rows.append(dict(scale="site", site=s, name=CN[s], budget_days=B,
                             daytime_power_kw=round(pday[s], 1),
                             nrmse_scratch=round(float(ns), 4),
                             nrmse_transfer=round(float(nt), 4),
                             rmse_kw_scratch=round(float(kw_s), 1),
                             rmse_kw_transfer=round(float(kw_t), 1),
                             kwh_day_scratch=round(kwh_s, 1),
                             kwh_day_transfer=round(kwh_t, 1),
                             kwh_day_saved=round(kwh_s - kwh_t, 1)))
        rows.append(dict(scale="fleet", site="ALL", name="六站合计", budget_days=B,
                         daytime_power_kw=round(sum(pday[s] for s in SITES), 1),
                         nrmse_scratch=np.nan, nrmse_transfer=np.nan,
                         rmse_kw_scratch=np.nan, rmse_kw_transfer=np.nan,
                         kwh_day_scratch=round(tot_s, 1),
                         kwh_day_transfer=round(tot_t, 1),
                         kwh_day_saved=round(tot_s - tot_t, 1)))

    df = pd.DataFrame(rows)

    # 年化与货币
    fleet = df[df.scale == "fleet"].copy()
    cap_total = sum(pd.read_csv(PANEL / f"{s}.csv", encoding="utf-8-sig",
                                nrows=1).get("capacity_kwp", pd.Series([np.nan])).iloc[0]
                    for s in SITES)
    fleet["mwh_year_saved"] = (fleet.kwh_day_saved * 365 / 1000).round(1)
    for p in PRICES:
        fleet[f"cny_year_p{p}"] = (fleet.mwh_year_saved * 1000 * p).round(0)
    per100 = (fleet.kwh_day_saved / cap_total * 100)
    fleet["kwh_day_saved_per100kwp"] = per100.round(2)
    fleet["cap_total_kwp"] = round(cap_total, 1)

    money = [c for c in fleet.columns
             if c.startswith(("mwh_year", "cny_year", "kwh_day_saved_per100", "cap_total"))]
    out = df.merge(fleet[["budget_days"] + money], on="budget_days", how="left")
    out.to_csv(ROOT / "03_results" / "table09_economic_translation.csv",
               index=False, encoding="utf-8-sig")

    print("六站铭牌合计：", round(cap_total, 1), "kWp")
    print()
    show = fleet[["budget_days", "kwh_day_saved", "mwh_year_saved",
                  "cny_year_p0.5", "kwh_day_saved_per100kwp"]]
    print(show.to_string(index=False))

    print("\n按价格参数（元/kWh）的年可避免偏差电量价值（元/年，六站合计）：")
    cols = [c for c in fleet.columns if c.startswith("cny_year_p")]
    print(fleet[["budget_days"] + cols].to_string(index=False))

    meta = dict(cap_total_kwp=round(cap_total, 1),
                daylight_power={s: round(pday[s], 1) for s in SITES},
                daylights_hours=DAYLIGHT_H, prices=PRICES)
    print("\nMETA", json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()