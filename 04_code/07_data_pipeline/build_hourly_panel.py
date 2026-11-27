# -*- coding: utf-8 -*-
"""把真实场站数据统一成小时面板（只读源数据，输出到 data/panel）。

目标产物
- data/panel/hourly/<site>.csv    每站小时级：timestamp, power_kw, energy_kwh, 以及可用协变量
- data/panel/fleet_hourly_long.csv 全部站点的长表
- data/panel/wukuang_daily.csv     五矿（日级，单独放）
- results/fleet_coverage.csv       每站覆盖/缺测汇总
- results/fleet_missingness.csv    每站逐列非空率/零值率
"""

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
import glob
import os

import numpy as np
import pandas as pd

RAW = _os.environ.get("E2_RAW_POLLUTION", str(DATA_DIR / "raw_original"))
OUT = str(DATA_DIR / "panel")
RES = str(RES_DIR)
os.makedirs(os.path.join(OUT, "hourly"), exist_ok=True)

TIME_CANDS = ["统计时间", "时间", "timestamp", "date_time", "time", "日期", "date"]


def to_num(s):
    if s is None:
        return None
    if isinstance(s, pd.Series):
        return pd.to_numeric(
            s.astype(str).str.replace(",", "", regex=False).str.replace("--", "", regex=False)
            .str.replace("—", "", regex=False).str.replace("￥", "", regex=False).str.strip()
            .replace({"": np.nan, "nan": np.nan, "None": np.nan}),
            errors="coerce",
        )
    return s


def read_csv_any(path, **kw):
    last = None
    for enc in ("utf-8-sig", "gb18030", "gbk"):
        for skip in (0, 1):
            try:
                df = pd.read_csv(path, encoding=enc, low_memory=False, skiprows=skip, **kw)
                if len(df) and len(df.columns) > 1:
                    return df
            except Exception as e:  # noqa: BLE001
                last = e
    raise last


def find_col(df, cands, contains_any=None):
    for c in df.columns:
        sc = str(c).strip()
        if sc in cands:
            return c
    if contains_any:
        for c in df.columns:
            if any(k.lower() in str(c).lower() for k in contains_any):
                return c
    return None


def prep_ts(s):
    return pd.to_datetime(s, errors="coerce")


# ---------------- per-source loaders ----------------

def load_gd_fleet(paths, cap=None):
    frames = []
    for f in paths:
        raw = read_csv_any(f)
        tc = find_col(raw, TIME_CANDS, ["时间", "timestamp", "time"])
        pc = find_col(raw, ["实时功率(kW)", "real_time_power_kw"], ["实时功率", "real_time_power"])
        if tc is None or pc is None:
            continue
        frames.append(pd.DataFrame({"ts": prep_ts(raw[tc]), "p": to_num(raw[pc])}))
    df = pd.concat(frames, ignore_index=True).dropna(subset=["ts"]).sort_values("ts")
    df = df.drop_duplicates("ts", keep="last")
    return df.set_index("ts")[["p"]]


def load_ah(paths):
    frames = []
    for f in paths:
        raw = read_csv_any(f)
        tc = find_col(raw, TIME_CANDS)
        if tc is None:
            continue
        inv_cols = [c for c in raw.columns if c != tc and "逆变器" in str(c)]
        if not inv_cols:
            inv_cols = [c for c in raw.columns if c != tc]
        d = raw[[tc] + inv_cols].copy()
        d["ts"] = prep_ts(d[tc])
        for c in inv_cols:
            d[c] = to_num(d[c])
        d = d.drop(columns=[tc]).dropna(subset=["ts"]).sort_values("ts")
        # 00:00 行是"前一日累计"，直接剔除；日内逐小时差分
        d = d[d["ts"].dt.hour != 0].copy()
        d["day"] = d["ts"].dt.normalize()
        gap = d["ts"].diff().dt.total_seconds().div(3600)
        for c in inv_cols:
            d[c] = d.groupby("day")[c].diff().where(gap == 1.0, np.nan).clip(lower=0)
        # 逐逆变器尖峰剔除：超过自身正增量 99.5 分位的 1.5 倍 → 不可信
        for c in inv_cols:
            pos = d.loc[d[c] > 0, c]
            if len(pos) > 100:
                cap = 1.5 * pos.quantile(0.995)
                d[c] = d[c].where(d[c] <= cap, np.nan)
        # 标记"晚到更新"日：累计曲线白天平坦、单小时吃掉 35% 以上日电量（物理上不可能）
        late_days = set()
        for day, g in d.groupby("day"):
            s = g[inv_cols].sum(axis=1)
            if s.notna().any() and s.max() > 0 and s.max() > 0.35 * s.sum():
                late_days.add(day)
        d.loc[d["day"].isin(late_days), inv_cols] = np.nan
        d["flag_late_update"] = d["day"].isin(late_days).astype(int)
        frames.append(d)
    df = pd.concat(frames, ignore_index=True).sort_values("ts")
    inv_cols = [c for c in df.columns if c not in ("ts", "day", "flag_late_update")]
    out = df.groupby("ts")[inv_cols].sum(min_count=1)
    out["p"] = out.sum(axis=1, min_count=1)
    out["n_inv_active"] = (out[inv_cols].notna() & (out[inv_cols] > 0)).sum(axis=1)
    out["flag_late_update"] = df.groupby("ts")["flag_late_update"].max()
    return out[["p", "n_inv_active", "flag_late_update"]]


