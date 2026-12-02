# 目录索引（2026-12-02 更新）

> 三端（本地 / 云端 / GitHub）现在是**同一棵树**：仓库根就是工作分支 `cjy-test`。
> 以前那份 `.server/`（代码镜像）和 `.local/EXPlace`（上游快照）都已退役，
> 相关历史与合并过程见 `research/CONSOLIDATION_2026-12-02.md`。
>
> 找东西的口诀：**代码在 `src/`，实验证据在 `experiment_records/`，结论在 `research/`，
> 论文与 PPT 在 `.local/`，生成物（`long_runs/`、`OpenROAD-flow/`…）都不入库。**

---

## 1. 先看这几个入口

| 想做什么 | 打开 |
|---|---|
| **接手先读（AI/新人）** | `AGENTS.md` |
| **交接：在跑什么 + 别踩的坑** | `NEXT_AGENT.md` |
| 项目总览 / 结果表 | `README.md` |
| 待跑实验 + 在跑状态 | `research/QUEUE.md` |
| 已跑实验总账（R1~R29） | `research/LEDGER.md` |
| 单个实验族的设计 | `research/DESIGNS/*.md` |
| 代码里待办 | `TODO.md` |
| 实验管理说明 | `research/README.md` |
| 本地/云端/GitHub 路径与同步规约 | `LOCAL_REMOTE_MAP.md` |
| 三端合并与仓库瘦身的完整记录 | `research/CONSOLIDATION_2026-12-02.md` |

## 2. 代码

| 路径 | 作用 |
|---|---|
| `src/main.py` | 入口：训练循环、评估调度（`evaluation_interval` / `evaluation_trigger`）、权重同步 |
| `src/agent.py`、`src/model/` | PPO agent、CNN/actor（ResNet18 + 局部/全局双分支） |
| `src/experiments/adaptive_reward.py` | ★ 外层权重学习器（`ppa_correlation`、warm-start、opening book） |
| `src/place_env/place_env.py` | ★ 环境：5 个 mask 与奖励合成 |
| `src/problem_instance.py` | DREAMPlace + OpenTimer 评估、PPA 抽取 |
| `src/utils/` | 日志、计时隔离（`timing_isolate.py`）等 |
| `config/` | 一个实验一个 yaml；`config/e10_grid/` 是 E10 网格 |
| `script/` | 矩阵运行器、归档器、画图、探针、early-stop 回放、surrogate 拟合 |
| `tests/` | 单测（61 个，含 opening book / timing isolate / async safety） |

## 3. 实验证据与结论

| 路径 | 是什么 | 规则 |
|---|---|---|
| `experiment_records/<日期_批名>/` | 冷归档：`README.md` + `per_seed_metrics.csv` + `arm_summary.csv` + `run_metadata.txt` | 只增；由 `script/archive_queue_*.py` 生成，别手写 |
| `reports/fig_numbers/fig_numbers.json` | 所有图上的数字（`script/export_fig_numbers.py` 导出） | 禁止手写数字，画图只读这个 |
| `reports/group_meeting_*/` | 组会图（SVG 入库，PNG ignore） | 由 `script/plot_group_meeting*.py` 生成 |
| `research/LEDGER.md` | 已证结论（R 编号）+ 修正警示 | 新结论必须带运行批次 |
| `research/QUEUE.md` | 队列（P0/P1/P2、E1~E10、在跑） | 开跑前更新 |
| `research/SUMMARY_BY_DIRECTION.md`、`SYNTHESIS_*`、`REPORT_*`、`SESSION_*` | 横向汇总与当日纪要 | 改名时保留日期 |
| `surrogate_data/` | surrogate 拟合数据集 | `script/fit_surrogate_coef.py` 的输入 |

## 4. 不进 git 的东西（需要时现生成）

| 路径 | 为什么不入库 | 怎么来 |
|---|---|---|
| `.local/` | 论文 PDF、PPT 素材、历史归档（130MB） | 本地专属，根 `.gitignore` 排除 |
| `OpenROAD-flow/`（264MB → vendor 分支 126MB） | 第三方插件树，只有 13 个文件是我们的 | `script/setup_openroad_flow.sh restore`；overlay 在 `patches/openroad-flow/` |
| `long_runs/` `rl_logs/` `optimization_runs/` `comparison_runs/` `benchmarks/` `DREAMPlace/` `preprocessed_data/` | 云端结果与编译环境（云端共 ~137G） | 只在云端；只按需取 CSV/图片 |
| `hcg.lp` `vcg.lp` | DREAMPlace 每次跑都重写的约束图（各 25MB） | 2026-12-02 起停止跟踪 |
| `queue_*/*.log|*.pid|*.gpu` | 队列运行期簿记 | 机器本地 |
| `reports/*/*.png`、`initial.png`、`final.png` | 可重生成的预览图 | 跑/画图时生成 |

## 5. 归档（`.local/archive/`）

| 子目录 | 内容 |
|---|---|
| `group_meetings/` | 历次组会全套材料：`2026-11-04`、`2026-11-19`、`2026-11-26`、`2026-12-03_pre_refresh`（含 pptx 与图表脚本） |
| `docs_duplicates_20261202/` | 曾与仓库同名的 5 份文档 + `research/` 副本（去重前） |
| `reports_2026-11-27/` | 11-27 组会 PNG 与旧位置 `fig_numbers.json` |
| `incoming_20261202/` | 2026-12-02 合并时从云端取回的证据（`cloud_dirty.patch` + tar） |
| `experiment_records_snapshots/` | 单次实验目录里的数据快照（与 `surrogate_data/` 重复） |
| `unrelated_repo_difftest/` | 与本项目无关的 Verilog CPU difftest |
| `2026-09/ 2026-10/ 2026-11/ docs_2026-09/ papers*/ …` | 更早的归档 |
