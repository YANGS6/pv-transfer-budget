# -*- coding: utf-8 -*-
"""竞赛 8 站（2019-2020, 30 min）上的 E2 复刻：迁移值多少、源站是否仍无关。

- 30 min 粒度：SEQ=48（24h）→ PRED=48（24h）
- 只用电功率（不带现场辐照，避免未来信息泄漏）
- 目标 c1/c2/c5，源 c3/c4/c6 + none；预算 7/30/90 天；折 2019-12、2020-03
输出 results/e2_competition.csv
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

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

PANEL = str(DATA_DIR / "panel" / "competition")
RES = str(RES_DIR)
SEQ, PRED = 48, 48
NIGHT = set(list(range(0, 6)) + list(range(19, 24)))
FOLDS = [("2019-12-01", "2020-01-09"), ("2020-03-15", "2020-04-23")]
TARGETS = ["c1", "c2", "c5"]
SOURCES = {"none": None, "c3": "c3", "c4": "c4", "c6": "c6"}


def load_site(site, t_end):
    df = pd.read_csv(os.path.join(PANEL, f"{site}.csv"), encoding="utf-8-sig",
                     parse_dates=["timestamp"]).set_index("timestamp").sort_index()
    p = df["power_mw"].astype(float)
    scale = float(df["capacity_mw"].iloc[0])
    y = p.values.astype(np.float32)
    idx = p.index
    h = idx.hour.values + idx.minute.values / 60.0
    dow = idx.dayofweek.values
    F = np.column_stack([np.clip(y / scale, 0, 1.2),
                         np.sin(2 * np.pi * h / 24), np.cos(2 * np.pi * h / 24),
                         np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)]).astype(np.float32)
    F = np.nan_to_num(F, nan=0.0)
    n = len(y)
    keep = np.array([t for t in range(SEQ, n - PRED) if not np.isnan(y[t + 1:t + 1 + PRED]).any()])
    if len(keep) == 0:
        return None
    X = np.stack([F[t - SEQ + 1:t + 1] for t in keep])
    Y = np.stack([np.clip(y[t + 1:t + 1 + PRED] / scale, 0, 1.2) for t in keep])
    times = idx[keep + 1]
    h2 = np.stack([(times + pd.Timedelta(minutes=30 * k)).hour for k in range(PRED)], axis=1)
    return dict(X=X, Y=Y, times=times, hours=times.hour.values, hours2d=h2)


class GRU(nn.Module):
    def __init__(self, nf=5, hidden=64):
        super().__init__()
        self.gru = nn.GRU(nf, hidden, batch_first=True)
        self.head = nn.Linear(hidden, PRED)

    def forward(self, x):
        _, h = self.gru(x)
        return self.head(h[-1])


def metrics(y, p, hours):
    m = (hours >= 7) & (hours <= 18)
    e = (p - y)[m]
    if e.size == 0:
        return np.nan
    mse = float(np.mean(e ** 2))
    den = float(np.mean(y[m][y[m] > 1e-6])) if np.any(y[m] > 1e-6) else np.nan
    return float(np.sqrt(mse) / den) if den and np.isfinite(den) else np.nan


def train(model, d, mask, epochs, lr, seed):
    torch.manual_seed(seed); np.random.seed(seed)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    lossf = nn.MSELoss()
    Xt, Yt = torch.tensor(d["X"][mask]), torch.tensor(d["Y"][mask])
    for _ in range(epochs):
        perm = torch.randperm(len(Xt))
        model.train()
        for b in range(0, len(Xt), 128):
            i = perm[b:b + 128]
            opt.zero_grad(); lossf(model(Xt[i]), Yt[i]).backward(); opt.step()
    return model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", nargs="*", default=TARGETS)
    ap.add_argument("--sources", nargs="*", default=list(SOURCES))
    ap.add_argument("--budgets", nargs="*", type=int, default=[7, 30, 90])
    ap.add_argument("--folds", nargs="*", type=int, default=[0, 1])
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--epochs_pre", type=int, default=8)
    ap.add_argument("--epochs_ft", type=int, default=6)
    a = ap.parse_args()
    torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))

    rows = []
    for fi in a.folds:
        t0, t1 = pd.Timestamp(FOLDS[fi][0]), pd.Timestamp(FOLDS[fi][1])
        for seed in range(a.seeds):
            cache = {}
            for src in a.sources:
                if src == "none":
                    continue
                sd = load_site(SOURCES[src], t0)
                m = sd["times"] < t0 - pd.Timedelta(days=1)
                if m.sum() < 500:
                    continue
                model = GRU()
                train(model, sd, m, a.epochs_pre, 2e-3, seed)
                cache[src] = {k: v.clone() for k, v in model.state_dict().items()}
            for tgt in a.targets:
                td = load_site(tgt, t0)
                te = (td["times"] >= t0) & (td["times"] <= t1)
                if te.sum() < 200:
                    continue
                for B in a.budgets:
                    trn = (td["times"] >= t0 - pd.Timedelta(days=B)) & (td["times"] < t0 - pd.Timedelta(hours=24))
                    if trn.sum() < 100:
                        continue
                    for src in a.sources:
                        model = GRU()
                        if src != "none" and src in cache:
                            model.load_state_dict(cache[src])
                            model = train(model, td, trn, a.epochs_ft, 5e-4, seed)
                        else:
                            model = train(model, td, trn, a.epochs_ft, 2e-3, seed)
                        model.eval()
                        with torch.no_grad():
                            p = model(torch.tensor(td["X"][te])).numpy()
                        rows.append(dict(target=tgt, source=src, budget=B, fold=fi, seed=seed,
                                         nrmse_day=metrics(td["Y"][te], p, td["hours2d"][te]),
                                         n_train=int(trn.sum()), n_test=int(te.sum())))
                print(f"[f{fi} s{seed} {tgt}] done", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "e2_competition.csv"), index=False, encoding="utf-8-sig")
    print(f"\nrows={len(df)}")
    if len(df):
        base = df[df.source == "none"].set_index(["target", "budget", "fold", "seed"])["nrmse_day"]
        g = df[df.source != "none"].copy()
        g["delta"] = g.apply(lambda r: (r.nrmse_day - base.loc[(r.target, r.budget, r.fold, r.seed)])
                             / base.loc[(r.target, r.budget, r.fold, r.seed)] * 100, axis=1)
        print(g.groupby(["target", "budget"])["delta"].agg(["mean", "min", "max"]).round(1).to_string())


if __name__ == "__main__":
    main()
