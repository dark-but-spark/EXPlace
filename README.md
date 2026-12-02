# EXPlace — 可学习奖励权重 / PPA 对齐

> 基于 EXPlace（ICLR 2026）的宏布局强化学习，目标是让奖励信号与评估标签对齐真实 PPA。
> **当前状态（2026-11-16）**：**P1-1 的 Tier-2（OpenROAD post-GRT）已跑通**，产出首个标签（`bp_fe` post-GRT TNS −75.59 / WNS −0.27）；OpenTimer 段错误根因已定位但决定不打补丁。

## 一句话现状

EXPlace 的瓶颈不在策略网络，而在**奖励信号**与**评估标签**。`step+γ=1` 已排除折扣混杂，P1-2 多电路实验又显示**权重学习的收益不可跨电路复现**，因此现在只剩一个关键问题：**评估标签本身可不可信（label fidelity）**。

## 先看这几个入口

| 想做什么 | 打开 |
|---|---|
| **新 agent 交接（先读）** | [`HANDOVER_2026-11-04.md`](HANDOVER_2026-11-04.md) |
| **目录总览** | [`DIRECTORY_INDEX.md`](DIRECTORY_INDEX.md) |
| **下次组会 outline** | [`group_meeting_2026-11-19/OUTLINE.md`](group_meeting_2026-11-19/OUTLINE.md) |
| 上次组会材料 | `.local/archive/group_meetings/2026-11-04/` |
| 最新主 deck（18 页） | `EXPlace_组会汇报_v4_2026-11-04.pptx` |
| 论文中文导读（14 篇） | [`.local/papers/translations_zh/00_INDEX.md`](.local/papers/translations_zh/00_INDEX.md) |
| 论文全文翻译 | [`.local/papers/translations_zh/full/`](.local/papers/translations_zh/full/) |

## 目录结构

```
EXPlace/                              # 仓库根 = GitHub cjy-test = 云端工作区
├─ README.md / DIRECTORY_INDEX.md     # 入口与索引
├─ AGENTS.md / NEXT_AGENT.md          # 给 agent 的状态书与交接
├─ LOCAL_REMOTE_MAP.md                # 本地/云端/GitHub 路径映射
├─ src/ config/ script/ tests/        # 代码与配置
├─ experiment_records/ reports/       # 实验档案（每批 README + CSV）与图
├─ research/                          # QUEUE / LEDGER / DESIGNS / 会话纪要
├─ patches/                           # DREAMPlace 补丁 + OpenROAD-flow overlay
├─ .local/                           # 本地专属（gitignore）
│  ├─ papers/                         # PDF + 中文导读/全文翻译
│  ├─ ppt_assets/                     # 组会配图
│  └─ archive/                        # 历史材料（组会 deck、旧文档、一次性数据）
└─ OpenROAD-flow/                     # 不入库，需要时 script/setup_openroad_flow.sh restore
```

## 当前关键结果

| 结果 | 数值 | 口径 |
|---|---|---|
| 主结果 sb18 4×3 | adaptive_global GP 退化 **0.08%**、TNS **5.26%** | 单设计、3 seeds、1500 ep、pre-strict-legality |
| **Tier-2 首个标签（新）** | `bp_fe` post-GRT **TNS −75.59 / WNS −0.27 ns**；post-DRT −103.89 / −0.29 | 600 ep 布局；需 CORE_AREA 内缩 + `ROUTING_LAYER_ADJUSTMENT=0.13`；非 DRC-clean |
| **P1-2 跨电路（新）** | **adaptive 未复现优势**：best TNS 5 胜/7 负（p=0.77）；仅 WNS 10 胜/2 负（p=0.039） | sb1+sb3、6 seeds、post-adaptation 窗口、非 signoff |
| adaptive_step best TNS | **-123.88**（`step+γ=1`，3 seeds 均值） | 回溯 checkpoint，非最终模型；final TNS -190.56 |
| adaptive_global final TNS | **-148.02**，GP 回归 0.08% | 最稳定；峰值 TNS -141.61 |
| 24 任务合法性矩阵 | 24/24 SUCCESS；sb18 **60/60**；sb4 **47/60** | 50 ep 仅正确性 |
| 单元测试 | **58/58** | 含 async safety + reward_discount_gamma |

> 所有“PPA”结论均为 **post-placement timing surrogate（GP-HPWL/TNS/WNS）**，不是 signoff。

## 下一步（优先级）

1. **构造真正的质量跨度**（当前最关键）：checkpoint 采样只有 2.9% 的 `gp_hpwl` 跨度，必须主动生成劣质布局（短训练 20–50 ep / `halo`、`core_area_block` 配置扫描 / 宏位置扰动），才能做 label fidelity。工具已就绪：`EXPLACE_DUMP_EVAL_DEF`、`batch_stratified.sh`、`extract_labels.py`。
2. **label fidelity（P1-1 本体）**：跨度问题解决后抽 20–30 个 placement（每电路 best/median/worst），跑 Tier-2，算**分电路 Spearman + Fisher z**。ρ<0.4 就停止权重学习。
3. **多电路补 superblue18 对照**：把 sb18 并入同一 6-seed 口径，确认「不复现」不是 seed 数差异造成。
4. ~~`step+γ=1` 控制组~~ ✅ 已完成：折扣与粒度是两个独立因素。
5. ~~sb4 合法性~~ ⏸ 决定暂不修；~~OpenTimer 段错误~~ ✅ 已定位，决定不打补丁（保留争议 + 重跑）。

详见 [`HANDOVER_2026-11-04.md`](HANDOVER_2026-11-04.md)。

## 归档说明

早期“构思/设计阶段”文档（原 README/PROJECT_SUMMARY/QUICK_START/AGENT）、论文下载/分类流程文档、以及组会被合并的 outline 源文件均已移入 [`.local/archive/`](.local/archive/)，其中内容以本 README、`DIRECTORY_INDEX.md`、`.local/papers/translations_zh/` 为准。
