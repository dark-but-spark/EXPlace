# 评估频率消融：eval=100

> run：`long_runs/20261122_eval100`　归档：2026-11-24

## 配置
`adaptive_global_eval100`（3000 轮，**evaluation_interval=100** → 30 次评估 / 27 次更新）；
superblue18 × seed 3/7。

## 结果
mean best = **264,938,256**，是 eval 50/100/200 三档中最好的。

## 结论
**eval=100 是甜点**：比 eval=200 好约 1.5%，比 eval=50 好且墙钟只有其一半。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue18,3 7,264,938,256,-51.14%,277,158,336
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
