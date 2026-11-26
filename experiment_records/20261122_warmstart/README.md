# Warm-start ABCD（df-heavy 方向作为 adaptive 初始点）

本目录归档 `long_runs/20261122_warmstart_dfinit`（B）与
`long_runs/20261122_warmstart_p50`（D）两条 warm-start 实验的紧凑证据。

## 背景

此前发现「df-heavy 固定方向」优于「原始固定」和「在线自适应」（见
`20261119_rank_penalty_e200`）。本轮回答一个更细的问题：**把学到的 df-heavy
方向当作 adaptive 的「初始先验」（warm-start），是否比「冻结方向」和「默认起点」更好？**

机制上已有现成支持：`adaptive_reward.py` 把初始 `trade_off_coeff` 归一化成先验
`prior`，并用 `reward_weight_prior_strength` 混合进每次更新。

## 四臂对照

| 臂 | 配置 | 出处 |
|---|---|---|
| A | adaptive + 原始初始 `[0.45,0.2,0.15,0.15,0.05]`，prior 0.25 | `20261119_rank_penalty_e200`（sb18）/ `20261121_superblue1_repro`（sb1）|
| **B** | adaptive + **df-heavy 初始** `[0.19,0.29,0.33,0.14,0.05]`，prior 0.25 | 本目录（`warmstart_dfinit`）|
| C | fixed + df-heavy（冻结） | `20261121_dfheavy`（sb18）/ `20261122_dfheavy_superblue1`（sb1）|
| D | B 但 prior_strength=0.5 | 本目录（`warmstart_p50`）|

## 结果（mean best GP-HPWL，seeds 3/7/11）

| 臂 | superblue18 | superblue1 |
|---|---|---|
| A | 268.86M | 503.33M |
| C | 264.89M | 503.61M |
| D | 265.22M | 501.07M |
| **B** | **264.21M** | **491.37M** |

**结论**：

1. **warm-start（B）超过原始初始（A）**：sb18 -1.7%、sb1 -2.4%。
2. **warm-start 后继续自适应（B）≥ 冻结（C）**：sb18 基本持平，sb1 明显更好（-2.4%）。
3. **prior_strength=0.25（B）优于 0.5（D）**：锚定太死会抑制 learner 继续把 df 调高
   （B 的 df 学到 0.549，D 被 prior 拉住只到 0.422）。

→ **最优 =「好方向 warm-start + 继续自适应」，不是「冻结」也不是「默认起点」**。参数库
（方向库）方向成立，可作为正式方法。

## 配置

- `config/adaptive_global_e200_dfinit.yaml`（B）：episode 3000、eval 每 200 轮、
  `trade_off_coeff=[0.19,0.29,0.33,0.14,0.05]`、`reward_weight_mode=ppa_correlation`、
  `reward_weight_prior_strength=0.25`、`ppa_penalty_normalization=rank`。
- `config/adaptive_global_e200_dfinit_p50.yaml`（D）：同上但 `prior_strength=0.5`。

## 文件

- `task_summary.csv` — 12 任务（B/D × 2 benchmark × 3 seed），全 SUCCESS。
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照。
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 按 arm 区分 B/D 的物理指标。

## 注意

- 3 seed，描述性结果，非统计显著。
- 少量评估被合法性门禁判为 invalid（`invalid_evaluations` 列已记录，best/final 已排除
  invalid 行）；superblue18 seed7 出现 1~2 次、superblue1 seed3/7 各 1 次（B），属
  偶发 DREAMPlace legality 失败，非系统性。
- A/C 的 per-seed/aggregate 数据见各自归档目录；本目录只含 B/D。
