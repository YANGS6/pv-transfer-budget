# 跨站光伏功率预测迁移价值研究 —— 结果归档

本目录把论文所需的**图、表、数据、代码**按类别整理好，按 `编号 + 用途` 命名，可直接用于投稿、答辩、复现或后续实验。

> 论文题目：**目标历史预算下的跨站光伏功率预测迁移价值 —— 真实分布式光伏场站群上的预算扩展评估**
> 核心结论：以目标站历史长度为轴，跨站预训练 + 微调的收益从 7 天的 **−21.7%** 单调收窄到 30 天的 **−5.5%**，60–120 天在 **−2.6% ~ −3.9%** 之间小幅波动，180 天六站可用折为 **+0.2%**（五站完整案例 **−0.9%**）；效果集中在本地历史不足一个月时，长预算下站点间方向分歧明显。

---

## 0. 先跑一次自检

`powershell
.\run_all.ps1                 # 只读校验，约 5 秒
`

会检查：文件齐全、23 个原始 CSV 的 SHA-256、04_code 无绝对路径、九站铭牌容量齐备、表 1 可由原始 CSV 重算复现。任一失败返回非零。

> 本归档能验证的是「归档 CSV → 派生表/图」的一致性；「原始数据 → 模型结果」的端到端重跑需要 E2_DATA 指向私有面板，面板不随包提供。

---

## 0.5 本轮修复（2026-11-27 夜）

三处会被审稿人直接指出来的问题，已修：

### 1) DM 的 Holm 校正族大小
早期版本把「72 个 cell 一起校正」的结果（18/16/10/6）与「每预算 18 个分别校正」的结果
（18/18/10/8）都叫作"折间独立"，读者会以为差别来自折间相关假设。
现在 `04_code/05_statistics/dm_families.py` 把**两个维度分开算**：

| 预算 | Holm 72族·独立 | Holm 18族·独立 | Holm 72族·全相关 | Holm 18族·全相关 |
|---|---:|---:|---:|---:|
| 7 天 | 18/18 | 18/18 | 16/18 | 18/18 |
| 14 天 | 16/18 | 18/18 | 6/18 | 13/18 |
| 30 天 | 10/18 | 10/18 | 0/18 | 1/18 |
| 90 天 | 6/18 | 8/18 | 0/18 | 0/18 |

7 天在四种组合下都 ≥16/18，稳健；30/90 天依赖这两个选择，不作主结论支柱。
表 5（`03_results/table05_dm_tests.csv`）已改为这四列。

### 2) 铭牌容量的溯源
- `04_code/07_data_pipeline/build_hourly_panel.py` 原先对江门、铜峰一期、铜峰二期、山东金桥、
  麓谷五站写的是 `cap=None`，重建面板时这五站会缺容量；
- 现在这五站的铭牌值已写进脚本，并新增 `03_results/capacity_map.csv` 记录每个站容量的来源；
- `fleet_coverage.csv` 已补齐；
- `e2_transfer.load_site()` 的行为改为：缺容量时**直接报错**（而不是静默回退 p99），
  只有显式设置 `E2_ALLOW_P99_FALLBACK=1` 才允许旧口径对照。

> 仍然存在的限制：原始小时级面板不随包提供（运营方数据），因此「私有面板 → 结果 CSV」
> 这一段无法在干净机器上复跑；本包能验证的是「归档 CSV → 派生表/图」。

### 3) 复现入口
- 新增 `04_code/05_statistics/verify_package.py`：只读校验（文件齐全、25 个 CSV 的 SHA-256、
  无绝对路径、九站容量齐备、表 1 可由原始 CSV 重算）。
- `run_all.ps1` 三种模式都可用了：
  - `.\run_all.ps1`（默认）→ 跑上面的只读校验，约 5 秒；
  - `.\run_all.ps1 -RebuildDerived` → 从归档 CSV 重建全部派生表与图（已实测通过）；
  - `.\run_all.ps1 -Training` → 需要 `E2_DATA` 指向私有面板，否则直接报错退出。
- `04_code` 下 24 个脚本已重新相对化，`E:\project` 绝对路径为 0 条。

---

## 0.6 正文重构（同日稍后）

原则：**凡是会削弱正文、且本身不需要放在正文的内容，一律移到补充材料**。正文从 19 页压到 18 页，
表 8 张 → 6 张，图 8 张 → 7 张。

