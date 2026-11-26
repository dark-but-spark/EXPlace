# 评估频率消融：eval=50

> run：`long_runs/20261122_eval50`　归档：2026-11-24

检验「更密的物理评估能否带来更好结果」。

## 配置
`adaptive_global_eval50`（3000 轮，**evaluation_interval=50** → 60 次评估 / 57 次更新）；
superblue18 × seed 3/7。对照组 `20261122_eval100`、`20261119_rank_penalty_e200`（eval=200）。

## 结果（seed 3/7 mean best）
| 评估间隔 | mean best |
|---|---|
| **50** | 267,214,472 |
| 100 | **264,938,256** |
| 200 | 268,967,296 |

## 结论
- **eval=50 不如 eval=100**，且墙钟翻倍（评估开销反超训练本身）。
- 原因：高频评估 → 观测窗口短 → 秩相关噪声大。实测 eval=50 的 seed3 在 ep450 时
  df=0.535（接近收敛），跑到 ep3000 却回落到 0.411。
- seed 7 期间 OpenTimer flaky 崩溃一次，`RESUME=1` 补跑。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue18,3 7,267,214,472,-50.72%,274,514,704
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
