# -*- coding: utf-8 -*-
"""DM tests without test-based source selection (all 3 sources; GPU).

- scratch epochs come from the validation-selected map (e2_expand_val_nrmse.csv)
- transfer: 8 epochs, each of the 3 sources tested separately (no "best source")
- cell summary uses the median per-run p; Holm is applied across 72
  (target x budget x source) cells and labelled exploratory
Output: results/dm_all.csv, results/dm_all_summary.csv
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
import argparse
import os
import sys

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

sys.path.insert(0, str(CODE_DIR / "01_core"))
from e2_transfer import FOLDS, GRU, load_site  # noqa: E402

RES = str(RES_DIR)
TARGETS = ["gd_zhongshan", "gd_xiaolan", "hn_dongfanghong", "hn_aieryanke",
           "ah_tongfeng_1", "ah_tongfeng_2"]
SOURCES = ["sd_jinqiao", "gd_jiangmen", "hn_lugu"]
BUDGETS = [7, 14, 30, 90]
EP_PRE, EP_FT = 10, 8
PURGE = pd.Timedelta(hours=24)


def dm_stat(d, lag=23):
    d = np.asarray(d, float)
    n = len(d)
    if n < 50:
        return np.nan, np.nan
    dbar = d.mean()
    var = np.mean((d - dbar) ** 2)
    for k in range(1, min(lag, n - 1) + 1):
        gk = np.mean((d[k:] - dbar) * (d[:-k] - dbar))
        var += 2 * (1 - k / (lag + 1)) * gk
    if var <= 0:
        return np.nan, np.nan
    stat = dbar / np.sqrt(var / n)
    from math import erf, sqrt
    return float(stat), float(1 - erf(abs(stat) / sqrt(2)))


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


def fit(model, X, Y, epochs, lr, seed, dev):
    torch.manual_seed(seed); np.random.seed(seed)
    model = model.to(dev)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    lossf = nn.MSELoss()
    Xt = torch.tensor(X).to(dev); Yt = torch.tensor(Y).to(dev)
    for _ in range(epochs):
        perm = torch.randperm(len(Xt), device=dev)
        model.train()
        for b in range(0, len(Xt), 128):
            i = perm[b:b + 128]
            opt.zero_grad(); lossf(model(Xt[i]), Yt[i]).backward(); opt.step()
    return model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--seeds", type=int, default=2)
    a = ap.parse_args()
    dev = torch.device(a.device if torch.cuda.is_available() else "cpu")
    print("device:", dev, flush=True)

    exp = pd.read_csv(os.path.join(RES, "e2_expand_val_nrmse.csv"), encoding="utf-8-sig")
    ep_map = exp[exp.source == "none"].set_index(["target", "budget", "fold", "seed"])["epoch"]

    rows = []
    store = {}
    for fi in [0, 1, 2]:
        t0, t1 = pd.Timestamp(FOLDS[fi][0]), pd.Timestamp(FOLDS[fi][1])
        for seed in range(a.seeds):
            pre = {}
            for src in SOURCES:
                sd = load_site(src, t0)
                m = sd["times"] < t0 - pd.Timedelta(days=1)
                pre[src] = fit(GRU(), sd["X"][m], sd["Y"][m], EP_PRE, 2e-3, seed, dev).state_dict()
            for tgt in TARGETS:
                td = load_site(tgt, t0)
                te = (td["times"] >= t0) & (td["times"] <= t1)
                if te.sum() < 200:
                    continue
                Yte = td["Y"][te]; H2 = td["hours2d"][te]
                Xte = torch.tensor(td["X"][te]).to(dev)
                mask = (H2 >= 7) & (H2 <= 18)
                for B in BUDGETS:
                    trn = (td["times"] >= t0 - pd.Timedelta(days=B)) & (td["times"] < t0 - PURGE)
                    if trn.sum() < 50:
                        continue
                    ep0 = int(ep_map.loc[(tgt, B, fi, seed)]) if (tgt, B, fi, seed) in ep_map.index else 32
                    m0 = fit(GRU(), td["X"][trn], td["Y"][trn], ep0, 2e-3, seed, dev)
                    m0.eval()
                    with torch.no_grad():
                        p0 = m0(Xte).cpu().numpy()
                    e0 = (((p0 - Yte) ** 2) * mask).sum(1) / mask.sum(1)
                    for src in SOURCES:
                        m1 = GRU().to(dev); m1.load_state_dict(pre[src])
                        m1 = fit(m1, td["X"][trn], td["Y"][trn], EP_FT, 5e-4, seed, dev)
                        m1.eval()
                        with torch.no_grad():
                            p1 = m1(Xte).cpu().numpy()
                        e1 = (((p1 - Yte) ** 2) * mask).sum(1) / mask.sum(1)
                        store[f"{tgt}|{B}|{src}|{fi}|{seed}"] = (e0 - e1).astype("float32")
                        stat, p = dm_stat(e0 - e1)
                        rows.append(dict(target=tgt, budget=B, source=src, fold=fi, seed=seed,
                                         dm=stat, p=p))
                print(f"[f{fi} s{seed} {tgt}] done", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "dm_all.csv"), index=False, encoding="utf-8-sig")
    np.savez_compressed(os.path.join(RES, "dm_all_diffs.npz"), **store)

    s = df.groupby(["target", "budget", "source"]).agg(
        dm_med=("dm", "median"), p_med=("p", "median"),
        frac_sig=("p", lambda x: float((x < 0.05).mean())), n=("p", "count")).reset_index()
    s["p_holm"] = holm(s["p_med"].values)
    s["sig_holm"] = s["p_holm"] < 0.05
    s.to_csv(os.path.join(RES, "dm_all_summary.csv"), index=False, encoding="utf-8-sig")
    print(s.groupby("budget")[["frac_sig", "sig_holm"]].mean().round(3).to_string())
    print("cells with median p<0.05:", int((s.p_med < 0.05).sum()), "/", len(s))
    print("cells surviving Holm:", int(s.sig_holm.sum()), "/", len(s))


if __name__ == "__main__":
    main()
