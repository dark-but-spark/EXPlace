# E1-B 的 superblue1 版 — 密集评估、不迁移方向（归因臂）

> 归档：`experiment_records/20261129_e1b_sb1`　run 数：3　逐 seed 行：3

> 基线：**500,858,826.7**（B0(sb1)：原始先验、3500 轮、ev200（17 次））

## 目的

sb18 上已证明 P 的收益几乎全部来自「多 8 次评估」（E1-B 264.81 vs P 265.06）。sb1 上 P 比 B0 好 5.96%（3/3 配对胜），但同样没做归因。本臂把 sb1 的评估密度与方向迁移拆开：P − 本臂 = 方向迁移净效应；本臂 − B0 = 密度净效应。

## 结果

| config | 评估次数 | 完整 run | mean best | mean final | vs 基线 | 墙钟 |
|---|---|---|---|---|---|---|
| `e1b_dense_early_25ev` | 24;25;25 | 3/3 | **475.64M** | 508.30M | -5.03% | 23673 s |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `arm_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
e1b_dense_early_25ev,superblue18,3 7 11,3,24;25;25,475644053,508295776,-5.03
```

## 完整性
全部 run 都有 SUCCESS 标记，final 有效。

## run 清单
- `long_runs/20261129_e1b_sb1_s11`
- `long_runs/20261129_e1b_sb1_s3`
- `long_runs/20261129_e1b_sb1_s7`
