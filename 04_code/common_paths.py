# -*- coding: utf-8 -*-
"""Single place that resolves every path used by the archived code.

Layout assumed:  <root>/04_code/<category>/<script>.py
                 <root>/03_results/raw/*.csv      archived results (inputs)
                 <root>/02_figures/*.png          figures
                 <root>/data/...                  raw panels (not shipped; supply your own)

The training and analysis scripts resolve their result directory to
03_results/raw by default, and figure scripts resolve their output to
02_figures. These scripts may overwrite derived or archived outputs.
run_all.ps1 is read-only by default; use -RebuildDerived to regenerate tables
and figures, or -Training to rerun model training with authorized source data.

Environment overrides
  E2_OUT   read/write directory for result CSVs  (default: <root>/03_results/raw)
           If you point this elsewhere, copy 03_results/raw there first —
           the scripts read their inputs from the same directory.
  E2_FIG   where regenerated figures go          (default: <root>/02_figures)
  E2_DATA  where the panel CSVs live             (default: <root>/data)
"""
import os
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent
ROOT = CODE_DIR.parent
RESULTS_DIR = ROOT / "03_results"
RAW_DIR = RESULTS_DIR / "raw"

RES_DIR = Path(os.environ.get("E2_OUT", RAW_DIR))
FIG_DIR = Path(os.environ.get("E2_FIG", ROOT / "02_figures"))
DATA_DIR = Path(os.environ.get("E2_DATA", ROOT / "data"))
PAPER_DIR = ROOT / "01_paper"

for _d in (RES_DIR, FIG_DIR):
    _d.mkdir(parents=True, exist_ok=True)
