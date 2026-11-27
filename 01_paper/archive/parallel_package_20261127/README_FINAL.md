# 光伏跨站迁移研究：最终复现归档

本目录包含与最终对账稿同步的论文、补充材料、8 张正文图、论文表、逐 cell 结果、分析代码及数据协议。**当前权威说明是本文件**；原 `README.md` 保留作旧版归档目录，其旧数字和旧复现声明不再适用。

## 当前论文文件

- 正文：`01_paper/paper_sci_draft_zh_expanded_figures.docx`
- 补充材料：`01_paper/supplementary_zh.docx`
- 旧包内稿件备份：`01_paper/archive/`。投稿或引用时只使用上述正文和补充材料。

本包正文/补充材料以 `03_results/raw/e2_expand_seedfix.csv` 及其派生统计为数值依据。工作区 `docs/` 下的 `paper_sci_draft_zh_final_reconciled_20261127.docx` 与 `supplementary_zh_final_reconciled_20261127.docx` 仍保留旧决策规则和长预算统计（例如 7 天测试折 oracle 为 −14.7%，而本包按当前主矩阵重算为 −14.2%；S12/S13 亦已按当前 CSV 更新）。不要用这两份较早文件覆盖本包版本，除非先按同一 canonical CSV 重新对账。

## 关键结果

主矩阵是 `03_results/raw/e2_expand_seedfix.csv`，共 1,704 条记录。先按目标站汇总三个来源的误差，再对目标站等权汇总；负数表示迁移误差较低。

| 目标历史预算 | 7 天 | 14 天 | 30 天 | 60 天 | 90 天 | 120 天 | 150 天 | 180 天 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 六站可用折 | -20.9% | -10.8% | -5.3% | -3.4% | -4.1% | -3.6% | -1.8% | +0.0% |
| 五站完整案例 | -20.7% | -11.5% | -5.6% | -3.9% | -4.7% | -4.0% | -2.7% | -1.2% |

150/180 天的爱尔眼科各缺一个测试折。其余主矩阵覆盖、逐站值及绝对 nRMSE 见 `table04_budget_summary.csv`、`table06_per_site.csv`。独立外部 8 站基准的八档变化为 -18.8%、-14.5%、-8.4%、-8.2%、-5.8%、-4.9%、-4.1%、-2.6%。

DM 分析覆盖 7/14/30/90 天共 72 个目标站×预算×来源 cell；折间独立假设下 Holm 显著数为 18/18、16/18、10/18、6/18。折间完全相关的敏感性版本为 18/18、13/18、1/18、0/18。折间依赖结构的推断仍需按论文限定解释。

决策规则使用最新主矩阵与 `e2_scratch_curve_final.csv` 重新对齐。7 天迁移相对验证段选择从零模型为 -19.6%，相对测试折事后最优参照为 -14.2%；60 天及以后事后最优参照的测试误差略低。该 oracle 使用测试折选择轮次，只是描述性结果，不是部署基线或无偏上界。

## 复现

安装 `requirements.txt` 中的 Python 依赖后，在 PowerShell 从本目录执行：

```powershell
.\run_all.ps1
```

默认只做只读完整性与主结果检查。明确要求重建派生表和图时执行：

```powershell
.\run_all.ps1 -RebuildDerived
```

此命令会更新包内 `03_results` 派生 CSV 和 `02_figures` 图像。训练重跑需要显卡（CPU 可运行但很慢）以及作者有权使用的源面板数据：

```powershell
$env:E2_DATA = "D:\path\to\prepared-data"
.\run_all.ps1 -Training -Device cuda
```

`E2_DATA` 目录需含 `panel/hourly/<site_id>.csv`，列至少有 `timestamp,power_kw`；铭牌容量应在 `capacity_kwp` 列提供。外部竞赛面板位于 `panel/competition/<site_id>.csv`，列至少包括 `timestamp,power_mw,capacity_mw`。训练命令会写入/更新归档结果文件；执行前应备份当前归档或在副本中运行。

重新生成论文表和图的顺序由 `run_all.ps1` 管理。只同步正文决策表/内嵌图像时，使用：

```powershell
python 04_code/05_statistics/sync_manuscript_artifacts.py
```

## 数据与边界

运营方提供的九站原始面板未包含在本归档包中，需获权后由使用者另行配置；本包提供的逐实验 CSV 是已计算结果，不可替代原始面板来重新训练。外部基准记录在包内，受许可约束的数据仍需遵守原始数据集条款。无原始站点数据时，可复核统计汇总、表格和图像，但不能从原始数据端到端复跑训练。

结果和代码的核验范围、已知限制及未完成项见 `REPRODUCIBILITY_STATUS.md`。本归档不声称已在干净机器上完成全量训练复现。
