# EXPlace 目录索引（2026-11-24 更新）

> 目的：把当前目录压成“**入口 / 论文 / PPT / 代码 / 文档 / 归档**”六类，避免在几十个文件里找东西。
> 本轮整理：旧版“构思/设计阶段”文档、论文下载/分类流程文档、组会被合并的 outline 源文件，已移入 `.local/archive/`；代码目录未动。

## 1. 先看这几个入口

| 想做什么 | 打开 |
|---|---|
| **新 agent 交接（先读）** | `HANDOVER_2026-11-04.md` |
| **项目总览** | `README.md` |
| **接手先读（AI/新人）** | `AGENTS.md` |
| **交接：在跑什么 + 别踩的坑** | `NEXT_AGENT.md` |
| **实验管理（队列/账本/设计）** | `research/README.md` |
| **待跑实验 + 在跑状态** | `research/QUEUE.md` |
| **已跑实验总账** | `research/LEDGER.md` |
| 下次组会 outline | `group_meeting_2026-11-19/OUTLINE.md` |
| 上次组会材料 | `.local/archive/group_meetings/2026-11-04/` |
| 最新主 deck（18 页，已删“结论先行”） | `EXPlace_组会汇报_v4_2026-11-04.pptx` |
| 上一版主 deck（19 页，手动编辑） | `EXPlace_组会汇报_v3_2026-10-29.pptx` |
| P15–P18 修订段（4 页） | `P15_P18_revised_2026-10-29.pptx` |
| 本次组会材料（含 8 张图） | `group_meeting_2026-11-26/README.md` |
| 论文中文导读 | `.local/papers/translations_zh/00_INDEX.md` |
| 论文全文翻译（Markdown） | `.local/papers/translations_zh/full/` |
| 论文原始 PDF | `.local/papers/pdf/` |
| 代码快照（只读参考） | `.server/`（HEAD `1e175b4`） |
| 上游 EXPlace | `EXPlace/`（`main@d5d534a`） |

## 2. 论文库

### 2.1 原始 PDF（`.local/papers/pdf/`，15 篇）

| 文件 | 中文名 / 主题 | 与项目关系 |
|---|---|---|
| `EXPlace_ICLR2026.pdf` | 专家 mask + 逐步奖励 | **基线** |
| `FlowPlace_DAC2026.pdf` | flow matching 生成式布局 | 生成式对照 |
| `FlexPlanner_NeurIPS2024.pdf` | 3D floorplan 混合动作 | 动作空间/多模态 |
| `DAS-MP_Zhao2025.pdf` | dataflow-aware SA | 领域先验对照 |
| `DDPOPlace_Chen2026.pdf` | 扩散 + DDPO 中间奖励 | 奖励设计 |
| `PPAPlace_Chen2026.pdf` | post-GRT 标签 + 可微预测 | 标签保真 |
| `ExpertLevel_Chen2026.pdf` | 如何达到专家级布局 | 分析/综述 |
| `DRPplace_Wang2026.pdf` | 层次化几何布局 | 相关工作 |
| `HERL_Li2026.pdf` | 进化 + RL 混合 | 替代路线 |
| `OrderMatters_Mo2026.pdf` | 宏放置顺序的影响 | 顺序决策 |
| `PhysicsGuidedDiffusion_Yoon2026.pdf` | 物理引导扩散 | 生成式对照 |
| `MarkovReview_CACM2024.pdf` | 对 RL 布局的批判性评估 | 评估严谨性 |
| `Mirhoseini2021_GraphPlacement.pdf` | Google GNN 布局 | 历史基线 |
| `Lin2020_DREAMPlace.pdf` | GPU 解析布局器 | 评估工具 |

### 2.2 中文导读与全文翻译（`.local/papers/translations_zh/`）

