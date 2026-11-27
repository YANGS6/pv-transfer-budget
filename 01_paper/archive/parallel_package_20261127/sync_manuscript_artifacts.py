# -*- coding: utf-8 -*-
"""Sync decision-rule tables and embedded figures in the packaged DOCX files."""
from io import BytesIO
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
for item in (str(CODE_DIR), str(CODE_DIR / "01_core")):
    if item not in sys.path:
        sys.path.insert(0, item)

from docx import Document
from docx.shared import Emu
from PIL import Image
from common_paths import FIG_DIR, PAPER_DIR, RES_DIR


def set_cell(cell, text):
    if not cell.paragraphs:
        cell.add_paragraph()
    set_paragraph(cell.paragraphs[0], text)
    for paragraph in cell.paragraphs[1:]:
        for run in paragraph.runs:
            run.text = ""


def set_paragraph(paragraph, text):
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(text)


def replace_containing(doc, marker, text):
    matches = [p for p in doc.paragraphs if marker in p.text]
    if len(matches) != 1:
        raise ValueError(f"Expected one paragraph containing {marker!r}, found {len(matches)}")
    set_paragraph(matches[0], text)


def replace_value(doc, marker, old, new):
    matches = [p for p in doc.paragraphs if marker in p.text]
    if len(matches) == 1 and new in matches[0].text:
        return
    if len(matches) != 1 or old not in matches[0].text:
        raise ValueError(f"Expected one paragraph with {marker!r} and value {old!r}")
    set_paragraph(matches[0], matches[0].text.replace(old, new))


def sync_decision_table(doc, marker, rows):
    for table in doc.tables:
        header = " ".join(cell.text for cell in table.rows[0].cells)
        if marker not in header:
            continue
        if len(table.rows) != len(rows) + 1:
            raise ValueError(f"Unexpected row count for table containing {marker!r}")
        for row_index, values in enumerate(rows, start=1):
            for cell, value in zip(table.rows[row_index].cells, values):
                set_paragraph(cell.paragraphs[0], str(value))
        return
    raise ValueError(f"Could not find table containing {marker!r}")


def sync_table_by_number(doc, number, rows):
    table = doc.tables[number - 1]
    if len(table.rows) != len(rows) + 1:
        raise ValueError(
            f"Table {number} has {len(table.rows)} rows; expected {len(rows) + 1}"
        )
    for row_index, values in enumerate(rows, start=1):
        if len(table.rows[row_index].cells) != len(values):
            raise ValueError(f"Unexpected column count in table {number}")
        for cell, value in zip(table.rows[row_index].cells, values):
            set_cell(cell, str(value))


def remove_orphan_page_break(doc):
    from docx.oxml.ns import qn

    breaks = [
        node for node in doc._element.body.iter(qn("w:br"))
        if node.get(qn("w:type")) == "page"
    ]
    if len(breaks) > 1:
        raise ValueError(f"Expected one manual page break, found {len(breaks)}")
    if breaks:
        breaks[0].getparent().remove(breaks[0])


def sync_long_budget_tables(doc):
    import pandas as pd

    long5 = pd.read_csv(RES_DIR / "long5.csv", encoding="utf-8-sig")
    tost = pd.read_csv(RES_DIR / "tost_long.csv", encoding="utf-8-sig")

    def pct(value):
        return f"{value:+.1f}%"

    table12 = []
    for _, row in tost.iterrows():
        table12.append([
            row["dataset"], int(row["budget"]), pct(row["mean"]),
            f"[{row['ci_lo']:+.1f}, {row['ci_hi']:+.1f}]",
            int(row["folds_3plus"]), f"{row['p_tost_2%']:.3f}",
        ])

    table13 = []
    for _, row in long5.iterrows():
        table13.append([
            row["dataset"], int(row["budget"]), int(row["n5"]),
            pct(row["mean5"]),
            f"[{row['lo5']:+.2f}, {row['hi5']:+.2f}]",
            pct(row["aier"]), f"{row['p_tost5_2pct']:.3f}",
        ])

    sync_table_by_number(doc, 12, table12)
    sync_table_by_number(doc, 13, table13)


