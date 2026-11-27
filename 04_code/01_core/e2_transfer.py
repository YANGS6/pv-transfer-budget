# -*- coding: utf-8 -*-
"""E2：跨站迁移矩阵（源站 × 目标站 × 预算 × 折 × seed）。

协议见 docs/e2_design_20261120.md。
输出 results/e2_transfer.csv
用法：python -u code/e2_transfer.py [--seeds 3] [--budgets 7 30 90] [--folds 0 1 2]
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

PANEL = str(DATA_DIR / "panel" / "hourly")
RES = str(RES_DIR)
SEQ, PRED = 48, 24
NIGHT = set(list(range(0, 6)) + list(range(19, 24)))
CLEAN = os.environ.get("CLEAN_DATA", "0") == "1"
FOLDS = [
    ("2025-12-01", "2026-01-09"),
    ("2026-03-15", "2026-04-23"),
    ("2026-06-01", "2026-06-30"),
]
SOURCES = {"none": None, "sd_jinqiao": "sd_jinqiao", "gd_jiangmen": "gd_jiangmen",
           "hn_lugu": "hn_lugu", "ah_tongfeng_1": "ah_tongfeng_1"}
TARGETS = ["gd_zhongshan", "gd_xiaolan", "hn_dongfanghong", "hn_aieryanke"]
BUDGETS = [7, 30, 90]


def load_site(site, t_end, scale_override=None):
    df = pd.read_csv(os.path.join(PANEL, f"{site}.csv"), encoding="utf-8-sig",
                     parse_dates=["timestamp"]).set_index("timestamp").sort_index()
    s = df["power_kw"]
    night = s.index.hour.isin(NIGHT)
    s = s.mask(night & s.isna(), 0.0).interpolate(method="time", limit=2)
    if CLEAN:
        hh = s.index.hour
        s = s.mask((hh >= 20) | (hh <= 4), 0.0)
    cap = df["capacity_kwp"].iloc[0] if "capacity_kwp" in df else np.nan
    if scale_override is not None:
        scale = float(scale_override)
    elif pd.notna(cap):
        scale = float(cap)
    else:
        # 缺铭牌容量时的回退：默认直接报错。p99 窗口若跨过测试起点即构成信息泄漏，
        # 因此只有显式设置 E2_ALLOW_P99_FALLBACK=1 才允许回退（仅用于旧结果对照）。
        msg = ("[capacity] {} has no capacity_kwp; the p99 fallback estimated on data "
               "before {} is NOT the nameplate protocol.".format(site, t_end))
        if os.environ.get("E2_ALLOW_P99_FALLBACK", "0") != "1":
            raise ValueError(msg + " Set E2_ALLOW_P99_FALLBACK=1 only for legacy runs.")
        print(msg, file=sys.stderr)
        pre = s.loc[:t_end - pd.Timedelta(days=1)]
        scale = float(np.nanpercentile(pre[pre > 0], 99)) if (pre > 0).any() else 1.0
    scale = max(scale, 1e-6)
    if CLEAN:
        s = s.clip(upper=1.2 * scale)
    y = s.values.astype(np.float32)
    h = s.index.hour.values
    dow = s.index.dayofweek.values
    F = np.column_stack([np.clip(y / scale, 0, 1.2),
                         np.sin(2 * np.pi * h / 24), np.cos(2 * np.pi * h / 24),
                         np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)]).astype(np.float32)
    F = np.nan_to_num(F, nan=0.0)
    n = len(y)
    keep = [t for t in range(SEQ, n - PRED) if not np.isnan(y[t + 1:t + 1 + PRED]).any()]
    keep = np.array(keep)
    if len(keep) == 0:
        return None
    X = np.stack([F[t - SEQ + 1:t + 1] for t in keep])
    Y = np.stack([np.clip(y[t + 1:t + 1 + PRED] / scale, 0, 1.2) for t in keep])
    return dict(X=X, Y=Y, times=s.index[keep + 1], hours=h[keep + 1],
                hours2d=np.stack([h[t + 1:t + 1 + PRED] for t in keep]))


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


def train(model, X, Y, epochs, lr, seed):
    torch.manual_seed(seed); np.random.seed(seed)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    lossf = nn.MSELoss()
    Xt, Yt = torch.tensor(X), torch.tensor(Y)
    for ep in range(epochs):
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
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--budgets", nargs="*", type=int, default=BUDGETS)
    ap.add_argument("--folds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--epochs_pre", type=int, default=10)
    ap.add_argument("--epochs_ft", type=int, default=8)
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
                if sd is None:
                    continue
                m = sd["times"] < t0 - pd.Timedelta(days=1)
                if m.sum() < 500:
                    continue
                model = GRU()
                train(model, sd["X"][m], sd["Y"][m], a.epochs_pre, 2e-3, seed)
                cache[src] = {k: v.clone() for k, v in model.state_dict().items()}

            for tgt in a.targets:
                td = load_site(tgt, t0)
                if td is None:
                    continue
                te = (td["times"] >= t0) & (td["times"] <= t1)
                if te.sum() < 200:
                    print(f"  {tgt} f{fi}: test {int(te.sum())} too few", flush=True)
                    continue
                for B in a.budgets:
                    trn = (td["times"] >= t0 - pd.Timedelta(days=B)) & (td["times"] < t0)
                    if trn.sum() < 50:
                        continue
                    for src in a.sources:
                        model = GRU()
                        if src != "none" and src in cache:
                            model.load_state_dict(cache[src])
                            model = train(model, td["X"][trn], td["Y"][trn], a.epochs_ft, 5e-4, seed)
                        else:
                            model = train(model, td["X"][trn], td["Y"][trn], a.epochs_ft, 2e-3, seed)
                        model.eval()
                        with torch.no_grad():
                            p = model(torch.tensor(td["X"][te])).numpy()
                        nrmse = metrics(td["Y"][te], p, td["hours"][te])
                        rows.append(dict(target=tgt, source=src, budget=B, fold=fi, seed=seed,
                                         nrmse_day=nrmse, n_train=int(trn.sum()), n_test=int(te.sum())))
                print(f"[fold{fi} seed{seed} {tgt}] done", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "e2_transfer.csv"), index=False, encoding="utf-8-sig")
    print(f"\nrows={len(df)}", flush=True)


if __name__ == "__main__":
    main()
