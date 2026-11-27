# -*- coding: utf-8 -*-
"""Dependence-robust cell-level DM combination (within-fold correlation), then Holm.

Runs within a fold share test windows (two seeds), so their DM statistics are
correlated; folds use disjoint test periods and are treated as independent.
For each cell: Z = sum_f (z_s0 + z_s1) / sqrt(sum_f (2 + 2 rho_f)),
where rho_f is the Pearson correlation of the two seeds' per-window loss
differentials. Holm is applied across the 72 cells.

Output: results/dm_brown_summary.csv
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
        val = max((m - rank) * p[i], prev)
        adj[i] = min(val, 1.0)
        prev = adj[i]
    return adj


def main():
    z = np.load(os.path.join(RES, "dm_all_diffs.npz"))
    keys = list(z.keys())
    cells = sorted({tuple(k.split("|")[:3]) for k in keys})
    rows = []
    for tgt, B, src in cells:
        S, V, rhos = 0.0, 0.0, []
        ok = True
        nfold = 0
        for fi in [0, 1, 2]:
            zs, ds = [], []
            for sd in range(20):
                k = f"{tgt}|{B}|{src}|{fi}|{sd}"
                if k not in z:
                    break
                d = z[k]
                zz = dm_stat(d)
                if not np.isfinite(zz):
                    ok = False
                    break
                zs.append(zz)
                ds.append(d)
            if len(zs) < 2:
                continue
            n = min(len(x) for x in ds)
            ds = [x[:n] for x in ds]
            zs = [dm_stat(x) for x in ds]
            if not all(np.isfinite(zs)):
                ok = False
                break
            m = np.corrcoef(np.vstack(ds))
            m = np.clip(m, -0.99, 0.99)
            np.fill_diagonal(m, 1.0)
            S += float(np.sum(zs))
            V += float(len(zs) + 2.0 * np.sum(np.triu(m, 1)))
            rhos.extend(m[np.triu_indices(len(zs), 1)].tolist())
            nfold += 1
        if not ok or V <= 0 or nfold == 0:
            continue
        Z = S / np.sqrt(V)
        p = 2 * (1 - stats.norm.cdf(abs(Z)))
        rows.append(dict(target=tgt, budget=int(B), source=src, z_comb=Z, p_comb=p,
                         rho_mean=float(np.mean(rhos)), n_fold=nfold, n_seed=int(len(zs))))
    df = pd.DataFrame(rows)
    df["p_holm"] = holm(df["p_comb"].values)
    df["sig_holm"] = df["p_holm"] < 0.05
    df.to_csv(os.path.join(RES, "dm_brown_summary.csv"), index=False, encoding="utf-8-sig")

    print("cells:", len(df))
    for B in sorted(df.budget.unique()):
        s = df[df.budget == B]
        print(f"{B:>3}d: p_comb<0.05 {int((s.p_comb<0.05).sum())}/{len(s)}, "
              f"Holm {int(s.sig_holm.sum())}/{len(s)}, median rho={s.rho_mean.median():.2f}")
    print(df.groupby("budget")[["z_comb", "p_comb"]].median().round(3).to_string())


if __name__ == "__main__":
    main()
