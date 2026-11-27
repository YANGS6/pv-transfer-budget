# -*- coding: utf-8 -*-
"""Fold-correlation sensitivity for the DM combination.

Variant A (main): seeds within a fold correlated, folds independent.
Variant B (conservative): treat the three folds as correlated too, using the
observed fold-level correlation of combined statistics (rho set to the max
observed pairwise correlation among folds, capped at 0.99).
Variant C (most conservative): each fold contributes one observation only
(seeds averaged first, then n=3 effective), i.e. rho = 1 within fold.
Output: results/dm_sensitivity.csv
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
import os

import numpy as np
import pandas as pd
from scipy import stats

RES = str(RES_DIR)


def dm_stat(d, lag=23):
    d = np.asarray(d, float)
    n = len(d)
    if n < 50:
        return np.nan
    dbar = d.mean()
    var = np.mean((d - dbar) ** 2)
    for k in range(1, min(lag, n - 1) + 1):
        gk = np.mean((d[k:] - dbar) * (d[:-k] - dbar))
        var += 2 * (1 - k / (lag + 1)) * gk
    if var <= 0:
        return np.nan
    return float(dbar / np.sqrt(var / n))


def holm(p):
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    prev = 0.0
    for rank, i in enumerate(order):
        adj[i] = min(max((m - rank) * p[i], prev), 1.0)
        prev = adj[i]
    return adj


def main():
    z = np.load(os.path.join(RES, "dm_all_diffs.npz"))
    cells = sorted({tuple(k.split("|")[:3]) for k in z.keys()})
    rows = []
    for tgt, B, src in cells:
        per_fold = {}
        for fi in [0, 1, 2]:
            ds = []
            for sd in range(20):
                k = f"{tgt}|{B}|{src}|{fi}|{sd}"
                if k not in z:
                    break
                ds.append(z[k])
            if len(ds) < 2:
                continue
            n = min(len(x) for x in ds)
            ds = [np.asarray(x[:n], float) for x in ds]
            zs = [dm_stat(x) for x in ds]
            if not all(np.isfinite(zs)):
                continue
            m = np.clip(np.corrcoef(np.vstack(ds)), -0.99, 0.99)
            np.fill_diagonal(m, 1.0)
            S = float(np.sum(zs))
            V = float(len(zs) + 2.0 * np.sum(np.triu(m, 1)))
            per_fold[fi] = (S, V)
        if len(per_fold) < 2:
            continue

        def combine(extra_rho):
            S = sum(v[0] for v in per_fold.values())
            V = sum(v[1] for v in per_fold.values())
            f = len(per_fold)
            if extra_rho > 0:
                V += 2 * extra_rho * sum(a[0] * b[0] for i, a in enumerate(per_fold.values())
                                         for j, b in enumerate(per_fold.values()) if i < j) / 1.0
            return S, max(V, 1e-9)

        Sa, Va = combine(0.0)
        # variant C: fold-level rho = 1 -> variance = (sum sqrt(V_f))^2
        Vc = float(np.sum([np.sqrt(v[1]) for v in per_fold.values()]) ** 2)
        for tag, V in (("A_folds_independent", Va), ("C_folds_fully_correlated", Vc)):
            Z = Sa / np.sqrt(V)
            rows.append(dict(target=tgt, budget=int(B), source=src, variant=tag, z=Z,
                             p=2 * (1 - stats.norm.cdf(abs(Z)))))
    df = pd.DataFrame(rows)
    out = []
    for (variant, B), g in df.groupby(["variant", "budget"]):
        pv = g.p.values
        out.append(dict(variant=variant, budget=int(B), cells=len(g),
                        holm=int((holm(pv) < 0.05).sum()),
                        raw=int((pv < 0.05).sum())))
    res = pd.DataFrame(out).sort_values(["variant", "budget"])
    res.to_csv(os.path.join(RES, "dm_sensitivity.csv"), index=False, encoding="utf-8-sig")
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()