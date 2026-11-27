# -*- coding: utf-8 -*-
"""Build the budget-effect figure from the experiment CSVs."""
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
from pathlib import Path
import csv
import json
import math
import os
import subprocess

RESULTS = RES_DIR
FIGURES = FIG_DIR
SVG_PATH = FIGURES / "paper_budget_gain.svg"
PNG_PATH = FIGURES / "figS_budget_gain_dual_panel.png"
NODE = Path(r"C:\Users\tiancai\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe")
NODE_MODULES = Path(r"C:\Users\tiancai\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules")

NAMES = {
    "gd_zhongshan": "Zhongshan (GD)",
    "gd_xiaolan": "Xiaolan (GD)",
    "hn_dongfanghong": "Dongfanghong (HN)",
    "hn_aieryanke": "Aier (HN)",
    "ah_tongfeng_1": "Tongfeng-1 (AH)",
    "ah_tongfeng_2": "Tongfeng-2 (AH)",
}
SOURCES = ("sd_jinqiao", "gd_jiangmen", "hn_lugu")
BUDGETS = [7, 14, 30, 60, 90, 120, 150, 180]
INK = "#202B33"
MUTED = "#58666F"
GRID = "#D8E0E3"
BLUE = "#2878A5"
ORANGE = "#D87532"
GRAY = "#9A9A9A"


def load_gains(path, budgets):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    groups = {}
    for row in rows:
        key = (row["target"], row["source"], int(row["budget"]))
        groups.setdefault(key, []).append(float(row["nrmse_day"]))
    means = {key: sum(values) / len(values) for key, values in groups.items()}
    out = {site: {} for site in NAMES}
    for site in NAMES:
        for budget in budgets:
            try:
                scratch = means[(site, "none", budget)]
                transfer = sum(means[(site, source, budget)] for source in SOURCES) / len(SOURCES)
            except KeyError:
                continue
            out[site][budget] = 100 * (transfer - scratch) / scratch
    return out


def esc(value):
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def text(x, y, value, size=14, fill=INK, anchor="middle", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="Arial, Helvetica, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">'
            f'{esc(value)}</text>')


def path(points, color, width=2, dash=None, fill="none", opacity=1):
    d = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}" for i, (x, y) in enumerate(points))
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{width}" '
            f'stroke-linejoin="round" stroke-linecap="round" opacity="{opacity}"{dash_attr}/>')


def circle(x, y, r, fill, stroke="none", width=1):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'


def rect(x, y, width, height, fill, opacity=1):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{fill}" opacity="{opacity}"/>'


