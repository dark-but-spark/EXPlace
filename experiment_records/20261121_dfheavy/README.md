# df-heavy 冻结方向（superblue18，C 臂）

> run：`long_runs/20261121_dfheavy`　归档：2026-11-24

把从自适应学到并冻结的 df-heavy 方向当作**固定**权重，检验「方向本身」的价值。

## 配置
`adaptive_global_e200_dfheavy`，`trade_off_coeff=[0.19,0.29,0.33,0.14,0.05]`，
以 `fixed_global` 运行（权重全程冻结）；superblue18 × seed 3/7/11。

## 结果
| 臂 | mean best | vs 基线 |
|---|---|---|
| fixed_global 原始 `[0.45,0.2,0.15,0.15]` | 272,545,792 | — |
| df-heavy 冻结 | **264,892,555** | **-2.81%** |

## 结论
仅改变方向（不引入任何在线机制）即可拿到 ~2.8% 收益 → **方向本身就有价值**。

## 注意
seed 11 首次运行因 OpenTimer flaky 崩溃（`nlohmann::json parse_error`，exit 134）失败，
`RESUME=1` 补跑成功；`task_summary.csv` 保留了失败行以留痕。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
fixed_global,superblue18,3 7 11,264,892,555,-51.15%,272,320,027
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
