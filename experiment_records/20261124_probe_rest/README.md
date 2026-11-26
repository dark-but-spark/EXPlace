# 探针（500 轮 / ev50）—— sb18 seed 11 + sb1 3 seed

> run：`long_runs/20261124_probe_rest`　归档：2026-11-26

补齐探针覆盖：sb18 seed 11 + superblue1 seed 3/7/11。

## 结论（关键）
| bench | seed | 相关性排序 | corr(df) | 判断 |
|---|---|---|---|---|
| sb18 | 11 | df > wire > hier > reg | +0.818？ | 与 s3/s7 一致 |
| sb1 | 3 | wire > df > reg > hier | +0.207 | 与 sb18 相反 |
| sb1 | 7 | 全部为负/近零 | −0.012 | **无方向** |
| sb1 | 11 | hier > df > wire > reg | +0.818 | hier 主导 |

→ **sb18 探针可靠、sb1 不可靠**（7 次观测不足以定方向）。
决定：不做 cherry-pick，sb1 照跑（让数据说话）。

## 本目录文件
- `task_summary.csv` — 任务状态与时长
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global,superblue1,3 7 11,3,10;10;10,536271339,544155307,-1.10%
adaptive_global,superblue18,3 7 11,3,10;10;10,276354624,280114389,+1.40%
```
