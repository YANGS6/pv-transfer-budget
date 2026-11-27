# -*- coding: utf-8 -*-
"""Decision-rule table (7) recomputed from canonical CSVs + final scratch curves.

Oracle-best scratch epoch is a test-selected descriptive reference, not a
deployable strategy or an unbiased upper bound. The deployable comparator is
the validation-selected scratch arm.
Output: results/decision_rule_final.csv, results/decision_rule_final_cells.csv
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

RES = str(RES_DIR)
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]


def main():
    cv = pd.read_csv(os.path.join(RES, "e2_scratch_curve_final.csv"), encoding="utf-8-sig")
    main = pd.concat([pd.read_csv(os.path.join(RES, f), encoding="utf-8-sig")
                      for f in ("e2_expand_val_nrmse.csv", "e2_expand_mid.csv",
                                "e2_expand_long.csv")], ignore_index=True)

    sel = main[main.source == "none"].groupby(["target", "budget", "fold", "seed"])["nrmse_day"].mean()
    tr = main[main.source != "none"].groupby(["target", "budget", "fold", "seed"])["nrmse_day"].mean()

    rows, cells = [], []
    for B in BUDGETS:
        s = cv[cv.budget == B]
        if len(s) == 0:
            continue
        idx_best = s.groupby(["target", "fold", "seed"])["nrmse_day"].idxmin()
        best = s.loc[idx_best].set_index(["target", "fold", "seed"])
        trb = tr.xs(B, level="budget")
        selb = sel.xs(B, level="budget")
        idx = best.index.intersection(trb.index).intersection(selb.index)
        if len(idx) == 0:
            continue
        g_oracle = (trb[idx] - best.loc[idx, "nrmse_day"]) / best.loc[idx, "nrmse_day"] * 100
        g_sel = (trb[idx] - selb[idx]) / selb[idx] * 100
        for (t, f, sd) in idx:
            cells.append(dict(target=t, budget=B, fold=f, seed=sd,
                              scratch_selected=float(selb.loc[(t, f, sd)]),
                              scratch_oracle=float(best.loc[(t, f, sd), "nrmse_day"]),
                              oracle_epoch=int(best.loc[(t, f, sd), "epochs"]),
                              transfer=float(trb.loc[(t, f, sd)]),
                              gain_vs_selected=float(g_sel.loc[(t, f, sd)]),
                              gain_vs_oracle=float(g_oracle.loc[(t, f, sd)])))
        rows.append(dict(
            budget=B, cells=len(idx),
            scratch_selected=float(selb[idx].mean()),
            scratch_oracle=float(best.loc[idx, "nrmse_day"].mean()),
            transfer=float(trb[idx].mean()),
            gain_vs_selected=float(g_sel.mean()),
            gain_vs_oracle=float(g_oracle.mean()),
            win_rate_vs_oracle=float((g_oracle < 0).mean() * 100),
            median_oracle_epoch=float(best.loc[idx, "epochs"].median()),
        ))
    res = pd.DataFrame(rows).round(3)
    pd.DataFrame(cells).to_csv(os.path.join(RES, "decision_rule_final_cells.csv"),
                               index=False, encoding="utf-8-sig")
    res.to_csv(os.path.join(RES, "decision_rule_final.csv"), index=False, encoding="utf-8-sig")
    print(res.to_string(index=False))
    print("\nscratch test nRMSE by budget x epoch:")
    print(cv.groupby(["budget", "epochs"])["nrmse_day"].mean().unstack().round(3).to_string())


if __name__ == "__main__":
    main()
