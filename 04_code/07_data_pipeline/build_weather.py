# -*- coding: utf-8 -*-
"""把 GFS day-ahead 预报（previous_day1）整理成每站小时表。

来源：
- 2026-7-pollution on pv\\01_raw_data\\environment_data\\day_ahead_forecast_v1\\weather_raw
- 2026-7-pollution on pv\\2026-test\\environment_expansion_v3\\weather_raw
输出：data/panel/weather/<site>.csv，列 timestamp, ghi, dir, dif, temp, cloud, rh, wind, precip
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
import io
import json
import os

import pandas as pd

SRC = [
    _os.environ.get("E2_WEATHER_A", str(DATA_DIR / "weather_raw_a")),
    _os.environ.get("E2_WEATHER_B", str(DATA_DIR / "weather_raw_b")),
]
OUT = str(DATA_DIR / "panel" / "weather")

# 场站 → 预报站点（长沙三站共用东方红城区格点；安徽无 day-ahead，暂不映射）
MAP = {
    "gd_zhongshan": "zhongshan_fanda",
    "gd_jiangmen": "jiangmen_hongmei",
    "gd_xiaolan": "zhongshan_xiaolan",
    "sd_jinqiao": "shandong_jinqiao",
    "hn_dongfanghong": "changsha_dongfanghong",
    "hn_lugu": "changsha_dongfanghong",
    "hn_aieryanke": "changsha_dongfanghong",
}

VAR = {
    "shortwave_radiation_previous_day1": "ghi",
    "direct_radiation_previous_day1": "dir",
    "diffuse_radiation_previous_day1": "dif",
    "temperature_2m_previous_day1": "temp",
    "cloud_cover_previous_day1": "cloud",
    "relative_humidity_2m_previous_day1": "rh",
    "wind_speed_10m_previous_day1": "wind",
    "precipitation_previous_day1": "precip",
}


def load_forecast(key):
    frames = []
    for base in SRC:
        for f in sorted(glob.glob(os.path.join(base, f"{key}_*_gfs_global_previous_day1.json"))):
            d = json.load(open(f, encoding="utf-8"))
            h = d["hourly"]
            df = pd.DataFrame({"timestamp": pd.to_datetime(h["time"])})
            for k, v in VAR.items():
                if k in h:
                    df[v] = pd.to_numeric(h[k], errors="coerce")
            frames.append(df)
    if not frames:
        return None
    df = pd.concat(frames, ignore_index=True).drop_duplicates("timestamp").sort_values("timestamp")
    return df


def main():
    os.makedirs(OUT, exist_ok=True)
    for site, key in MAP.items():
        df = load_forecast(key)
        if df is None or df.empty:
            print(f"{site}: no forecast for {key}")
            continue
        df.to_csv(os.path.join(OUT, f"{site}.csv"), index=False, encoding="utf-8-sig")
        print(f"{site} <- {key}: {len(df)} rows {df.timestamp.min()} .. {df.timestamp.max()}")


if __name__ == "__main__":
    main()
