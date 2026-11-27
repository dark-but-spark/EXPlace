# E10 — (df x hier) frozen grid, seed 3

> 归档：`experiment_records/20261126_e10_grid`　run 数：11　逐 seed 行：11

> 基线：**272,545,792.0**（fixed_global 原始权重，3 seed（R1））

## 目的

为「heavy 方向策略 v2」的第一步：`reward_weight_mode: fixed` 冻结权重，只改 (df, hier) 剂量，得到**没有 corr 内生、没有起点漂移**的方向地形图。权重构造：`wire=0.15`、`port=0.05`、`reg = 0.95 - df - hier - 0.15`；因此 `df=0.50,hier=0.30` 会使 reg=0（退化）而被排除，网格是 11 格不是 12 格。

## 结果

| df | hier | reg | best | final | vs 基线 | gap |
|---|---|---|---|---|---|---|
| 0.40 | 0.30 | 0.10 | **263.36M** | 273.92M | -3.37% | +4.0% |
| 0.50 | 0.20 | 0.10 | **264.08M** | 279.59M | -3.11% | +5.9% |
| 0.40 | 0.20 | 0.20 | **264.11M** | 271.52M | -3.10% | +2.8% |
| 0.30 | 0.20 | 0.30 | **264.80M** | 284.20M | -2.84% | +7.3% |
| 0.50 | 0.10 | 0.20 | **266.08M** | 266.08M | -2.37% | +0.0% |
| 0.40 | 0.10 | 0.30 | **269.07M** | 271.69M | -1.27% | +1.0% |
| 0.30 | 0.30 | 0.20 | **269.16M** | 276.85M | -1.24% | +2.9% |
| 0.20 | 0.10 | 0.50 | **272.40M** | 284.06M | -0.05% | +4.3% |
| 0.20 | 0.30 | 0.30 | **272.75M** | 284.71M | +0.07% | +4.4% |
| 0.30 | 0.10 | 0.40 | **273.65M** | 283.69M | +0.40% | +3.7% |
| 0.20 | 0.20 | 0.40 | **274.76M** | 274.96M | +0.81% | +0.1% |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `grid_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
e10_grid/e10_fixed_df40_hier30,superblue18,3,1,15,263360736,273915968,-3.37
e10_grid/e10_fixed_df50_hier20,superblue18,3,1,15,264076320,279590208,-3.11
e10_grid/e10_fixed_df40_hier20,superblue18,3,1,14,264109072,271515712,-3.1
e10_grid/e10_fixed_df30_hier20,superblue18,3,1,15,264797680,284201984,-2.84
e10_grid/e10_fixed_df50_hier10,superblue18,3,1,15,266079488,266079488,-2.37
e10_grid/e10_fixed_df40_hier10,superblue18,3,1,15,269074592,271693888,-1.27
e10_grid/e10_fixed_df30_hier30,superblue18,3,1,15,269163264,276850624,-1.24
e10_grid/e10_fixed_df20_hier10,superblue18,3,1,15,272396800,284060544,-0.05
e10_grid/e10_fixed_df20_hier30,superblue18,3,1,15,272749312,284713408,0.07
e10_grid/e10_fixed_df30_hier10,superblue18,3,1,15,273645248,283688928,0.4
e10_grid/e10_fixed_df20_hier20,superblue18,3,1,15,274760960,274964480,0.81
```

## run 清单
- `long_runs/20261126_e10_df20_hier10`
- `long_runs/20261126_e10_df20_hier20`
- `long_runs/20261126_e10_df20_hier30`
- `long_runs/20261126_e10_df30_hier10`
- `long_runs/20261126_e10_df30_hier20`
- `long_runs/20261126_e10_df30_hier30`
- `long_runs/20261126_e10_df40_hier10`
- `long_runs/20261126_e10_df40_hier20`
- `long_runs/20261126_e10_df40_hier30`
- `long_runs/20261126_e10_df50_hier10`
- `long_runs/20261126_e10_df50_hier20`