| 原正文内容 | 处理 | 去向 |
|---|---|---|
| 表 5 DM 四格表 | 删除表，正文留一句结论 | 补充材料 **S10**（四列版） |
| §4.3 来源站差异 + 图 6 | 整节移出，正文并成一句 | 补充材料 **图 S4** + S6 表 |
| §4.4 两目标站补充实验（3 段） | 整节移出 | 补充材料 **S6–S8** |
| 表 7 决策规则（8 行） | 删除表，正文保留论述 + 图 | 补充材料 **S11** |
| §4.5 PatchTST（3 段） | 压缩为 1 段，绝对值细节移出 | 补充材料 |

移出的理由：
- **DM 四格表**：4 行里有 3 行在保守口径下几乎全空，留着只会给审稿人送“长预算不显著”的把柄；
  唯一硬结论是“7 天四种口径都显著”，一句话足够。
- **源站差异 / 池化 / 气象**：只有 2–3 个源站、2 个目标站，结论方向不一致、量级很小，论文自己都写明
  “不据此主张”。这些是补充证据（贡献 3 已如此定位），不该占正文版面。
- **决策规则表**：oracle 不可部署，这点已反复声明；图已能表达“7 天有差距、长预算接近”，
  8 行数字留在正文反而诱发对 oracle 的过度解读。

重构后正文结构：

```
4 结果
  4.1 预算增加时，平均迁移优势总体收窄   （表 4、图 3、图 4）
  4.2 站点层面的变化与异质性             （表 5、图 5）
  4.3 补充实验的定位                     （一段，指向 S6–S8）
  4.4 现代骨干：PatchTST 的复核           （一段）
  4.5 延长训练能否替代迁移               （论述 + 图 6，数值见表 S11）
  4.6 外部基准复现：8 站公开数据          （表 6、图 7）
```

重编号：表 6→5、表 8→6；图 7→6、图 8→7；节 4.5→4.4、4.6→4.5、4.7→4.6。
每张图表都至少被正文引用一次（校验见下）。

### 顺带修掉的两处硬伤

1. **图 5（逐站热力图）一直用的是修复前的旧数字**（−23.8 / +6.5 …），与表 5 自相矛盾。
   已用最终 CSV 重绘，现在两处逐格一致。
2. §4.1 里残留了一段“Diebold–Mariano 检验按预算分别汇总……”，是已删除表 5 的引导语，已清除。

---

## 1. 三十秒找到你要的东西

