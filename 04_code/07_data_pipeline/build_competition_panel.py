# -*- coding: utf-8 -*-
"""把竞赛 8 站（2019-2020, 15 min）整理成 30 min 建模面板。

输出 data/panel/competition/<site>.csv：timestamp, power_mw, ghi, dni, temp, rh, atm, capacity_mw
site3 的 processed 只有 7 个月，用 raw（18.5 个月）；其余用 processed。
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

RAW = str(DATA_DIR / "raw_original" / "data_original" / "solar_stations")
PROC = str(DATA_DIR / "raw_processed" / "data_processed" / "solar_stations")
OUT = str(DATA_DIR / "panel" / "competition")

# 文件名里的额定容量（MW）
CAP = {1: 50, 2: 130, 3: 30, 4: 130, 5: 110, 6: 35, 7: 30, 8: 30}

COLMAP = {
    "Total solar irradiance (W/m2)": "ghi",
    "Direct normal irradiance (W/m2)": "dni",
    "Global horizontal irradiance (W/m2)": "ghi2",
    "Air temperature  (°C) ": "temp",
    "Atmosphere (hpa)": "atm",
    "Relative humidity (%)": "rh",
    "Power (MW)": "power_mw",
}


def load_site(site):
    base = RAW if site == 3 else PROC
    f = glob.glob(os.path.join(base, f"*site {site} (*.xlsx"))[0]
    df = pd.read_excel(f, engine="openpyxl")
    df = df.rename(columns={k: v for k, v in COLMAP.items() if k in df.columns})
    for c in ["ghi", "dni", "temp", "atm", "rh", "ghi2", "power_mw"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "ghi" not in df.columns and "ghi2" in df.columns:
        df["ghi"] = df["ghi2"]
    df["timestamp"] = pd.to_datetime(df.iloc[:, 0], errors="coerce")
    df = df.dropna(subset=["timestamp"]).set_index("timestamp").sort_index()
    keep = [c for c in ["power_mw", "ghi", "dni", "temp", "rh", "atm"] if c in df.columns]
    df = df[keep]
    # 15 min → 30 min（取整点与半点，均值）
    df = df.resample("30min").mean()
    df["capacity_mw"] = CAP[site]
    return df


def main():
    os.makedirs(OUT, exist_ok=True)
    for site in range(1, 9):
        df = load_site(site)
        path = os.path.join(OUT, f"c{site}.csv")
        df.to_csv(path, encoding="utf-8-sig")
        day = df[(df.index.hour >= 7) & (df.index.hour <= 18)]
        print(f"c{site}: rows={len(df)} {df.index.min()} .. {df.index.max()} "
              f"cap={CAP[site]}MW power_nonnull={df.power_mw.notna().mean()*100:.1f}% "
              f"daytime={day.power_mw.notna().mean()*100:.1f}% ghi={'ghi' in df}")


if __name__ == "__main__":
    main()