def figure_svg(gains, shifted):
    width, height = 1800, 820
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
    ]

    # Panel A: observed budget points with the six-target estimate and a fixed
    # five-target sensitivity series; all joins connect observed values only.
    left, top, plot_w, plot_h = 115, 135, 1040, 500
    ymin, ymax = -30, 10
    def xmap(budget):
        return left + (math.log(budget) - math.log(BUDGETS[0])) / (
            math.log(BUDGETS[-1]) - math.log(BUDGETS[0])
        ) * plot_w

    def ymap(value):
        return top + (ymax - value) / (ymax - ymin) * plot_h

    out.append(text(55, 54, "(a)", 22, INK, "start", 700))
    out.append(text(100, 54, "Transfer effect across target-history budgets", 22, INK, "start", 700))
    for tick in (-30, -20, -10, 0, 10):
        y = ymap(tick)
        out.append(path([(left, y), (left + plot_w, y)], GRID, 1))
        out.append(text(left - 14, y + 5, str(tick), 13, MUTED, "end"))
    out.append(path([(left, top), (left, top + plot_h), (left + plot_w, top + plot_h)], MUTED, 1.2))

    positions = [left + i * plot_w / (len(BUDGETS) - 1) for i in range(len(BUDGETS))]
    means = []
    five_means = []
    for budget in BUDGETS:
        values = [gains[s].get(budget) for s in NAMES]
        available = [v for v in values if v is not None]
        means.append(sum(available) / len(available))
        common = [gains[s][budget] for s in NAMES if s != "hn_aieryanke" and budget in gains[s]]
        five_means.append(sum(common) / len(common))
    lower = [min(gains[s][b] for s in NAMES if b in gains[s]) for b in BUDGETS]
    upper = [max(gains[s][b] for s in NAMES if b in gains[s]) for b in BUDGETS]
    band = [(xmap(b), ymap(v)) for b, v in zip(BUDGETS, lower)]
    band += [(xmap(b), ymap(v)) for b, v in reversed(list(zip(BUDGETS, upper)))]
    band_path = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}" for i, (x, y) in enumerate(band)) + " Z"
    out.append(f'<path d="{band_path}" fill="#AEB8BE" opacity="0.22" stroke="none"/>')

    for site in NAMES:
        vals = [(b, gains[site][b]) for b in BUDGETS if b in gains[site]]
        out.append(path([(xmap(b), ymap(v)) for b, v in vals], GRAY, 1.15, opacity=0.7))
    out.append(path([(xmap(b), ymap(v)) for b, v in zip(BUDGETS, means)], INK, 3))
    out.append(path([(xmap(b), ymap(v)) for b, v in zip(BUDGETS, five_means)], BLUE, 2.4, dash="8 6"))
    for i, budget in enumerate(BUDGETS):
        out.append(circle(xmap(budget), ymap(means[i]), 5.5, INK, "white", 1.2))
        out.append(circle(xmap(budget), ymap(five_means[i]), 4.3, "white", BLUE, 2))
        out.append(text(xmap(budget), top + plot_h + 25, str(budget), 13, MUTED))
    out.append(text(left + plot_w / 2, top + plot_h + 58, "Target-history budget (days)", 15, INK))
    out.append(f'<text transform="translate(26 {top + plot_h / 2}) rotate(-90)" font-family="Arial" font-size="15" text-anchor="middle" fill="{INK}">Change in daylight nRMSE vs scratch (%)</text>')

    # Legend
    lx, ly = 138, 700
    out.append(path([(lx, ly), (lx + 36, ly)], INK, 3))
    out.append(circle(lx + 18, ly, 5, INK))
    out.append(text(lx + 46, ly + 5, "Six-target mean", 13, INK, "start"))
    out.append(path([(lx + 245, ly), (lx + 281, ly)], BLUE, 2.4, dash="8 6"))
    out.append(circle(lx + 263, ly, 4, "white", BLUE, 2))
    out.append(text(lx + 291, ly + 5, "Five-target sensitivity (excludes Aier)", 13, INK, "start"))
    out.append(rect(lx + 630, ly - 7, 36, 14, "#AEB8BE", 0.3))
    out.append(text(lx + 676, ly + 5, "Six-target site range", 13, INK, "start"))
    out.append(text(lx, 742, "Lines connect measured budgets; no interpolation or smoothing is applied.", 12, MUTED, "start"))

    # Panel B: fold sensitivity; ranges are descriptive site min-max values.
    bx, by, bw, bh = 1315, 135, 390, 500
    bmin, bmax = -18, 8

    def bymap(value):
        return by + (bmax - value) / (bmax - bmin) * bh

    out.append(text(1285, 54, "(b)", 22, INK, "start", 700))
    out.append(text(1330, 54, "Long-budget fold sensitivity", 22, INK, "start", 700))
    for tick in (-15, -10, -5, 0, 5):
        y = bymap(tick)
        out.append(path([(bx, y), (bx + bw, y)], GRID, 1))
        out.append(text(bx - 12, y + 5, str(tick), 12, MUTED, "end"))
    out.append(path([(bx, by), (bx, by + bh), (bx + bw, by + bh)], MUTED, 1.2))
    categories = [(120, gains), (120, shifted), (180, gains), (180, shifted)]
    cat_labels = ["120 d\noriginal", "120 d\nshifted", "180 d\noriginal", "180 d\nshifted"]
    for i, (budget, source) in enumerate(categories):
        xs = bx + 55 + i * 92
        vals = [source[site].get(budget) for site in NAMES]
        vals = [v for v in vals if v is not None]
        avg, low, high = sum(vals) / len(vals), min(vals), max(vals)
        out.append(path([(xs, bymap(low)), (xs, bymap(high))], BLUE if budget == 120 else ORANGE, 3))
        out.append(path([(xs - 8, bymap(low)), (xs + 8, bymap(low))], BLUE if budget == 120 else ORANGE, 2))
        out.append(path([(xs - 8, bymap(high)), (xs + 8, bymap(high))], BLUE if budget == 120 else ORANGE, 2))
        out.append(f'<polygon points="{xs},{bymap(avg)-7} {xs+7},{bymap(avg)} {xs},{bymap(avg)+7} {xs-7},{bymap(avg)}" fill="{BLUE if budget == 120 else ORANGE}" stroke="{INK}" stroke-width="1"/>')
        out.append(text(xs, bymap(avg) - 12, f"{avg:+.1f}%", 11, INK, weight=600))
        label_first, label_second = cat_labels[i].split("\n")
        out.append(text(xs, by + bh + 25, label_first, 11, MUTED))
        out.append(text(xs, by + bh + 41, label_second, 11, MUTED))
    out.append(text(bx + bw / 2, by + bh + 70, "Fold set", 14, INK))
    out.append(f'<text transform="translate(1232 {by + bh / 2}) rotate(-90)" font-family="Arial" font-size="14" text-anchor="middle" fill="{INK}">Change in daylight nRMSE (%)</text>')
    out.append(text(1285, 742, "Whiskers show site min-max, not a confidence interval.", 11, MUTED, "start"))
    out.append(text(1285, 762, "Shifted folds: 2026-01 / 04 / 07.", 11, MUTED, "start"))
    out.append("</svg>")
    return "".join(out), means, five_means


def main():
    FIGURES.mkdir(exist_ok=True)
    gains = {site: {} for site in NAMES}
    inputs = [
        ("e2_expand_val_nrmse.csv", [7, 14, 30, 90]),
        ("e2_expand_mid.csv", [60, 150]),
        ("e2_expand_long.csv", [120, 180]),
    ]
    for filename, budgets in inputs:
        current = load_gains(RESULTS / filename, budgets)
        for site in NAMES:
            gains[site].update(current[site])
    shifted = load_gains(RESULTS / "e2_expand_s2.csv", [120, 180])
    svg, means, five_means = figure_svg(gains, shifted)
    SVG_PATH.write_text(svg, encoding="utf-8")

    env = os.environ.copy()
    env["NODE_PATH"] = str(NODE_MODULES)
    js = (
        "const sharp=require('sharp');"
        f"sharp({json.dumps(str(SVG_PATH))}).png().withMetadata({{density:300}})"
        f".toFile({json.dumps(str(PNG_PATH))})"
        ".then(()=>process.exit(0)).catch(e=>{console.error(e);process.exit(1)})"
    )
    subprocess.run([str(NODE), "-e", js], check=True, env=env)
    print(PNG_PATH)
    print("six-target:", dict(zip(BUDGETS, [round(v, 2) for v in means])))
    print("five-target:", dict(zip(BUDGETS, [round(v, 2) for v in five_means])))


if __name__ == "__main__":
    main()
