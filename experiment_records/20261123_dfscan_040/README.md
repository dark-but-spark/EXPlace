# df 初始权重扫描：df=0.40

> run：`long_runs/20261123_dfscan_040`　归档：2026-11-24

warm-start 的初始 df 权重扫描，找「更利于迭代的起点」。

## 配置
`adaptive_global_e200_dfinit_df040`，`trade_off_coeff=[0.15,0.25,0.40,0.15,0.05]`，
`ppa_correlation` + `prior_strength=0.25`；superblue18 × seed 3/7/11。

## 结果（mean best / mean final）
**259,500,635（-4.79% vs 基线）** / 268,318,816

| df 初始 | mean best | vs 基线 |
|---|---|---|
| 0.33（B 臂） | 264,205,957 | -3.06% |
| **0.40** | **259,500,635** | **-4.79%** |
| 0.50 | 261,287,152 | -4.13% |

## 结论
**df=0.40 是三个初始值里最好的**，并且三个点近似单峰（0.33 → 0.40 改善，0.50 略回）。

## 数据修正说明（重要）
本目录早前一度得出「df=0.40 反而更差（266.05M）」的结论——那是**错的**：
当时 seed 7 的那次运行因 OpenTimer flaky 崩溃（exit 134），其残留的半成品
`physical_evaluations.csv` 被误计入（seed 7 的 281.8M）。删掉失败残留、用重跑结果
重算后是 **259.50M**。**以本目录 CSV 为准。**

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue18,3 7 11,259,500,635,-52.14%,268,318,816
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
