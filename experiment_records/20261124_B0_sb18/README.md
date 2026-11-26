# B0 臂：3500 轮 + EXPlace 原始初始（无探针）

> run：`long_runs/20261124_B0_sb18`　归档：2026-11-26

探针策略的对照臂：总预算 3500 eps、evaluation_interval 200（17 次评估）、
初始权重 = EXPlace 原始，`reward_weight_mode=ppa_correlation`。

## 关键观察
与 A 臂（同初始、3000 轮）的 best **逐位相同**（268,860,309）→ 说明该配置下
best 在 3000 轮前就已定格，多跑 500 轮无收益。

## 本目录文件
- `task_summary.csv` — 任务状态与时长
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global,superblue18,3 7 11,3,17;17;17,268860309,278526976,-1.35%
```