def load_sd(paths):
    frames = []
    for f in paths:
        raw = read_csv_any(f)
        tc = find_col(raw, TIME_CANDS)
        pc = find_col(raw, ["pv_generation_kwh"], ["pv_generation", "发电量"])
        if tc is None or pc is None:
            continue
        frames.append(pd.DataFrame({"ts": prep_ts(raw[tc]), "p": to_num(raw[pc])}))
    df = pd.concat(frames, ignore_index=True).dropna(subset=["ts"]).sort_values("ts")
    return df.drop_duplicates("ts", keep="last").set_index("ts")[["p"]]


def load_fusion(paths):
    frames = []
    for f in paths:
        raw = read_csv_any(f)
        tc = find_col(raw, TIME_CANDS)
        pc = find_col(raw, ["PV发电量(度)"], ["pv发电量", "PV发电量"])
        if tc is None or pc is None:
            continue
        extra = {}
        for name, keys in [("ghi_kwh_m2", ["总辐照量"]), ("temp_c", ["平均温度"]), ("irr_kwh_inv", ["逆变器发电量"])]:
            c = find_col(raw, [], keys)
            if c is not None:
                extra[name] = to_num(raw[c])
        d = pd.DataFrame({"ts": prep_ts(raw[tc]), "p": to_num(raw[pc]), **extra})
        frames.append(d)
    df = pd.concat(frames, ignore_index=True).dropna(subset=["ts"]).sort_values("ts")
    # 重叠文件：先剔除重复时间戳
    df = df.drop_duplicates("ts", keep="last")
    df = df.groupby("ts").max(numeric_only=False).reset_index()
    return df.set_index("ts")


def load_jx():
    m = pd.read_csv(os.path.join(RAW, "江西", "横溪", "hengxi_2019_hourly_measured.csv"), encoding="utf-8-sig")
    o = pd.read_csv(os.path.join(RAW, "江西", "横溪", "hengxi_2019_hourly_openmeteo.csv"), encoding="utf-8-sig")
    m["ts"] = prep_ts(m["time"])
    o["ts"] = prep_ts(o["time"])
    m = m.rename(columns={"meas": "p", "ghi": "ghi", "dni": "dni", "diff": "dhi"})
    keep = ["ts", "p", "ghi", "dni", "dhi"]
    df = m[keep].merge(o.drop(columns=["time"]), on="ts", how="left")
    return df.dropna(subset=["ts"]).drop_duplicates("ts").sort_values("ts").set_index("ts")


SITES = [
    dict(id="gd_zhongshan", prov="广东", plant="中山—泛达智能", cap=167.0, kind="gd15",
         glob=os.path.join(RAW, "广东", "中山—泛达智能", "**", "*.csv")),
    dict(id="gd_jiangmen", prov="广东", plant="江门—宏美", cap=2963.4, kind="gd15",
         glob=os.path.join(RAW, "广东", "江门—宏美", "**", "*.csv")),
    dict(id="gd_xiaolan", prov="广东", plant="小榄", cap=50.0, kind="gd15",
         glob=os.path.join(RAW, "广东", "小榄", "*.csv")),
    dict(id="ah_tongfeng_1", prov="安徽", plant="铜峰电子1期", cap=4003.45, kind="ah",
         glob=os.path.join(RAW, "安徽", "铜峰电子", "1期", "**", "*.csv")),
    dict(id="ah_tongfeng_2", prov="安徽", plant="铜峰电子2期", cap=7000.02, kind="ah",
         glob=os.path.join(RAW, "安徽", "铜峰电子", "2期", "**", "*.csv")),
    dict(id="sd_jinqiao", prov="山东", plant="山东金桥", cap=1840.0, kind="sd",
         glob=os.path.join(RAW, "山东", "**", "*.csv")),
    dict(id="hn_lugu", prov="湖南", plant="麓谷", cap=1009.8, kind="fusion",
         glob=os.path.join(RAW, "湖南", "麓谷", "*小时级*合并*.csv")),
    dict(id="hn_dongfanghong", prov="湖南", plant="长沙东方红", cap=124.2, kind="fusion",
         glob=os.path.join(RAW, "湖南", "长沙东方红", "*小时级*.csv")),
    dict(id="hn_aieryanke", prov="湖南", plant="爱尔眼科", cap=77.76, kind="fusion",
         glob=os.path.join(RAW, "湖南", "爱尔眼科", "*小时级*.csv")),
    dict(id="jx_hengxi", prov="江西", plant="横溪", cap=None, kind="jx", glob=None),
]


