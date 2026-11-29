# E1-B — 前期密集评估、但不迁移方向（归因臂）

> 归档：`experiment_records/20261127_e1b_dense_early`　run 数：3　逐 seed 行：3

> 基线：**268,860,309.3**（B0：3500 轮、原始先验、ev200 均匀 17 次评估）

## 目的

P 臂（500 eps @ev50 探针 → 迁移方向 → 3000 eps @ev200）比 B0 好 1.4%（sb18）/ 6.0%（sb1），但分不清收益来自「前期评估密集」还是「方向迁移」。本臂把评估的**密度与位置**做成和 P 完全一致（前 500 eps 每 50 一次 = 10 次，之后每 200 一次 = 15 次，共 25 次；总轮数同为 3500），但**权重始终用原始先验、不做方向迁移**。P − 本臂 = 方向迁移的净效应；本臂 − B0 = 密度的净效应。

## 结果

| config | 评估次数 | 完整 run | mean best | mean final | vs 基线 | 墙钟 |
|---|---|---|---|---|---|---|
| `e1b_dense_early_25ev` | 25;25;25 | 3/3 | **264.81M** | 268.07M | -1.51% | 8867 s |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `arm_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
e1b_dense_early_25ev,superblue18,3 7 11,3,25;25;25,264808992,268074389,-1.51
```

## 完整性
全部 run 都有 SUCCESS 标记，final 有效。

## run 清单
- `long_runs/20261127_e1b_s11`
- `long_runs/20261127_e1b_s3`
- `long_runs/20261127_e1b_s7`