def load_decision_rows():
    import pandas as pd

    data = pd.read_csv(RES_DIR / "decision_rule_final.csv", encoding="utf-8-sig")
    rows = []
    for row in data.itertuples(index=False):
        rows.append([
            int(row.budget), int(row.cells),
            f"{row.scratch_selected:.3f}", f"{row.scratch_oracle:.3f}",
            f"{row.transfer:.3f}", f"{row.gain_vs_selected:.1f}%",
            f"{row.gain_vs_oracle:+.1f}%", f"{row.win_rate_vs_oracle:.0f}%",
        ])
    return rows


def replace_embedded_figures(doc, prefix):
    figure_paths = [FIG_DIR / f"fig{i:02d}_{name}.png" for i, name in enumerate(
        ["study_framework", "evaluation_protocol", "budget_curve", "absolute_error",
         "per_site_grid", "source_spread", "decision_rule", "external_vs_main"], start=1
    )]
    if len(doc.inline_shapes) != len(figure_paths):
        raise ValueError(
            f"{prefix} has {len(doc.inline_shapes)} inline shapes; expected 8"
        )
    for shape, image_path in zip(doc.inline_shapes, figure_paths):
        image_part = doc.part.related_parts[shape._inline.graphic.graphicData.pic.blipFill.blip.embed]
        image_bytes = image_path.read_bytes()
        old_width = shape.width
        with Image.open(BytesIO(image_bytes)) as image:
            width_px, height_px = image.size
        image_part._blob = image_bytes
        shape.width = old_width
        shape.height = Emu(round(old_width * height_px / width_px))


def main():
    decision_rows = load_decision_rows()
    manuscript = PAPER_DIR / "paper_sci_draft_zh_expanded_figures.docx"
    doc = Document(manuscript)
    remove_orphan_page_break(doc)
    replace_value(doc, "测试折事后选出的从零轮次仅作描述性 oracle 参照", "14.7%", "14.2%")
    replace_value(doc, "A test-selected oracle reference favors transfer by", "14.7%", "14.2%")
    replace_containing(
        doc, "相对验证段选轮次的从零模型，迁移在 7、14、30 天分别降低误差",
        "相对验证段选轮次的从零模型，迁移在 7、14、30 天分别降低误差 19.6%、10.9% 和 5.5%，"
        "60–180 天的差异为 −0.9% 至 −4.0%。改用测试折事后最优参考后，迁移在 7 天仍低 14.2%，"
        "14 天和 30 天分别低 7.7% 和 3.0%；60 天及以上的事后最优从零误差低约 0.6%–1.4%。"
        "后者反映候选轮次网格内的测试误差排序，不能解释为可达到的部署收益。",
    )
    replace_containing(
        doc, "两种参考在 7 天下相差约",
        "两种参考在 7 天下相差约 5.5 个百分点。短预算验证段只有 2 天，轮次选择可能具有较大变异；"
        "不过，观察到的差值本身不能区分验证段选择噪声与测试集 oracle 的选择乐观偏差。因此，"
        "正文的主要部署相关结果采用验证段选择口径，oracle 结果只作为敏感性描述。",
    )
    replace_containing(
        doc, "7 天档在测试 oracle 参照下仍有",
        "本实验支持的结论是：在当前场站群和训练协议下，验证段选轮次的从零 GRU 与迁移模型之间的"
        "差距随目标历史预算总体收窄；7 天档在测试 oracle 参照下仍有 14.2% 的平均差距，而长预算的"
        "结果接近且受站点覆盖影响。该对照不能转化为通用部署阈值；后续应扩展独立验证和测试时段，"
        "并在不接触测试数据的轮次选择规则下复核长预算结论。",
    )
    sync_decision_table(doc, "增益 vs 事后最优", decision_rows)
    replace_embedded_figures(doc, "manuscript")
    doc.save(manuscript)

    supplement = PAPER_DIR / "supplementary_zh.docx"
    doc = Document(supplement)
    sync_decision_table(doc, "迁移 vs 测试最优", [
        row[:7] for row in decision_rows
    ])
    sync_long_budget_tables(doc)
    doc.save(supplement)
    print(f"updated manuscript: {manuscript}")
    print(f"updated supplement: {supplement}")


if __name__ == "__main__":
    main()
