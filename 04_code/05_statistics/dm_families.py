# -*- coding: utf-8 -*-
"""DM 显著性：把「校正族大小」与「折间相关假设」拆成两个独立维度。

原归档里两个数字的口径不同，容易被读成同一件事：
  - dm_brown.py     : 72 个 cell 一起做 Holm（主口径）        -> 18/16/10/6
  - dm_sensitivity  : 每个预算的 18 个 cell 分别做 Holm       -> 18/18/10/8
差别来自族大小，不是折间假设。本脚本把四个组合都算出来：

             族 = 72 cell      族 = 18 cell
  折间独立        A72                A18
  折间完全相关     C72                C18

输入：dm_all_diffs.npz（逐窗口损失差分）
输出：dm_families.csv（逐预算四列 + 逐 cell 明细 dm_families_cells.csv）
"""
import os

import numpy as np
import pandas as pd
from scipy import stats

RES = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/03_results/raw"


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
        for fi in (0, 1, 2):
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
            per_fold[fi] = (float(np.sum(zs)), float(len(zs) + 2 * np.sum(np.triu(m, 1))))
        if len(per_fold) < 2:
            continue
        S = sum(v[0] for v in per_fold.values())
        Va = sum(v[1] for v in per_fold.values())                     # 折间独立
        Vc = float(np.sum([np.sqrt(v[1]) for v in per_fold.values()]) ** 2)  # 折间完全相关
        for tag, V in (("A", Va), ("C", Vc)):
            Z = S / np.sqrt(max(V, 1e-9))
            rows.append(dict(target=tgt, budget=int(B), source=src, variant=tag,
                             z=Z, p=2 * (1 - stats.norm.cdf(abs(Z)))))

    df = pd.DataFrame(rows)

    # 两个族分别做 Holm
    df["p_holm_72"] = np.nan
    for tag in ("A", "C"):
        mask = df.variant == tag
        df.loc[mask, "p_holm_72"] = holm(df.loc[mask, "p"].values)
    df["p_holm_18"] = np.nan
    for tag in ("A", "C"):
        for B, g in df[df.variant == tag].groupby("budget"):
            df.loc[g.index, "p_holm_18"] = holm(g.p.values)

    cells_out = df.copy()
    cells_out.to_csv(os.path.join(RES, "dm_families_cells.csv"), index=False, encoding="utf-8-sig")

    out = []
    for B, g in df.groupby("budget"):
        row = dict(budget=int(B), cells=int((g.variant == "A").sum()))
        for tag in ("A", "C"):
            s = g[g.variant == tag]
            row[f"raw_{tag}"] = int((s.p < 0.05).sum())
            row[f"holm72_{tag}"] = int((s.p_holm_72 < 0.05).sum())
            row[f"holm18_{tag}"] = int((s.p_holm_18 < 0.05).sum())
        out.append(row)
    res = pd.DataFrame(out).sort_values("budget")
    res.to_csv(os.path.join(RES, "dm_families.csv"), index=False, encoding="utf-8-sig")
    print(res.to_string(index=False))
    print("\n列说明：A=折间独立，C=折间完全相关；holm72=72 个 cell 一起校正，holm18=每个预算 18 个分别校正")


if __name__ == "__main__":
    main()