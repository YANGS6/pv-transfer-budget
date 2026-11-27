# 本目录：为什么是归档前的旧打包件

这里放的是 2026-11-27 21:00–22:20 之间由一个并行会话生成的"最终归档"打包件。它**以 `e2_expand_seedfix.csv`（11-24 20:24 生成）为主矩阵**，因此整包数字属于**修复前口径**，不能作为投稿依据。

## 判定依据

| 事项 | 时间 | 说明 |
|---|---|---|
| `e2_expand_seedfix.csv` 生成 | 11-24 20:24 | 主矩阵 |
| 铜峰两期写入铭牌容量 | 11-26 23:12 | 该文件生成时尚未写入 |
| 三个源站写入铭牌容量 | 11-27 00:41 | 同上 |
| 预训练播种缺陷修复 | 11-27 11:00 前后 | 同上 |

也就是说 `e2_expand_seedfix.csv` 里铜峰两期与三个源站仍用"测试起点前全部历史正功率 p99"估尺度，而该区间包含测试起点之后的数据——这正是第一轮审计确认的泄漏来源。该文件同时早于播种修复。

本包自己的 `REPRODUCIBILITY_STATUS.md` 其实也把这两条列为"尚未验证"，却仍把该文件当作 canonical，属于自相矛盾。

## 正确的最终一代

`results/` 目录下 2026-11-27 11:22–12:07 生成的：

- `e2_expand_val_nrmse.csv`（7/14/30/90 天，864 行）
- `e2_expand_mid.csv`（60/150 天，420 行）
- `e2_expand_long.csv`（120/180 天，420 行）
- `e2_expand_s2.csv`、`e2_expand_f4.csv`（稳健性）

六站均值：−21.7 / −10.6 / −5.5 / −2.6 / −3.6 / −3.9 / −2.0 / +0.2；五站：150 天 −2.7、180 天 −0.9。

## 处理方式

- `README_FINAL.md`、`REPRODUCIBILITY_STATUS.md`：移入本目录，不再作为包内权威说明；
- `build_manifest.py`、`build_paper_tables.py`、`sync_manuscript_artifacts.py`、`verify_package.py`：这些脚本把 `e2_expand_seedfix.csv` 当输入，直接运行会重新产出旧口径表格，故一并移入本目录留档，不再参与 `run_all.ps1`；
- `e2_expand_seedfix.csv`：移至 `03_results/diagnostics/e2_expand_seedfix_superseded.csv`，仅供追溯。

如需恢复该打包件的口径，请先回答一个问题：为什么要把一个早于容量修复、且含测试期信息泄漏的文件当作最终结果。在此之前，以包内 `README.md` 为准。

_2026-11-27 23:10_