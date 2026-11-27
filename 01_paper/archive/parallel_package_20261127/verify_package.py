# -*- coding: utf-8 -*-
"""Read-only integrity and headline-number checks for the reproducibility bundle."""
import csv
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "03_results"
RAW = RESULTS / "raw"
EXPECTED_BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
EXPECTED_GAIN = {
    7: -20.9, 14: -10.8, 30: -5.3, 60: -3.4,
    90: -4.1, 120: -3.6, 150: -1.8, 180: 0.0,
}


def main():
    errors = []
    canonical = RAW / "e2_expand_seedfix.csv"
    if not canonical.exists():
        errors.append(f"missing canonical matrix: {canonical.relative_to(ROOT)}")
    else:
        data = pd.read_csv(canonical, encoding="utf-8-sig")
        if len(data) != 1704:
            errors.append(f"canonical row count is {len(data)}, expected 1704")
        if sorted(data.budget.unique().tolist()) != EXPECTED_BUDGETS:
            errors.append("canonical budget levels do not match the eight reported levels")
        base = data[data.source == "none"].groupby(["target", "budget"]).nrmse_day.mean()
        transfer = data[data.source != "none"].groupby(["target", "budget"]).nrmse_day.mean()
        gains = ((transfer - base) / base * 100).groupby("budget").mean()
        for budget, expected in EXPECTED_GAIN.items():
            actual = float(gains.loc[budget])
            if abs(actual - expected) > 0.15:
                errors.append(
                    f"{budget}-day gain is {actual:.2f}%, expected about {expected:.1f}%"
                )
        for split, levels in {
            "e2_expand_val_nrmse.csv": [7, 14, 30, 90],
            "e2_expand_mid.csv": [60, 150],
            "e2_expand_long.csv": [120, 180],
        }.items():
            part = pd.read_csv(RAW / split, encoding="utf-8-sig")
            if sorted(part.budget.unique().tolist()) != levels:
                errors.append(f"{split} does not match its declared budget split")

    manifest = ROOT / "MANIFEST.csv"
    if manifest.exists():
        with manifest.open("r", encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        listed = {row["path"]: int(row["bytes"]) for row in rows}
        for rel, expected_size in listed.items():
            path = ROOT / Path(rel)
            if not path.is_file():
                errors.append(f"manifest path missing: {rel}")
            elif path.stat().st_size != expected_size:
                errors.append(f"manifest size mismatch: {rel}")
    else:
        errors.append("MANIFEST.csv is missing")

    if errors:
        print("FAIL")
        print("\n".join(f"- {error}" for error in errors))
        raise SystemExit(1)
    print("PASS: canonical result rows, budget gains, split files, and manifest sizes")


if __name__ == "__main__":
    main()
