# 跨 benchmark（superblue3）

> run：`long_runs/20261122_superblue3`　归档：2026-11-24

补第三个 benchmark，检验自适应收益是否随设计难度变化。

## 配置
`adaptive_global_e200`；superblue3 × seed 3/7/11；`fixed_global` / `adaptive_global`。

## 结果
| 臂 | mean best |
|---|---|
| fixed_global | 689,318,357 |
| adaptive_global | **667,323,008（-3.19%）** |

## 结论
收益随设计难度递增：superblue18 -1.35%（3 seed）→ superblue3 **-3.19%** → superblue1 **-7.17%**。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue3,3 7 11,667,323,008,+144.85%,671,952,384
fixed_global,superblue3,3 7 11,689,318,357,+152.92%,717,154,987
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
