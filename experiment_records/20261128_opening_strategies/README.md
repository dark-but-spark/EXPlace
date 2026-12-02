# 开局参数策略（初始点 x 评估次数 x 退火）

> 归档：`experiment_records/20261128_opening_strategies`　run 数：32　逐 seed 行：32

> 基线：**268,860,309.3**（B0：EXPlace 原始 reg-heavy 先验 `[.45,.20,.15,.15]`、3500 轮、ev200（17 次））

## 目的

把「初始点 / 评估次数 / 系数退火」当成开局策略的三个可调杠杆。核心对照：reg-heavy@17=268.86、uniform@17=264.63、reg-heavy@25=264.81 ⇒ 换好先验与多 8 次评估等值（~4.2M），要判断二者是可加还是替代，以及好初始点下评估能省到几次（A=10 次、B=25 次、C=E10 方向@17、C25=方向@25）。

## 结果

| config | 评估次数 | 完整 run | mean best | mean final | vs 基线 | 墙钟 |
|---|---|---|---|---|---|---|
| `opC_t050` | 17;17;17;16;17 | 5/5 | **258.95M** | 269.36M | -3.68% | 8941 s |
| `op_df50h20_17_ta` | 17;15;17 | 3/3 | **259.87M** | 270.64M | -3.34% | 7095 s |
| `opC_t100` | 17;17;7 | 2/3 | **260.12M** | 272.41M | -3.25% | 9844 s |
| `op_df50h20_17` | 17;17;17;17;17 | 5/5 | **261.54M** | 273.46M | -2.72% | 8770 s |
| `op_u25` | 25;25;25 | 3/3 | **263.44M** | 279.58M | -2.02% | 9355 s |
| `op_u25_tempAnneal` | 24;25;25 | 3/3 | **264.29M** | 273.27M | -1.70% | 12826 s |
| `opC_t010` | 16;13;17;17 | 3/4 | **265.69M** | 274.55M | -1.18% | 9121 s |
| `op_u10` | 10;10;10 | 3/3 | **269.99M** | 274.55M | +0.42% | 8134 s |
| `op_u25_priorAnneal` | 25;24;25 | 3/3 | **271.99M** | 278.44M | +1.16% | 15531 s |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `arm_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
opC_t050,superblue18,3 7 11 17 23,5,17;17;17;16;17,258953245,269359184,-3.68
op_df50h20_17_ta,superblue18,3 7 11,3,17;15;17,259868613,270640891,-3.34
opC_t100,superblue18,3 7 11,3,17;17;7,260117872,272407200,-3.25
op_df50h20_17,superblue18,3 7 11 17 23,5,17;17;17;17;17,261536928,273462576,-2.72
op_u25,superblue18,3 7 11,3,25;25;25,263441611,279577291,-2.02
op_u25_tempAnneal,superblue18,3 7 11,3,24;25;25,264285915,273270240,-1.7
opC_t010,superblue18,3 7 11 29,4,16;13;17;17,265691904,274551637,-1.18
op_u10,superblue18,3 7 11,3,10;10;10,269991200,274545349,0.42
op_u25_priorAnneal,superblue18,3 7 11,3,25;24;25,271989056,278439051,1.16
```

## 完整性
⚠️ 下列 run **没有 SUCCESS**（崩溃/被中断），因此 **final 不可用**；它们的 `best` 仍然有效（best 是中断前已观测到的最小值，只会偏大不会偏小）：

- `20261129_opT010_s7` seed 7：只跑到 13 次评估（best 在 ep1000），缺尾部评估
- `20261129_opT100_s11` seed 11：只跑到 7 次评估（best 在 ep1200），缺尾部评估

## run 清单
- `long_runs/20261128_D1_priorAnneal_s11`
- `long_runs/20261128_D1_priorAnneal_s3`
- `long_runs/20261128_D1_priorAnneal_s7`
- `long_runs/20261128_D2_tempAnneal_s11`
- `long_runs/20261128_D2_tempAnneal_s3`
- `long_runs/20261128_D2_tempAnneal_s7`
- `long_runs/20261128_opA_u10_s11`
- `long_runs/20261128_opA_u10_s3`
- `long_runs/20261128_opA_u10_s7`
- `long_runs/20261128_opB_u25_s11`
- `long_runs/20261128_opB_u25_s3`
- `long_runs/20261128_opB_u25_s7`
- `long_runs/20261128_opC_df50h20_s11`
- `long_runs/20261128_opC_df50h20_s3`
- `long_runs/20261128_opC_df50h20_s7`
- `long_runs/20261129_opC_df50h20_s17`
- `long_runs/20261129_opC_df50h20_s23`
- `long_runs/20261129_opC_ta_s11`
- `long_runs/20261129_opC_ta_s3`
- `long_runs/20261129_opC_ta_s7`
- `long_runs/20261129_opT010_s11`
- `long_runs/20261129_opT010_s29`
- `long_runs/20261129_opT010_s3`
- `long_runs/20261129_opT010_s7`
- `long_runs/20261129_opT050_s11`
- `long_runs/20261129_opT050_s17`
- `long_runs/20261129_opT050_s23`
- `long_runs/20261129_opT050_s3`
- `long_runs/20261129_opT050_s7`
- `long_runs/20261129_opT100_s11`
- `long_runs/20261129_opT100_s3`
- `long_runs/20261129_opT100_s7`