- `00_INDEX.md`：14 篇论文的一页式索引 + 阅读优先级（**权威入口**）
- 核心 6 篇导读：`EXPlace` / `FlowPlace` / `FlexPlanner` / `DAS-MP` / `DDPOPlace` / `PPAPlace`
- 其余 8 篇：`OTHERS.md`
- `full/`：14/14 篇全文中文翻译（`.zh.md`），可重跑 `full/translate_all.py`

### 2.3 阅读笔记（`.local/papers/notes/`）

- `Comparison.md`、`StepWise_vs_Global_Rewards.md`、`PPAPlace_Summary_CN.md`、`PPAPlace_Chen2026_detailed_notes.md`、`FPGA_timing_insights_for_placement.md`
- 早期根目录阅读笔记（`*_Reading_Summary.md`）已归档到 `.local/archive/docs_2026-09/`，以 `translations_zh/` 为准。

## 3. PPT 与构建脚本

| 文件 | 状态 | 说明 |
|---|---|---|
| `EXPlace_组会汇报_v4_2026-11-04.pptx` | **当前主 deck** | 18 页；已删除 P2“结论先行”，页码重排，日期改为 11-04 |
| `EXPlace_组会汇报_v3_2026-10-29.pptx` | 上一版 | 19 页（手动删了名词速查页） |
| `P15_P18_revised_2026-10-29.pptx` | 修订段 | 4 页；内容已并入 v3/v4 |
| `build_group_meeting_ppt_v3.py` | 当前构建脚本 | 生成 v3；v4 是在 v3 上删 P2 得到的 |
| `.local/ppt_assets/invalid_layout_sb4_seed7_ep30.png` | 当前图 | 错误点 |
| `.local/ppt_assets/pre_fix_overlap_severity.png` | 当前图 | 修复前对比 |
| `group_meeting_2026-11-19/` | **新** | 下次组会 outline + chart_data |
| `.local/archive/2026-10/` | 归档 | 10.23 v2 deck、P16_P17 旧版 |
| `.local/archive/build/` | 归档 | v1/v2 构建脚本、P14–P18 临时脚本 |
| `.local/archive/papers/` | 归档 | 重复的 ICLR26 PDF |

## 4. 代码与实验

| 路径 | 说明 |
|---|---|
| `.server/` | 本地快照，detached `1e175b4`；只读参考（服务器已到 `6fbd468`） |
| `EXPlace/` | 上游 `main@d5d534a`；对照用 |
| `.local/repo/difftest/` | 差异测试相关（未整理） |
| 服务器 `~/EXPlace-test/EXPlace` | 正式实验代码；`cjy-test` 分支 |
| 服务器 `experiment_records/` | 归档实验记录（小体积派生 CSV + README，入库）；最新 `20261109_p12_multidesign/`（含 `analyze_post_adaptation.py`） |
| 服务器 `long_runs/` | 原始运行目录（数十 GB，不入库）；最新 `p12_multidesign_20261109/` |

> 代码目录体积大、路径被脚本引用，**本次没有移动**。

## 5. 项目文档

| 文件 | 用途 |
|---|---|
| `README.md` | 项目总览（本轮重写） |
| `DIRECTORY_INDEX.md` | 本索引 |
| `HANDOVER_2026-11-04.md` | 当前交接与 P0/P1/P2 计划（取代旧 NEXT_RUN） |
| `LOCAL_REMOTE_MAP.md` | 本地/服务器/GitHub 路径映射 |
| `.local/archive/group_meetings/2026-11-04/` | 上次组会 outline / 口播 / Q&A |

> 已归档到 `.local/archive/docs_2026-09/`：旧 `README`、`PROJECT_SUMMARY`、`QUICK_START`、`AGENT`、`EXPlace_Annotation_Plan`、`MCP_*`、`NEXT_RUN_PLAN_AND_HANDOVER`、三篇早期阅读笔记。

## 6. 建议的最终结构（未执行）

