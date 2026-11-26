# 探针（500 轮 / ev50）—— sb18 seed 3,7

> run：`long_runs/20261124_probe_sb18`　归档：2026-11-26

sd18 上最早的两个探针，用来验证「500 轮能不能定出方向」。

## 配置
`adaptive_global_probe500`：episode 500、evaluation_interval 50（10 次评估）、
`reward_weight_mode=ppa_correlation`、初始权重 = EXPlace 原始 `[.45,.20,.15,.15]`。

## 结论
两个 seed 的相关系数排序**一致**（df > wire > hier > reg）：
seed3 corr(df)=+0.954、seed7 +0.442；seed3 探出的 df 权重 0.557 与 15000 轮收敛值 0.604 只差 0.05。

→ **500 轮即可恢复出接近收敛的方向**（至少 sb18 上）。

## 本目录文件
- `task_summary.csv` — 任务状态与时长
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global,superblue18,3 7,2,10;10,272245472,277885120,-0.11%
```
