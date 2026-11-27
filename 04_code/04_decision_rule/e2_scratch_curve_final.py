# -*- coding: utf-8 -*-
"""Seed-fixed scratch epoch curves for the decision rule (GRU, 8 budgets)."""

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
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
EPOCHS = [8, 16, 32, 64]
PURGE = pd.Timedelta(hours=24)


def nrmse2d(y, p, h2d):
    m = (h2d >= 7) & (h2d <= 18)
    e = (p - y)[m]
    pos = y[m]; pos = pos[pos > 1e-6]
    return float(np.sqrt(np.mean(e ** 2)) / pos.mean()) if pos.size else np.nan


def fit(X, Y, epochs, lr, seed, dev):
    torch.manual_seed(seed); np.random.seed(seed)
    model = GRU().to(dev)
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

    rows = []
    for fi in [0, 1, 2]:
        t0, t1 = pd.Timestamp(FOLDS[fi][0]), pd.Timestamp(FOLDS[fi][1])
        for seed in range(a.seeds):
            for tgt in TARGETS:
                td = load_site(tgt, t0)
                te = (td["times"] >= t0) & (td["times"] <= t1)
                if te.sum() < 200:
                    continue
                Xte = torch.tensor(td["X"][te]).to(dev)
                H2 = td["hours2d"][te]
                for B in BUDGETS:
                    need = t0 - pd.Timedelta(days=B)
                    if need < td["times"].min() + pd.Timedelta(days=1):
                        continue
                    trn = (td["times"] >= need) & (td["times"] < t0 - PURGE)
                    if trn.sum() < 40:
                        continue
                    for ep in EPOCHS:
                        m = fit(td["X"][trn], td["Y"][trn], ep, 2e-3, seed, dev)
                        m.eval()
                        with torch.no_grad():
                            p = m(Xte).cpu().numpy()
                        rows.append(dict(target=tgt, budget=B, fold=fi, seed=seed,
                                         epochs=ep, nrmse_day=nrmse2d(td["Y"][te], p, H2)))
                print(f"[f{fi} s{seed} {tgt}] curve done", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "e2_scratch_curve_final.csv"), index=False, encoding="utf-8-sig")
    print("rows=", len(df))


if __name__ == "__main__":
    main()
