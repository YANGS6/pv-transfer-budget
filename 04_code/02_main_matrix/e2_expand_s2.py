# -*- coding: utf-8 -*-
"""Validation-based epoch selection (fixes test-set selection bias).

For each (target, budget, fold, seed):
  - split the budget window into train / val, purged by 24 h at both boundaries
  - sweep scratch epochs {8,16,32,64} on the validation segment
  - retrain the scratch model on the full budget with the chosen epoch
  - fine-tune the transfer arm for 8 epochs (already converged)
  - evaluate both on the test fold with per-step daylight nRMSE
Output: results/e2_expand_s2.csv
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
from e2_transfer import GRU, load_site

FOLDS = [("2026-01-15", "2026-02-23"), ("2026-04-15", "2026-05-24"), ("2026-07-01", "2026-08-09")]  # noqa: E402

RES = str(RES_DIR)
TARGETS = ["gd_zhongshan", "gd_xiaolan", "hn_dongfanghong", "hn_aieryanke",
           "ah_tongfeng_1", "ah_tongfeng_2"]
SOURCES = {"none": None, "sd_jinqiao": "sd_jinqiao", "gd_jiangmen": "gd_jiangmen", "hn_lugu": "hn_lugu"}
BUDGETS = [120, 180]
EP_GRID = [8, 16, 32, 64]
EP_PRE, EP_FT = 10, 8
PURGE = pd.Timedelta(hours=24)


def val_days(B):
    return 14 if B <= 120 else 21


def metrics2d(y, p, h2d):
    m = (h2d >= 7) & (h2d <= 18)
    e = (p - y)[m]
    if e.size == 0:
        return np.nan
    pos = y[m]
    pos = pos[pos > 1e-6]
    if pos.size == 0:
        return np.nan
    return float(np.sqrt(np.mean(e ** 2)) / pos.mean())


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


def nrmse2d_of(model, X, Y, h2d, dev):
    model.eval()
    with torch.no_grad():
        p = model(torch.tensor(X).to(dev)).cpu().numpy()
    m = (h2d >= 7) & (h2d <= 18)
    e = (p - Y)[m]
    pos = Y[m]; pos = pos[pos > 1e-6]
    return float(np.sqrt(np.mean(e ** 2)) / pos.mean()) if pos.size else np.inf


def mse_of(model, X, Y, dev):
    model.eval()
    with torch.no_grad():
        p = model(torch.tensor(X).to(dev)).cpu().numpy()
    return float(np.mean((p - Y) ** 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    dev = torch.device(a.device if torch.cuda.is_available() else "cpu")
    print("device:", dev, flush=True)

    rows = []
    for fi in [0, 1, 2]:
        t0, t1 = pd.Timestamp(FOLDS[fi][0]), pd.Timestamp(FOLDS[fi][1])
        for seed in range(a.seeds):
            pre = {}
            for src in SOURCES:
                if src == "none":
                    continue
                sd = load_site(SOURCES[src], t0)
                m = sd["times"] < t0 - pd.Timedelta(days=1)
                torch.manual_seed(seed)
                pre[src] = fit(GRU(), sd["X"][m], sd["Y"][m], EP_PRE, 2e-3, seed, dev).state_dict()
            for tgt in TARGETS:
                td = load_site(tgt, t0)
                te = (td["times"] >= t0) & (td["times"] <= t1)
                if te.sum() < 200:
                    continue
                Xte = torch.tensor(td["X"][te]).to(dev)
                H2 = td["hours2d"][te]
                for B in BUDGETS:
                    full = (td["times"] >= t0 - pd.Timedelta(days=B)) & (td["times"] < t0 - PURGE)
                    vs = t0 - pd.Timedelta(days=val_days(B))
                    trn = (td["times"] >= t0 - pd.Timedelta(days=B)) & (td["times"] < vs - PURGE)
                    val = (td["times"] >= vs) & (td["times"] < t0 - PURGE)
                    if trn.sum() < 40 or val.sum() < 20:
                        continue
                    need = t0 - pd.Timedelta(days=B)
                    if need < td["times"].min() + pd.Timedelta(days=1):
                        continue
                    hv = np.stack([(td["times"][val] + pd.Timedelta(hours=k)).hour for k in range(24)], axis=1)
                    best_ep, best_v = None, np.inf
                    for ep in EP_GRID:
                        m = fit(GRU(), td["X"][trn], td["Y"][trn], ep, 2e-3, seed, dev)
                        v = nrmse2d_of(m, td["X"][val], td["Y"][val], hv, dev)
                        if v < best_v:
                            best_ep, best_v = ep, v
                    m0 = fit(GRU(), td["X"][full], td["Y"][full], best_ep, 2e-3, seed, dev)
                    m0.eval()
                    with torch.no_grad():
                        p0 = m0(Xte).cpu().numpy()
                    rows.append(dict(target=tgt, source="none", budget=B, fold=fi, seed=seed,
                                     epoch=best_ep, nrmse_day=metrics2d(td["Y"][te], p0, H2)))
                    for src in [s for s in SOURCES if s != "none"]:
                        m1 = GRU().to(dev); m1.load_state_dict(pre[src])
                        m1 = fit(m1, td["X"][full], td["Y"][full], EP_FT, 5e-4, seed, dev)
                        m1.eval()
                        with torch.no_grad():
                            p1 = m1(Xte).cpu().numpy()
                        rows.append(dict(target=tgt, source=src, budget=B, fold=fi, seed=seed,
                                         epoch=EP_FT, nrmse_day=metrics2d(td["Y"][te], p1, H2)))
                print(f"[f{fi} s{seed} {tgt}] done", flush=True)
                pd.DataFrame(rows).to_csv(os.path.join(RES, "e2_expand_s2.csv"),
                                          index=False, encoding="utf-8-sig")
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "e2_expand_s2.csv"), index=False, encoding="utf-8-sig")
    print("rows=", len(df))


if __name__ == "__main__":
    main()