```
EXPlace/
├─ README.md / DIRECTORY_INDEX.md
├─ docs/                     # HANDOVER / LOCAL_REMOTE_MAP ...
├─ .local/papers/
│  ├─ pdf/                   # 14 篇原始 PDF
│  ├─ notes/                 # 阅读笔记
│  └─ translations_zh/       # 中文导读 + 全文翻译
├─ ppt/
│  ├─ EXPlace_组会汇报_v3/v4.pptx
│  ├─ P15_P18_revised_2026-10-29.pptx
│  ├─ build_group_meeting_ppt_v3.py
│  └─ assets/
├─ group_meeting_2026-11-19/ # 下次组会（outline + chart_data）
├─ .local/archive/group_meetings/2026-11-04/ # 上次组会 EAP 工作流
├─ .server/                 # 本地快照（不动）
├─ EXPlace/                  # 上游（不动）
└─ .local/archive/                  # 旧版/重复/一次性文件
```

> 若要执行，建议先 `git`/备份，再移动 `docs/` 与 `ppt/`；`build_group_meeting_ppt_v3.py` 里用 `os.path.dirname(__file__)` 找 `ppt_assets`，移动时要同步改路径。

## 7. 已归档清单

## research/ 实验管理层（2026-11-24 新增）

| 文件 | 作用 |
|---|---|
| `research/README.md` | 生命周期分层说明（想法 → 队列 → 账本 → 冷归档） |
| `research/QUEUE.md` | 待跑队列 + 可执行命令；含「当前在跑」任务表 |
| `research/LEDGER.md` | 实验总账：R1~R16 每个 run 的假设/配置/结果/结论 |
| `research/DESIGNS/probe_warmstart.md` | 探针 warm-start 实验设计（P / B0 / B0-uniform） |

> 分工：`.local/papers/notes/IDEA_LIBRARY.md`=未验证猜想；`research/QUEUE.md`=已设计待跑；
> `research/LEDGER.md`=已证结论；`.server/TODO.md`=要改代码的事。

### 2026-11-05（本轮）

- `.local/archive/docs_2026-09/`：旧 `README.md`、`PROJECT_SUMMARY.md`、`QUICK_START.md`、`AGENT.md`、`EXPlace_Annotation_Plan.md`、`MCP_SETUP_GUIDE.md`、`MCP_READY_TO_CONFIGURE.md`、`claude_mcp_config.json`、`NEXT_RUN_PLAN_AND_HANDOVER.md`、`DAS-MP_Reading_Summary.md`、`DDPOPlace_Reading_Summary.md`、`PPAPlace_Reading_Summary.md`
- `.local/archive/papers_workflow_2026-09/`：`.local/papers/README.md`、`CLASSIFICATION_ANALYSIS.md`、`CLEANUP_ANALYSIS.md`、`COMPLETION_REPORT.md`、`DOWNLOAD_CHECKLIST.md`、`INNOVATION_SUMMARY.md`、`MANUAL_DOWNLOAD_LINKS.md`、`ORGANIZATION_ANALYSIS.md`、`ORGANIZATION_COMPLETE.md`、`RELATIONSHIP_GRAPH.md`、`download_log.txt`、`download_papers.sh`
- `.local/archive/group_meeting_sources_2026-11-04/`：`00_BRIEF.md`、`02_OUTLINE.md`、`03_SLIDE_DRAFT.md`（已合并进 `.local/archive/group_meetings/2026-11-04/OUTLINE.md`）

### 2026-11-04（上一轮）

- `.local/archive/2026-10/EXPlace_汇报_v2_2026-10-23.pptx/.pdf`
- `.local/archive/2026-10/P16_P17_revised_2026-10-29.pptx`
- `.local/archive/build/build_group_meeting_ppt.py`、`build_group_meeting_ppt_v2.py`、`build_p16_p17.py`、`build_p14_p18.py`
- `.local/archive/papers/EXPlace_ICLR2026_duplicate.pdf`
