# E10 — (df × hier) 冻结网格（seed 3 筛 + top-3 补 seed 7/11）

> 归档：`experiment_records/20261126_e10_grid`　run 数：17　逐 seed 行：17

> 基线：**272,545,792.0**（fixed_global 原始权重，3 seed（R1））

## 目的

为「heavy 方向策略 v2」的第一步：`reward_weight_mode: fixed` 冻结权重，只改 (df, hier) 剂量，得到**没有 corr 内生、没有起点漂移**的方向地形图。权重构造：`wire=0.15`、`port=0.05`、`reg = 0.95 - df - hier - 0.15`；因此 `df=0.50,hier=0.30` 会使 reg=0（退化）而被排除，网格是 11 格不是 12 格。

## 结果

| df | hier | reg | seeds | best | final | vs 基线 | gap |
|---|---|---|---|---|---|---|---|
| 0.50 | 0.20 | 0.10 | 3 7 11 | **260.28M** | 272.94M | -4.50% | +4.9% |
| 0.40 | 0.30 | 0.10 | 3 7 11 | **264.05M** | 272.09M | -3.12% | +3.0% |
| 0.30 | 0.20 | 0.30 | 3 | **264.80M** | 284.20M | -2.84% | +7.3% |
| 0.50 | 0.10 | 0.20 | 3 | **266.08M** | 266.08M | -2.37% | +0.0% |
| 0.40 | 0.20 | 0.20 | 3 7 11 | **267.14M** | 274.08M | -1.98% | +2.6% |
| 0.40 | 0.10 | 0.30 | 3 | **269.07M** | 271.69M | -1.27% | +1.0% |
| 0.30 | 0.30 | 0.20 | 3 | **269.16M** | 276.85M | -1.24% | +2.9% |
| 0.20 | 0.10 | 0.50 | 3 | **272.40M** | 284.06M | -0.05% | +4.3% |
| 0.20 | 0.30 | 0.30 | 3 | **272.75M** | 284.71M | +0.07% | +4.4% |
| 0.30 | 0.10 | 0.40 | 3 | **273.65M** | 283.69M | +0.40% | +3.7% |
| 0.20 | 0.20 | 0.40 | 3 | **274.76M** | 274.96M | +0.81% | +0.1% |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `grid_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
e10_grid/e10_fixed_df50_hier20,superblue18,3 7 11,1,15;15;15,260275771,272944085,-4.5
e10_grid/e10_fixed_df40_hier30,superblue18,3 7 11,1,15;15;15,264051435,272094885,-3.12
e10_grid/e10_fixed_df30_hier20,superblue18,3,1,15,264797680,284201984,-2.84
e10_grid/e10_fixed_df50_hier10,superblue18,3,1,15,266079488,266079488,-2.37
e10_grid/e10_fixed_df40_hier20,superblue18,3 7 11,1,14;15;15,267141099,274081157,-1.98
e10_grid/e10_fixed_df40_hier10,superblue18,3,1,15,269074592,271693888,-1.27
e10_grid/e10_fixed_df30_hier30,superblue18,3,1,15,269163264,276850624,-1.24
e10_grid/e10_fixed_df20_hier10,superblue18,3,1,15,272396800,284060544,-0.05
e10_grid/e10_fixed_df20_hier30,superblue18,3,1,15,272749312,284713408,0.07
e10_grid/e10_fixed_df30_hier10,superblue18,3,1,15,273645248,283688928,0.4
e10_grid/e10_fixed_df20_hier20,superblue18,3,1,15,274760960,274964480,0.81
```

## 完整性
全部 run 都有 SUCCESS 标记，final 有效。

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
- `long_runs/20261127_e10_df40_hier20_s11`
- `long_runs/20261127_e10_df40_hier20_s7`
- `long_runs/20261127_e10_df40_hier30_s11`
- `long_runs/20261127_e10_df40_hier30_s7`
- `long_runs/20261127_e10_df50_hier20_s11`
- `long_runs/20261127_e10_df50_hier20_s7`
