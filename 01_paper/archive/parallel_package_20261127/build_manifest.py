# -*- coding: utf-8 -*-
"""Refresh MANIFEST.csv from the current package files and existing descriptions."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "MANIFEST.csv"

DEFAULT_PURPOSES = {
    "README_FINAL.md": "最终权威说明与复现命令",
    "REPRODUCIBILITY_STATUS.md": "核验范围、限制与发布门槛",
    "run_all.ps1": "只读校验及显式派生/训练重建入口",
    "e2_expand_seedfix.csv": "主矩阵唯一 canonical 结果，1704 行",
    "build_paper_tables.py": "从归档 CSV 重建论文汇总表",
    "verify_package.py": "只读检查行数、主结果和 manifest",
    "sync_manuscript_artifacts.py": "同步论文决策表及内嵌图",
    "archive": "重同步前的旧稿件备份",
}


def main():
    old = {}
    if MANIFEST.exists():
        with MANIFEST.open("r", encoding="utf-8-sig", newline="") as stream:
            old = {row["path"]: row["purpose"] for row in csv.DictReader(stream)}
    rows = []
    for path in sorted(ROOT.rglob("*")):
        relative = path.relative_to(ROOT)
        if (
            not path.is_file()
            or ".git" in relative.parts
            or "__pycache__" in relative.parts
            or path.suffix == ".pyc"
        ):
            continue
        rel = relative.as_posix()
        if rel == "MANIFEST.csv":
            continue
        purpose = old.get(rel)
        if not purpose:
            purpose = next(
                (value for key, value in DEFAULT_PURPOSES.items() if key in path.name),
                f"打包文件：{path.name}",
            )
        category = path.relative_to(ROOT).parts[0]
        rows.append({
            "category": category,
            "path": rel,
            "bytes": path.stat().st_size,
            "purpose": purpose,
        })
    with MANIFEST.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=["category", "path", "bytes", "purpose"]
        )
        writer.writeheader()
        writer.writerows(rows)
    print(f"listed {len(rows)} files (manifest excludes itself and .git)")


if __name__ == "__main__":
    main()
