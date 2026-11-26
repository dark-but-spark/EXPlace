# 长训练 10000 轮（权重是否收敛）

> run：`long_runs/20261122_ep10000`　归档：2026-11-24

检验 3000 轮的权重是否已收敛。

## 配置
`adaptive_global_e200_long`（**10000 轮**，eval=200，原始初始权重）；superblue18 × seed 3/7/11。

## 结果
- 收敛值：`reg≈0.10-0.15`、`hier≈0.12-0.17`、`df≈0.49-0.60`、`wire≈0.12-0.14`。
- `corr_reg` 稳定 -0.36~-0.45；`corr_df` 稳定 +0.15~+0.39。

## 结论
- **3000 轮远未收敛**（df 只到 0.33-0.55 且仍在漂），收敛点 df 更高。
- 但**方向（df↑ reg↓）始终不变**。
- seed 7 期间因 OpenTimer flaky 崩溃一次，`RESUME=1` 补跑。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue18,3 7 11,266,823,264,-50.79%,277,059,712
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
