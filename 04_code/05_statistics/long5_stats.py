# -*- coding: utf-8 -*-
"""Long-budget statistics on the 5 stations with 3 folds (Aier excluded)."""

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
import os

import numpy as np
import pandas as pd
from scipy import stats

RES = str(RES_DIR)
SRC = {
    "orig": [("e2_expand_long.csv", 120), ("e2_expand_mid.csv", 150), ("e2_expand_long.csv", 180)],
    "s2": [("e2_expand_s2.csv", 120), ("e2_expand_s2.csv", 180)],
}


def gains_at(fn, B):
    d = pd.read_csv(os.path.join(RES, fn), encoding="utf-8-sig")
    d = d[d.budget == B]
    b = d[d.source == "none"].groupby("target")["nrmse_day"].mean()
    t = d[d.source != "none"].groupby("target")["nrmse_day"].mean()
    return ((t - b) / b * 100)


def tost(x, delta):
    x = np.asarray(x, float)
    m, se, df = x.mean(), x.std(ddof=1) / np.sqrt(len(x)), len(x) - 1
    p_lo = 1 - stats.t.cdf((m + delta) / se, df)
    p_hi = stats.t.cdf((m - delta) / se, df)
    return max(p_lo, p_hi)


def main():
    rows = []
    for ds, items in SRC.items():
        for fn, B in items:
            g = gains_at(fn, B)
            g5 = g.drop("hn_aieryanke", errors="ignore")
            rows.append(dict(dataset=ds, budget=B, n6=len(g), mean6=round(g.mean(), 2),
                             n5=len(g5), mean5=round(g5.mean(), 2),
                             lo5=round(g5.min(), 2), hi5=round(g5.max(), 2),
                             aier=round(g.get("hn_aieryanke", np.nan), 2),
                             p_tost5_2pct=round(tost(g5, 2.0), 4)))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "long5.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