def main():
    coverage, missing, longs = [], [], []
    for s in SITES:
        if s["kind"] == "jx":
            df = load_jx()
        elif s["kind"] == "gd15":
            files = sorted(glob.glob(s["glob"], recursive=True))
            df = load_gd_fleet(files)
        elif s["kind"] == "ah":
            df = load_ah(sorted(glob.glob(s["glob"], recursive=True)))
        elif s["kind"] == "sd":
            df = load_sd(sorted(glob.glob(s["glob"], recursive=True)))
        elif s["kind"] == "fusion":
            df = load_fusion(sorted(glob.glob(s["glob"], recursive=True)))
        else:
            raise ValueError(s["kind"])

        # 统一到小时：取每小时均值（对 15min 站即小时平均功率）
        num = df.select_dtypes(include=[np.number]).columns
        hourly = df[num].resample("h").mean()
        hourly["p"] = hourly["p"].where(hourly["p"].notna())
        hourly = hourly.rename(columns={"p": "power_kw"})
        if s["cap"]:
            hourly["capacity_kwp"] = s["cap"]
            hourly["pu"] = hourly["power_kw"] / s["cap"]
        hourly.index.name = "timestamp"
        hourly.to_csv(os.path.join(OUT, "hourly", f"{s['id']}.csv"), encoding="utf-8-sig")

        # 逐列缺失（原始 df，未重采样）
        for c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce")
            missing.append({
                "site": s["id"], "province": s["prov"], "plant": s["plant"], "column": c,
                "n": int(len(v)), "nonnull_pct": round(float(v.notna().mean() * 100), 2),
                "zero_pct": round(float((v == 0).mean() * 100), 2) if v.notna().any() else None,
            })

        # 覆盖
        if len(hourly):
            idx = pd.date_range(hourly.index.min().floor("h"), hourly.index.max().floor("h"), freq="h")
            observed = hourly["power_kw"].notna().sum()
            daytime = hourly[(hourly.index.hour >= 7) & (hourly.index.hour <= 18)]["power_kw"]
            coverage.append({
                "site": s["id"], "province": s["prov"], "plant": s["plant"],
                "t_min": str(hourly.index.min()), "t_max": str(hourly.index.max()),
                "hours_expected": len(idx), "hours_present": int(hourly.shape[0]),
                "hours_power_nonnull": int(observed),
                "coverage_pct": round(observed / len(idx) * 100, 2),
                "power_nonnull_pct": round(float(hourly["power_kw"].notna().mean() * 100), 2),
                "daytime_nonnull_pct": round(float(daytime.notna().mean() * 100), 2),
                "capacity_kwp": s["cap"],
            })
            l = hourly.reset_index()
            l["site"] = s["id"]; l["province"] = s["prov"]; l["plant"] = s["plant"]
            longs.append(l)
        print(f"{s['id']}: rows={len(hourly)} {hourly.index.min()} .. {hourly.index.max()}")

    cov = pd.DataFrame(coverage)
    cov.to_csv(os.path.join(RES, "fleet_coverage.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(missing).to_csv(os.path.join(RES, "fleet_missingness.csv"), index=False, encoding="utf-8-sig")

    long = pd.concat(longs, ignore_index=True)
    long = long[["site", "province", "plant", "timestamp", "power_kw"] +
                [c for c in long.columns if c not in ("site", "province", "plant", "timestamp", "power_kw")]]
    long.to_csv(os.path.join(OUT, "fleet_hourly_long.csv"), index=False, encoding="utf-8-sig")
    print("\ncoverage:\n", cov.to_string(index=False))
    print("\nwritten:", OUT)


if __name__ == "__main__":
    main()
