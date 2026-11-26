# df-heavy 冻结的出样本验证（superblue1）

> run：`long_runs/20261122_dfheavy_superblue1`　归档：2026-11-24

关键验证：df-heavy 方向是在 superblue18 上学出来的，拿到 **superblue1** 上是否仍然有效？

## 配置
同 `20261121_dfheavy`（df-heavy 冻结），benchmark 换 superblue1。

## 结果
| 臂 | mean best | vs 基线 |
|---|---|---|
| fixed_global 原始（sb1） | 542,211,915 | — |
| df-heavy 冻结（sb1） | **503,609,579** | **-7.12%** |

## 结论
**出样本验证通过**：方向跨 benchmark 可迁移。这是「df-heavy 不是过拟合」
的关键证据。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
fixed_global,superblue1,3 7 11,503,609,579,-7.12%,540,659,307
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
