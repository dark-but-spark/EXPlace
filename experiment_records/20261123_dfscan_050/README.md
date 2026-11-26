# df 初始权重扫描：df=0.50

> run：`long_runs/20261123_dfscan_050`　归档：2026-11-24

## 配置
`adaptive_global_e200_dfinit_df050`，`trade_off_coeff=[0.10,0.20,0.50,0.15,0.05]`，
`ppa_correlation` + `prior_strength=0.25`；superblue18 × seed 3/7/11。

## 结果
mean best = 261,287,152（**-4.13%** vs 基线）/ mean final 274,668,533。

## 结论
优于 df=0.33（-3.06%）但略逊于 df=0.40（-4.79%）。
说明「df 初始并非越高越好」，存在最优点。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue18,3 7 11,261,287,152,-51.81%,274,668,533
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
