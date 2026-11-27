# E8 — 评估调度（前重后轻 14 次 / 半预算 8 次）

> 归档：`experiment_records/20261126_e8_eval_schedule`　run 数：6　逐 seed 行：6

> 基线：**268,860,309.3**（fixed-200 固定间隔 15 次评估（A 臂））

## 目的

已有数据显示 best 的 90% 增益在 ep~2200 就拿到、eval=50 反而比 eval=100 差，所以「均匀撒 15 次」大概率不是最优排布。两臂与 fixed-200 控制臂同配置、同先验，只改 `evaluation_schedule`。

## 结果

| config | 评估次数 | mean best | mean final | vs 控制臂 | 墙钟 |
|---|---|---|---|---|---|
| `e8_frontloaded_14ev` | 14;14;14 | **274.35M** | 281.96M | +2.04% | 6356 s |
| `e8_halfbudget_8ev` | 6;8;6 | **281.77M** | 283.45M | +4.80% | 8293 s |

## 本目录文件
- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟
- `arm_summary.csv` — 本族汇总表（见上表）
- `run_metadata.txt` — 归档时的工具链 / git 快照

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
e8_frontloaded_14ev,superblue18,3 7 11,3,14;14;14,274351925,281960832,2.04
e8_halfbudget_8ev,superblue18,3 7 11,3,6;8;6,281774133,283447360,4.8
```

## run 清单
- `long_runs/20261126_e8_front_s11`
- `long_runs/20261126_e8_front_s3`
- `long_runs/20261126_e8_front_s7`
- `long_runs/20261126_e8_half_s11`
- `long_runs/20261126_e8_half_s3`
- `long_runs/20261126_e8_half_s7`
