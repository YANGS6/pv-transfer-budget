# -*- coding: utf-8 -*-
"""A：gain(B) 标度律拟合（改进版）。

改进点：
  - 只在参数不触边界时记为成功；失败的模型如实标注；
  - 报告参数的渐近标准误与可识别的组合量；
  - 加留一交叉验证（LOOCV）RMSE：8 个点拟合 3 参数时 R² 必然乐观，
    LOOCV 才是"这套形式能不能预测新预算档"的证据；
  - 图用英文标签（避免缺中文字体）。
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "03_results" / "raw"
FIG = ROOT / "02_figures"
BUDGETS = np.array([7, 14, 30, 60, 90, 120, 150, 180], float)


def load_series():
    d = pd.concat([pd.read_csv(RAW / f, encoding="utf-8-sig")
                   for f in ("e2_expand_val_nrmse.csv", "e2_expand_mid.csv",
                             "e2_expand_long.csv")], ignore_index=True)
    six, five = [], []
    for B in BUDGETS:
        g = d[d.budget == B]
        b = g[g.source == "none"].groupby("target").nrmse_day.mean()
        t = g[g.source != "none"].groupby("target").nrmse_day.mean()
        gain = (t - b) / b * 100
        six.append(float(gain.mean()))
        keep = [s for s in gain.index if s != "hn_aieryanke"]
        five.append(float(gain[keep].mean()))
    e = pd.read_csv(RAW / "e2c_external.csv", encoding="utf-8-sig")
    ext = []
    for B in BUDGETS:
        g = e[e.budget == B]
        b = g[g.source == "none"].groupby("target").nrmse_day.mean()
        t = g[g.source != "none"].groupby("target").nrmse_day.mean()
        ext.append(float(((t - b) / b * 100).mean()))
    return {
        "Main matrix (six sites)": np.array(six),
        "Main matrix (five sites)": np.array(five),
        "External benchmark (8 sites)": np.array(ext),
    }


def f_exp(B, a, tau, c):
    return a * np.exp(-B / tau) + c


def f_pow(B, a, b, c):
    return a * np.power(B, -b) + c


def f_log(B, a, b):
    return a + b * np.log(B)


def f_mm(B, a, k, c):
    return a * k / (B + k) + c


MODELS = [
    ("exponential  a*exp(-B/tau)+c", f_exp,
     [20.0, 30.0, 0.0], ([-1e4, 0.5, -60], [1e4, 5e3, 60]), 3),
    ("power law  a*B^-b+c", f_pow,
     [80.0, 0.8, 0.0], ([1e-6, 0.01, -60], [1e5, 6.0, 60]), 3),
    ("logarithmic  a+b*ln(B)", f_log,
     [-10.0, -5.0], ([-300, -300], [300, 300]), 2),
    ("hyperbolic  a*k/(B+k)+c", f_mm,
     [-30.0, 30.0, 0.0], ([-1e4, 1e-3, -60], [1e4, 1e4, 60]), 3),
]


def fit(fn, y, p0, bounds, B=BUDGETS):
    popt, pcov = curve_fit(fn, B, y, p0=p0, bounds=bounds, maxfev=200000)
    pred = fn(B, *popt)
    sse = float(np.sum((y - pred) ** 2))
    sst = float(np.sum((y - y.mean()) ** 2))
    lo, hi = bounds
    at_bound = [bool(abs(p - l) < 1e-6 * max(1, abs(l)) or abs(p - h) < 1e-6 * max(1, abs(h)))
                for p, l, h in zip(popt, lo, hi)]
    se = np.sqrt(np.abs(np.diag(pcov))) if pcov is not None else np.full(len(popt), np.nan)
    return dict(popt=popt, se=se, sse=sse, r2=1 - sse / sst,
                rmse=float(np.sqrt(sse / len(y))), at_bound=at_bound)


def loocv(fn, y, p0, bounds):
    errs = []
    for i in range(len(y)):
        m = np.ones(len(y), bool)
        m[i] = False
        try:
            r = fit(fn, y[m], p0, bounds, B=BUDGETS[m])
            errs.append(float(fn(BUDGETS[i:i + 1], *r["popt"])[0]) - y[i])
        except Exception:                       # noqa: BLE001
            errs.append(np.nan)
    errs = np.array(errs, float)
    return float(np.sqrt(np.nanmean(errs ** 2))), errs


def inverse(fn, popt, target):
    grid = np.geomspace(7, 3000, 30000)
    v = fn(grid, *popt) - target
    idx = np.where(np.sign(v[:-1]) != np.sign(v[1:]))[0]
    return float(grid[idx[0]]) if len(idx) else np.nan


def main():
    series = load_series()
    rows = []
    for label, y in series.items():
        print(f"\n=== {label} ===")
        for name, fn, p0, bnd, k in MODELS:
            try:
                r = fit(fn, y, p0, bnd)
            except Exception as e:              # noqa: BLE001
                print(f"  {name:30s} 拟合失败: {str(e)[:40]}")
                rows.append(dict(dataset=label, model=name, ok=False))
                continue
            loo, _ = loocv(fn, y, p0, bnd)
            ok = (not any(r["at_bound"])) and r["r2"] > 0
            aic = len(y) * np.log(r["sse"] / len(y) + 1e-12) + 2 * k
            print(f"  {name:30s} R2={r['r2']:6.3f} RMSE={r['rmse']:5.2f} "
                  f"AIC={aic:7.2f} LOOCV={loo:6.2f} 触界={any(r['at_bound'])}")
            print(f"      params={np.round(r['popt'], 3)} se={np.round(r['se'], 3)}")
            rows.append(dict(dataset=label, model=name, ok=ok, r2=round(r["r2"], 4),
                             rmse=round(r["rmse"], 3), aic=round(aic, 2),
                             loocv_rmse=round(loo, 3),
                             params=json.dumps(np.round(r["popt"], 4).tolist()),
                             se=json.dumps(np.round(r["se"], 4).tolist()),
                             at_bound=any(r["at_bound"])))

    pd.DataFrame(rows).to_csv(ROOT / "03_results" / "table10_budget_scaling_fit.csv",
                              index=False, encoding="utf-8-sig")

    # 只保留"未触界且 R2>0"的模型做反解，优先 LOOCV 最小
    df = pd.DataFrame(rows)
    good = df[df.ok == True]                                    # noqa: E712
    print("\n=== 可用模型（未触界、R2>0） ===")
    print(good[["dataset", "model", "r2", "loocv_rmse"]].to_string(index=False))

    inv = []
    for label, y in series.items():
        cand = good[good.dataset == label]
        if cand.empty:
            continue
        best_name = cand.sort_values("loocv_rmse").iloc[0]["model"]
        fn = next(f for n, f, *_ in MODELS if n == best_name)
        popt = np.array(json.loads(cand.sort_values("loocv_rmse").iloc[0]["params"]))
        for tgt in (-10.0, -5.0, -2.0):
            inv.append(dict(dataset=label, model=best_name, target_gain_pct=tgt,
                            max_budget_days=round(inverse(fn, popt, tgt), 1)))
    invdf = pd.DataFrame(inv)
    invdf.to_csv(ROOT / "03_results" / "table11_scaling_inverse.csv",
                 index=False, encoding="utf-8-sig")
    print("\n=== 反解（按 LOOCV 最优模型） ===")
    print(invdf.pivot(index="dataset", columns="target_gain_pct",
                      values="max_budget_days").to_string())

    # 图（英文标签）
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4), sharey=True)
    for ax, (label, y) in zip(axes, series.items()):
        ax.axhline(0, color="0.6", lw=0.8, ls="--")
        ax.plot(BUDGETS, y, "o", color="#333333", ms=5, label="observed")
        cand = good[good.dataset == label]
        if not cand.empty:
            row = cand.sort_values("loocv_rmse").iloc[0]
            fn = next(f for n, f, *_ in MODELS if n == row["model"])
            popt = np.array(json.loads(row["params"]))
            gg = np.geomspace(7, 180, 400)
            ax.plot(gg, fn(gg, *popt), "-", color="#C0504D", lw=1.6,
                    label=row["model"].split()[0])
            ax.set_title(f"{label}\n$R^2$={row['r2']:.3f}, LOOCV RMSE={row['loocv_rmse']:.2f}",
                         fontsize=8.5)
        ax.set_xscale("log")
        ax.set_xlabel("Target-history budget (days)")
        ax.legend(frameon=False, fontsize=8)
    axes[0].set_ylabel("Transfer gain vs scratch (%)")
    fig.tight_layout()
    p = FIG / "fig09_scaling_fit.png"
    fig.savefig(p, dpi=300, bbox_inches="tight")
    print("\nfigure:", p)


if __name__ == "__main__":
    main()