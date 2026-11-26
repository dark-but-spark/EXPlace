# P 臂（探针 warm-start）— sb18 seed 3

> run：`long_runs/20261124_P_superblue18_s3`　归档：2026-11-26

单 seed 的 P 臂：500 轮探针方向 → 3000 轮 warm-start（总预算 3500，与 B0 对齐）。

> 注：该任务目录下有一次**失败残留**（`rl_logs/.../20261125_110511`，无 physical_evaluations.csv）
> 已从统计中排除，仅保留成功的那次（15 次评估）。

## 本目录文件
- `task_summary.csv` — 任务状态与时长
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global,superblue18,3,1,15,265044688,267364128,-2.75%
```
