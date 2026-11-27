# E3 — superblue1 的 uniform 对照

> 归档：`experiment_records/20261126_e3_sb1_uniform`　run 数：3　逐 seed 行：3

> 基线：**500,858,826.7**（B0 臂：原始先验、3500 轮、ev200（等预算对照））

## 目的

sb18 上 P 臂(265.1) 与 uniform(264.6) 打平，说明 P 的收益可能只是「逃出 reg 主导」；sb1 当时缺 uniform 对照，无法消歧。本实验把这块补齐。

## 结果

| run | seeds | best | final | vs B0 | 完整 |
|---|---|---|---|---|---|
| **合计** | 3 7 11 | **495.04M** | 473.66M | -1.16% | 2/3 完整 |
| `20261126_sb1_unif_s3` | 3 | **450.36M** | 487.56M | -10.08% | ✅ |
| `20261126_sb1_unif_s11` | 11 | **459.75M** | 459.75M | -8.21% | ✅ |
| `20261126_sb1_unif_s7` | 7 | **575.01M** | —（未跑完） | +14.80% | ⚠️ partial |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `arm_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global_base3500_uniform,superblue1,3,1,17,450364896,487558528,-10.08
adaptive_global_base3500_uniform,superblue1,11,1,17,459752096,459752096,-8.21
adaptive_global_base3500_uniform,superblue1,7,1,14,575007232,,14.8
```

## 完整性
⚠️ 下列 run **没有 SUCCESS**（崩溃/被中断），因此 **final 不可用**；它们的 `best` 仍然有效（best 是中断前已观测到的最小值，只会偏大不会偏小）：

- `20261126_sb1_unif_s7` seed 7：只跑到 14 次评估（best 在 ep1200），缺尾部评估

## run 清单
- `long_runs/20261126_sb1_unif_s11`
- `long_runs/20261126_sb1_unif_s3`
- `long_runs/20261126_sb1_unif_s7`
