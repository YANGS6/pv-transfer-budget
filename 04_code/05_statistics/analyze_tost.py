# -*- coding: utf-8 -*-
"""Equivalence test (TOST) for the long-budget gains.

For each file and budget: per-site mean gain over sources/folds/seeds,
mean over the 6 sites, t-based 95% CI (df=5), and TOST against a
practical-equivalence margin delta in {1,2,3} percent.
Output: results/tost_long.csv
"""
import os

import numpy as np
import pandas as pd
from scipy import stats

RES = r"E:\project\2026-last\results"
FILES = {"orig": "e2_expand_long.csv", "s2": "e2_expand_s2.csv"}


def gains(path):
    d = pd.read_csv(os.path.join(RES, path), encoding="utf-8-sig")
    b = d[d.source == "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    t = d[d.source != "none"].groupby(["target", "budget"])["nrmse_day"].mean()
    g = ((t - b) / b * 100)
    per_site = g.unstack("budget")
    folds = d.groupby(["target", "budget"])["fold"].nunique()
    return per_site, folds


def main():
    rows = []
    for tag, fn in FILES.items():
        path = os.path.join(RES, fn)
        if not os.path.exists(path):
            print("missing", path)
            continue
        per_site, folds = gains(fn)
        for B in sorted(per_site.columns):
            x = per_site[B].values
            n = len(x)
            m = x.mean()
            se = x.std(ddof=1) / np.sqrt(n)
            df = n - 1
            tcrit = stats.t.ppf(0.975, df)
            lo, hi = m - tcrit * se, m + tcrit * se
            row = dict(dataset=tag, budget=B, n_sites=n, mean=round(m, 2),
                       ci_lo=round(lo, 2), ci_hi=round(hi, 2),
                       folds_3plus=int((folds.xs(B, level="budget") >= 3).sum()))
            for delta in (1, 2, 3):
                # TOST: H0 |mu| >= delta; p = max of the two one-sided tests
                p_lo = 1 - stats.t.cdf((m + delta) / se, df)
                p_hi = stats.t.cdf((m - delta) / se, df)
                row[f"p_tost_{delta}%"] = round(max(p_lo, p_hi), 4)
            rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "tost_long.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
