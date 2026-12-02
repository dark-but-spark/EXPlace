# 方向 init 的跨电路检验（sb1，用 sb18 的 E10 冠军方向）

> 归档：`experiment_records/20261129_sb1_direction`　run 数：3　逐 seed 行：3

> 基线：**500,858,826.7**（B0(sb1)：原始 reg-heavy 先验、3500 轮、ev200（17 次））

## 目的

唯一大杠杆「起点方向」只在 sb18 上验证过。本族把 sb18 的 E10 冠军方向`[.10,.20,.50,.15,.05]` 直接搬到 sb1（同为 17 次评估、3500 轮），用来判断方向是**可跨电路迁移的配方**还是**电路特异的产物**。

## 结果

| config | 评估次数 | 完整 run | mean best | mean final | vs 基线 | 墙钟 |
|---|---|---|---|---|---|---|
| `op_df50h20_17` | 17;17;17 | 3/3 | **471.12M** | 525.80M | -5.94% | 18356 s |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `arm_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
op_df50h20_17,superblue18,3 7 11,3,17;17;17,471121312,525800576,-5.94
```

## 完整性
全部 run 都有 SUCCESS 标记，final 有效。

## run 清单
- `long_runs/20261129_sb1_dir_s11`
- `long_runs/20261129_sb1_dir_s3`
- `long_runs/20261129_sb1_dir_s7`
