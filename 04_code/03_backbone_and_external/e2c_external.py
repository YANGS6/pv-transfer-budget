# -*- coding: utf-8 -*-
"""External-benchmark replication on the 8 public competition stations.

Unified protocol with the main matrix:
  - 24 h purge at every split boundary
  - scratch epochs {8,16,32,64} chosen on an in-budget validation segment
    (2 / 6 / 10 / 14 / 21 days for 7 / 30 / 60 / 90-150 / 180)
  - per-step daylight nRMSE (local hour 07-18), 30-min resolution
  - transfer = 10 pretrain epochs + 8 fine-tune epochs
  - budgets 7/14/30/60/90/120/150/180 days
  - leave-one-out over the 8 stations (every station is a target once)
  - 3 rolling folds, 2 seeds
Output: results/e2c_external.csv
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
from e2_competition import GRU, load_site  # noqa: E402

RES = str(RES_DIR)
SITES = [f"c{i}" for i in range(1, 9)]
FOLDS = [("2019-10-01", "2019-11-09"),
         ("2019-12-01", "2020-01-09"),
         ("2020-03-15", "2020-04-23")]
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
VAL_DAYS = {7: 2, 14: 2, 30: 6, 60: 10, 90: 14, 120: 14, 150: 21, 180: 21}
EP_GRID = [8, 16, 32, 64]
EP_PRE, EP_FT = 10, 8
PURGE = pd.Timedelta(hours=24)


def nrmse2d(y, p, h2d):
    m = (h2d >= 7) & (h2d <= 18)
    e = (p - y)[m]
    pos = y[m]
    pos = pos[pos > 1e-6]
    return float(np.sqrt(np.mean(e ** 2)) / pos.mean()) if pos.size else np.inf


def fit(X, Y, epochs, lr, seed, dev, init_state=None):
    torch.manual_seed(seed); np.random.seed(seed)
    model = GRU().to(dev)
    if init_state is not None:
        model.load_state_dict(init_state)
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
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    dev = torch.device(a.device if torch.cuda.is_available() else "cpu")
    print("device:", dev, flush=True)

    sites = SITES[:2] if a.smoke else SITES
    folds = [0] if a.smoke else [0, 1, 2]
    budgets = [7] if a.smoke else BUDGETS
    seeds = 1 if a.smoke else a.seeds

    rows = []
    for fi in folds:
        t0, t1 = pd.Timestamp(FOLDS[fi][0]), pd.Timestamp(FOLDS[fi][1])
        for seed in range(seeds):
            pre = {}
            for src in sites:
                sd = load_site(src, t0)
                if sd is None:
                    continue
                m = sd["times"] < t0 - PURGE
                if m.sum() < 500:
                    continue
                pre[src] = fit(sd["X"][m], sd["Y"][m], EP_PRE, 2e-3, seed, dev).state_dict()
            for tgt in sites:
                td = load_site(tgt, t0)
                if td is None:
                    continue
                te = (td["times"] >= t0) & (td["times"] <= t1)
                if te.sum() < 200:
                    continue
                Xte = torch.tensor(td["X"][te]).to(dev)
                H2 = td["hours2d"][te]
                for B in budgets:
                    need = t0 - pd.Timedelta(days=B)
                    if need < td["times"].min() + pd.Timedelta(days=1):
                        continue
                    full = (td["times"] >= need) & (td["times"] < t0 - PURGE)
                    vs = t0 - pd.Timedelta(days=VAL_DAYS[B])
                    trn = (td["times"] >= need) & (td["times"] < vs - PURGE)
                    val = (td["times"] >= vs) & (td["times"] < t0 - PURGE)
                    if trn.sum() < 100 or val.sum() < 30:
                        continue
                    hv = np.stack([(td["times"][val] + pd.Timedelta(minutes=30 * k)).hour for k in range(48)], axis=1)
                    best_ep, best_v = None, np.inf
                    for ep in EP_GRID:
                        m = fit(td["X"][trn], td["Y"][trn], ep, 2e-3, seed, dev)
                        m.eval()
                        with torch.no_grad():
                            pv = m(torch.tensor(td["X"][val]).to(dev)).cpu().numpy()
                        v = nrmse2d(td["Y"][val], pv, hv)
                        if v < best_v:
                            best_ep, best_v = ep, v
                    m0 = fit(td["X"][full], td["Y"][full], best_ep, 2e-3, seed, dev)
                    m0.eval()
                    with torch.no_grad():
                        p0 = m0(Xte).cpu().numpy()
                    rows.append(dict(target=tgt, source="none", budget=B, fold=fi, seed=seed,
                                     epoch=best_ep, nrmse_day=nrmse2d(td["Y"][te], p0, H2)))
                    for src, st in pre.items():
                        if src == tgt:
                            continue
                        m1 = fit(td["X"][full], td["Y"][full], EP_FT, 5e-4, seed, dev, init_state=st)
                        m1.eval()
                        with torch.no_grad():
                            p1 = m1(Xte).cpu().numpy()
                        rows.append(dict(target=tgt, source=src, budget=B, fold=fi, seed=seed,
                                         epoch=EP_FT, nrmse_day=nrmse2d(td["Y"][te], p1, H2)))
                print(f"[f{fi} s{seed} {tgt}] done", flush=True)
                df_part = pd.DataFrame(rows)
                df_part.to_csv(os.path.join(RES, "e2c_external.csv"), index=False, encoding="utf-8-sig")  # checkpoint

    df = pd.DataFrame(rows)
    out = os.path.join(RES, "e2c_external_smoke.csv" if a.smoke else "e2c_external.csv")
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print("rows=", len(df), "->", out)


if __name__ == "__main__":
    main()