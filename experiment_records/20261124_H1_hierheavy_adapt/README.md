# H1：hier-heavy 作为 warm 起点

> run：`long_runs/20261124_H1_hierheavy_adapt`　归档：2026-11-26

`trade_off_coeff=[0.20,0.45,0.20,0.10,0.05]` + 自适应（prior 0.25）。

## 结论
sb18 **−1.15%（269.4M）** 很差（只比基线好 3M）；sb1 **−13.60%（468.5M）** 却很好。
→ **hier 不能单独主导**；它的价值依赖电路，且需要与 df 叠加（见 H2）。

## 本目录文件
- `task_summary.csv` — 任务状态与时长
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global,superblue1,3 7 11,3,15;15;14,468463211,507359125,-13.60%
adaptive_global,superblue18,3 7 11,3,15;14;15,269409056,273799893,-1.15%
```