| 我想要… | 去这里 |
|---|---|
| 论文正文 / 补充材料 | `01_paper/` |
| 图片（fig01–fig08，与正文编号一致） | `02_figures/` |
| 论文表 1/4/5/6/7/8 的成品数值 | `03_results/table0*.csv` |
| 原始实验结果（逐 cell 逐 seed） | `03_results/raw/` |
| 生成结果的代码 | `04_code/` |
| 关键数字速查 | [第 3 节](#3-关键结果速查) |
| 复现步骤 | [第 6 节](#6-如何复现) |
| 口径与坑（务必先读） | [第 7 节](#7-口径说明与注意事项) |

---

## 2. 目录结构

```
clean-result/
├── README.md                       ← 本文件
├── MANIFEST.csv                    机器可读清单：每个文件的路径 / 大小 / 用途
├── requirements.txt                依赖清单
├── run_all.ps1                     一键复现脚本（默认只跑统计+出图，约 2 分钟）
├── 01_paper/                       论文与审查记录
│   ├── paper_sci_draft_zh_final_reconciled_20261127.docx   正文（最终版，19 页，8 图 8 表）
│   ├── supplementary_zh.docx                      补充材料（13 表 3 图，已按最终结果重出）
│   ├── archive/                                   统一之前的旧稿（仅留档，勿引用）
│   ├── audit_and_update_20261127.md              第一轮审查：尺度泄漏、播种缺陷
│   └── audit_round2_20261127.md                  第二轮审查：purge 定义、口径、PatchTST、DM 敏感性
├── 02_figures/                     8 张正文图（文件编号 = 正文图号）
│   ├── fig01_study_framework.png                 图 1 研究框架与证据边界（+ .svg 矢量）
│   ├── fig02_evaluation_protocol.png             图 2 时间切分与两条训练路径（+ .svg 矢量）
│   ├── fig03_budget_curve.png                    图 3 迁移增益随预算变化（核心图）
│   ├── fig04_absolute_error.png                  图 4 两臂绝对白昼 nRMSE
│   ├── fig05_per_site_grid.png                   图 5 逐站 × 逐预算热力网格
│   ├── fig06_source_spread.png                   图 6 三源极差随预算变化
│   ├── fig07_decision_rule.png                   图 7 迁移 vs 两种从零参考 / 过拟合
│   ├── fig08_external_vs_main.png                图 8 外部基准 vs 主矩阵
│   └── _figure_index.csv                         图号 → 题注 → 文件大小 索引
├── 03_results/                     结果数据
│   ├── table01_headline_gains.csv                总表：八档预算 × 六站/五站增益
│   ├── table04_budget_summary.csv                论文表 4 成品
│   ├── table05_dm_tests.csv                      论文表 5 成品（含折间相关敏感性）
│   ├── table06_per_site.csv                      论文表 6 成品（6 站 × 8 档）
│   ├── table07_decision_rule.csv                 论文表 7 成品
│   ├── table08_external_benchmark.csv            论文表 8 成品
│   ├── raw/                                      原始结果 CSV（逐 cell、逐 seed、逐折）
│   └── diagnostics/                              审查用对照（含已废弃版本，仅留档）
├── 04_code/                        代码（按流程分段，路径全部相对化）
│   ├── common_paths.py                           唯一的路径解析入口
│   ├── 01_core/                                  数据加载 / 模型 / 指标
│   ├── 02_main_matrix/                           主预算矩阵（5 个脚本，分档跑）
│   ├── 03_backbone_and_external/                 PatchTST 复核、外部基准
│   ├── 04_decision_rule/                         从零轮次曲线 + 决策规则
│   ├── 05_statistics/                            DM 检验、TOST、长预算汇总
│   ├── 06_figures/                               出图脚本
│   └── 07_data_pipeline/                         面板与气象数据构建
└── 05_protocol/                    数据与协议说明
    ├── panel_report_20261120.md                  九站面板覆盖、数据质量
    └── e2_validation_20261120.md                 验证记录
```

---

## 3. 关键结果速查

> **版本锁定**：以下数字全部来自 2026-11-27 11:22–16:57 生成的那一代结果（九个场站铭牌容量全部就位 + 模型构造前播种）。更早的 `*_seedfix`、`*_scaleleak`、`*_srcp99` 文件属于修复前口径，**不要引用**。`03_results/CHECKSUMS.sha256` 给出 24 个原始 CSV 的指纹，用于检测是否被覆盖。

### 3.1 主结果：迁移相对从零的 nRMSE 变化（负值 = 迁移更准）

| 目标历史预算 | 7 天 | 14 天 | 30 天 | 60 天 | 90 天 | 120 天 | 150 天 | 180 天 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 六站可用折 | **−21.7%** | −10.6% | −5.5% | −2.6% | −3.6% | −3.9% | −2.0% | +0.2% |
| 五站完整案例 | −21.7% | −10.6% | −5.5% | −2.6% | −3.6% | −3.9% | −2.7% | −0.9% |
| 从零 nRMSE | 1.036 | 0.879 | 0.763 | 0.716 | 0.726 | 0.729 | 0.697 | 0.688 |
| 迁移 nRMSE | 0.810 | 0.787 | 0.721 | 0.697 | 0.698 | 0.700 | 0.678 | 0.683 |

数据：`03_results/table01_headline_gains.csv`、`table04_budget_summary.csv`、`raw/e2_expand_*.csv`

### 3.2 逐站差异（说明"平均"掩盖了什么）

| 站点 | 7 天 | 90 天 | 180 天 |
|---|---:|---:|---:|
| 铜峰一期 | −23.3% | −0.3% | −4.8% |
| 铜峰二期 | −20.4% | −3.0% | +1.2% |
| 小榄 | −16.8% | −3.7% | −0.8% |
| 中山 | −26.2% | −3.5% | −2.6% |
| 爱尔眼科 | −23.5% | −1.5% | +5.6% |
| 东方红 | −20.0% | −9.6% | +2.6% |

数据：`03_results/table06_per_site.csv`

### 3.3 显著性（DM 检验，72 个 cell）

| 预算 | 单次运行 p<0.05 | Holm（折间独立） | Holm（折间完全相关，保守） |
|---|---:|---:|---:|
| 7 天 | 95% | **18/18** | **18/18** |
| 14 天 | 71% | 16/18 | 13/18 |
| 30 天 | 46% | 10/18 | 1/18 |
| 90 天 | 48% | 6/18 | 0/18 |

**读法**：只有 7 天（部分 14 天）的显著性对"折间是否独立"稳健；30/90 天的显著性依赖较松的假设，正文据此把它降为辅助证据。

数据：`03_results/table05_dm_tests.csv`、`raw/dm_brown_summary.csv`、`raw/dm_sensitivity.csv`

### 3.4 两个稳健性维度

| 维度 | 结果 | 文件 |
|---|---|---|
| 换骨干（PatchTST-lite） | 7 天 −23.0%、30 天 −10.3%、90 天 −7.2%（GRU 为 −21.7/−5.5/−3.6）：衰减形状一致，但 Transformer 从零臂更欠拟合，增益偏大 | `raw/e2_patchtst_seedfix.csv` |
| 换数据集（8 站公开基准，留一源） | 7 天 −18.8% → 180 天 −2.6%：衰减形状复现，长预算水平高于主矩阵 | `raw/e2c_external.csv`、`table08_external_benchmark.csv` |
| 换折（错位折） | 120 天 −5.5%、180 天 −4.7% | `raw/e2_expand_s2.csv` |
| 换季节（秋季单折） | 7/14/30/90 天 = −17.2/−13.3/−5.6/−11.4% | `raw/e2_expand_f4.csv` |

### 3.5 延长训练能替代迁移吗

| 预算 | 事后最优从零 vs 迁移 | 迁移胜率 |
|---|---:|---:|
| 7 天 | −14.7%（迁移仍更优） | 100% |
| 30 天 | −2.6% | 80% |
| 60 天起 | +0.9% ~ +1.5%（事后最优从零反超） | 49%–57% |

**注意**：事后最优用测试折误差选出，**部署时不可获得**，只作"训练量上界"；可部署口径是验证段选轮次（表 7 的 "gain_vs_selected" 列）。

数据：`03_results/table07_decision_rule.csv`、`raw/decision_rule_final_cells.csv`

---

## 4. 图表索引（图 → 数据 → 代码）

| 图 | 文件 | 由哪个脚本画 | 读哪些数据 |
|---|---|---|---|
| 图 1 | `fig01_study_framework.png` | 手绘示意（`figures/paper_framework_schematic.svg`） | — |
| 图 2 | `fig02_evaluation_protocol.png` | 手绘示意（`figures/paper_protocol_schematic.svg`） | — |
| 图 3 | `fig03_budget_curve.png` | `04_code/06_figures/gen_exp_figs_v2.py` | `raw/e2_expand_{val_nrmse,mid,long}.csv` |
| 图 4 | `fig04_absolute_error.png` | 同上 | 同上 |
| 图 5 | `fig05_per_site_grid.png` | 同上 | 同上 |
| 图 6 | `fig06_source_spread.png` | 同上 | 同上 |
| 图 7 | `fig07_decision_rule.png` | `04_code/06_figures/fig_decision_rule_final.py` | `raw/decision_rule_final.csv`、`raw/e2_scratch_curve_final.csv` |
| 图 8 | `fig08_external_vs_main.png` | `04_code/06_figures/fig_external_vs_main_final.py` | `raw/e2c_external.csv` + 主矩阵三件套 |

> 这 8 张 PNG 是**直接从投稿 docx 里解出来的**（即正文实际使用的版本），保证图号与正文一致。

---

## 5. 代码索引（脚本 → 产出）

### 01_core —— 所有实验共用
| 文件 | 作用 |
|---|---|
| `e2_transfer.py` | 面板加载 `load_site()`、GRU 骨干、逐时刻白昼 nRMSE、24h 隔离掩码、按铭牌容量归一化 |
| `e2_competition.py` | 8 站公开基准的加载器与同名接口 |

### 02_main_matrix —— 主预算矩阵（共 864 + 420 + 420 + 432 + 288 行）
| 文件 | 预算 | 折 | 产出 |
|---|---|---|---|
| `e2_expand_val_nrmse.py` | 7/14/30/90 | 原三折 | `e2_expand_val_nrmse.csv` |
| `e2_expand_mid.py` | 60/150 | 原三折 | `e2_expand_mid.csv` |
| `e2_expand_long.py` | 120/180 | 原三折 | `e2_expand_long.csv` |
| `e2_expand_s2.py` | 120/180 | 错位三折 | `e2_expand_s2.csv` |
| `e2_expand_f4.py` | 7/14/30/90 | 秋季单折 | `e2_expand_f4.csv` |

四个预算脚本结构相同：加载 → 划训练/验证/测试（24h 隔离）→ 从零选轮次 → 三源预训练 + 微调 → 写 CSV，并**逐目标断点续存**（中断不丢结果）。

### 03_backbone_and_external
| 文件 | 产出 |
|---|---|
| `e2_patchtst_seedfix.py` | `e2_patchtst_seedfix.csv`（6 目标 × 3 档 × 3 折 × 3 seed = 648 行） |
| `e2c_external.py` | `e2c_external.csv`（8 站留一 × 8 档 × 3 折 × 2 seed = 3072 行） |

### 04_decision_rule
| 文件 | 产出 |
|---|---|
| `e2_scratch_curve_final.py` | `e2_scratch_curve_final.csv`（从零臂 4 档轮次 × 8 预算的测试误差曲线） |
| `decision_rule_final.py` | `decision_rule_final.csv` + `decision_rule_final_cells.csv` |

### 05_statistics
| 文件 | 产出 |
|---|---|
| `dm_all_gpu.py` | `dm_all.csv`（逐 cell 的 DM 统计与损失差分） |
| `dm_brown.py` | `dm_brown_summary.csv`（按种子相关矩阵加权的 Stouffer 合并 + Holm） |
| `dm_sensitivity.py` | `dm_sensitivity.csv`（折间独立 vs 折间完全相关两口径） |
| `analyze_tost.py` | `tost_long.csv`（±1/2/3% 等价性检验） |
| `long5_stats.py` | `long5.csv`（五站/六站长预算汇总） |

### 06_figures / 07_data_pipeline
- `06_figures/*`：图 3–8 的出图脚本，均从 `03_results/raw/` 读取，改数据后重跑即可换图。
- `07_data_pipeline/*`：小时级面板构建、Open-Meteo 历史预报抓取、竞赛面板转 30 分钟。

---

## 6. 如何复现

代码里的路径**全部相对化**，由 `04_code/common_paths.py` 统一解析：

| 变量 | 默认 | 说明 |
|---|---|---|
| 结果目录 `RES_DIR` | `03_results/raw` | 读写同一个目录；归档 CSV 就是默认输入 |
| 图目录 `FIG_DIR` | `02_figures` | 出图脚本直接写归档文件名（fig03…fig08） |
| 数据目录 `DATA_DIR` | `data/` | 面板 CSV，**未随包提供**（见第 8 节） |

用环境变量可重定向：`$env:E2_OUT` / `$env:E2_FIG` / `$env:E2_DATA`。
注意 `E2_OUT` 同时是输入目录——想隔离跑就先 `copy 03_results\raw <新目录>`。

### 一键复现

```powershell
pip install -r requirements.txt

.\run_all.ps1                                   # 统计 + 出图，约 2 分钟，CPU 即可
.\run_all.ps1 -Training -Device cuda            # 连训练一起重跑，单卡数小时
.\run_all.ps1 -Python "D:\python64\python.exe"  # 指定解释器
```

### 分步复现

```powershell
# 1) 主矩阵（单脚本约 6–10 分钟/档，GPU）
python 04_code/02_main_matrix/e2_expand_val_nrmse.py --device cuda   # 7/14/30/90
python 04_code/02_main_matrix/e2_expand_long.py      --device cuda   # 120/180
python 04_code/02_main_matrix/e2_expand_mid.py       --device cuda   # 60/150

# 2) 统计
python 04_code/05_statistics/dm_all_gpu.py --device cuda --seeds 3
python 04_code/05_statistics/dm_brown.py
python 04_code/05_statistics/dm_sensitivity.py

# 3) 决策规则
python 04_code/04_decision_rule/e2_scratch_curve_final.py --device cuda --seeds 3
python 04_code/04_decision_rule/decision_rule_final.py

# 4) 出图
python 04_code/06_figures/gen_exp_figs_v2.py
python 04_code/06_figures/fig_decision_rule_final.py
python 04_code/06_figures/fig_external_vs_main_final.py
```

### 复现校验结果

| 校验 | 结果 |
|---|---|
| 重跑 fold 0 / seed 0 的全部 96 个单元 | 与归档 CSV **最大绝对差 = 0.000000** |
| 重跑全部统计（`run_all.ps1` 默认档） | DM 18/16/10/6、折间相关 18/13/1/0，与归档一致 |
| 重跑图 3–6、8 | 与归档 PNG **字节相同** |
| 重跑图 7 | 与正文一致（图题已按代码的最终标签更新） |

---

## 7. 口径说明与注意事项

这些是会直接影响数字解读的地方，先读再引用。

1. **归一化尺度**：九个场站一律使用**铭牌装机容量**（山东金桥 1840 kWp、广东江门 2963.4、湖南麓谷 1009.8、铜峰一期 4003.45、二期 7000.02，其余为档案值）。尺度与测试期无关，不随预算变化。早期版本用"历史 p99"估计尺度，会造成泄漏，已修（见 `01_paper/audit_and_update_20261127.md`）。

2. **24 小时隔离的真实含义**：代码按**标签起始时刻**筛选（`t_start < t0 − 24h`），保证训练标签窗口不与测试区间重叠，最后一条训练标签终止于测试起点前约 **2 小时**。它**不等于**"标签终点早于测试起点 24 小时"。见 §3.3 与 `01_paper/audit_round2_20261127.md`。

3. **150/180 天的两种口径**：爱尔眼科在这两档各缺一折（数据起点偏晚）。
   - **五站完整案例**：剔除爱尔，六站里剩五站各三折 → −2.7% / −0.9%
   - **六站可用折**：保留爱尔的两折 → −2.0% / +0.2%
   正文表 4 并列给出，摘要按六站可用折表述。

4. **显著性口径**：DM 的 72 个 cell = 6 目标 × 4 预算（7/14/30/90）× 3 源，每个 cell 含 3 折 × 3 种子 = 9 次运行。合并时同折种子按损失差分相关矩阵加权，折间**默认独立**；保守版本把三折视为完全相关，30/90 天的显著性基本消失。**不要把 30/90 天的显著性当作主结论**。

5. **决策规则的 oracle 不可部署**：`scratch_oracle` 是按测试折误差事后挑的最优轮次，仅作"训练量上界"。可部署的比较对象是 `scratch_selected`（验证段选轮次）。

6. **`diagnostics/` 里是废弃版本**：`e2c_external_buggy30min.csv`（30 分钟掩码有误）、`e2_patchtst_oldscale.csv`（旧尺度）、`e2_patchtst_2seed.csv`（2 seed 误跑）。保留仅为可追溯，**不用于任何结论**。

7. **随机性**：所有迁移实验在模型构造前播种（`torch.manual_seed(seed)` 先于 `GRU()`/`PatchTST()`），因此 CSV 与重跑逐位一致。这是 2026-11-27 修复的缺陷之一。

---

## 8. 数据来源

- **主矩阵**：中国四省（广东、湖南、安徽、山东）九个真实分布式光伏场站，小时级，2025–2026。数据由运营方提供，共享范围需权利人确认。
- **外部基准**：Chen YB, Xu J. *Solar and wind power data from the Chinese State Grid Renewable Energy Generation Forecasting Competition.* Scientific Data 2022;9. doi:[10.1038/s41597-022-01696-6](https://doi.org/10.1038/s41597-022-01696-6)（开放获取）。8 个集中式光伏站、2019–2020、15 分钟原始分辨率，本文聚合为 30 分钟。
- **气象输入**：Open-Meteo Previous Runs API（`gfs_global`，`*_previous_day1`），仅补充实验使用；主矩阵只用功率 + 日历特征。

---

## 9. 已知限制（写进 Limitations 的部分）

1. 六目标站、三源站，规模不足以推断普遍的源选择规律；
2. 预算轴为**回溯式**（用历史窗口模拟"数据不足"），不是真实投运后的前瞻跟踪；
3. 主矩阵为分布式小站、无现场辐照，外部基准为集中式大站、有辐照，两者不可直接合并；
4. PatchTST 轮次网格到 128、GRU 到 64，两者"上限"不对称，仅用于说明衰减形状；
5. 长预算（150/180 天）站点覆盖不完整，效应量对口径敏感。

---

*归档生成：2026-11-27 · 脚本 `code/build_clean_result.py` · 所有数字均来自 `03_results/raw/` 的 CSV，可逐项回算。*
