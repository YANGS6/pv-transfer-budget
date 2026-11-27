# -*- coding: utf-8 -*-
"""Figure 7 regenerated from the final decision-rule artefacts.

(a) transfer gain vs validation-selected scratch and vs oracle-best scratch
(b) scratch test nRMSE vs training epochs (overfitting check), 7/30/180 days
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

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RES = str(RES_DIR)
FIG = str(FIG_DIR)


def main():
    d = pd.read_csv(os.path.join(RES, "decision_rule_final.csv"), encoding="utf-8-sig")
    cv = pd.read_csv(os.path.join(RES, "e2_scratch_curve_final.csv"), encoding="utf-8-sig")

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12.2, 4.6))
    x = np.arange(len(d))
    ax.plot(x, d.gain_vs_selected, "o-", color="#202B33", lw=2.0, ms=5,
            label="vs validation-selected scratch (deployable)")
    ax.plot(x, d.gain_vs_oracle, "s--", color="#C0504D", lw=1.8, ms=5,
            label="vs test-selected scratch reference (descriptive)")
    ax.axhline(0, color="#444444", lw=0.9)
    ax.set_xticks(x, [str(int(b)) for b in d.budget])
    ax.set_xlabel("Target-history budget (days)")
    ax.set_ylabel("Transfer gain (%)")
    ax.set_title("(a) Transfer vs two scratch references", loc="left", fontsize=10)
    ax.grid(axis="y", color="#dddddd", lw=0.6)
    ax.legend(frameon=False, fontsize=8)

    for B, col in [(7, "#2878A5"), (30, "#59A14F"), (180, "#E15759")]:
        s = cv[cv.budget == B].groupby("epochs")["nrmse_day"].mean()
        bx.plot(s.index, s.values, "o-", color=col, lw=1.8, ms=5, label=f"{B} days")
    bx.set_xlabel("Scratch training epochs")
    bx.set_ylabel("Mean test daylight nRMSE (p.u.)")
    bx.set_title("(b) Test error by scratch epoch (descriptive)", loc="left", fontsize=10)
    bx.set_xscale("log")
    bx.set_xticks([8, 16, 32, 64], ["8", "16", "32", "64"])
    bx.minorticks_off()
    bx.grid(axis="y", color="#dddddd", lw=0.6)
    bx.legend(frameon=False, fontsize=8)

    fig.tight_layout()
    p = os.path.join(FIG, "fig07_decision_rule.png")
    fig.savefig(p, dpi=300, bbox_inches="tight")
    print(p)
    print(d.to_string(index=False))


if __name__ == "__main__":
    main()
