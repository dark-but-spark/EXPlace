# 跨 benchmark 复现（superblue1）

> run：`long_runs/20261121_superblue1_repro`　归档：2026-11-24

验证 `df` 的正相关是否跨 benchmark 成立，并检验自适应权重在更大设计上的收益。

## 配置
`adaptive_global_e200`（3000 轮，eval=200，rank penalty）；variants
`fixed_global` / `adaptive_global`；superblue1 × seed 3/7/11；`EXECUTION_MODE=legacy`。

## 结果（mean best / mean final GP-HPWL）
| 臂 | best | final |
|---|---|---|
| fixed_global（基线） | 542,211,915 | 559,944,107 |
| adaptive_global | **503,331,019（-7.17%）** | 529,879,509 |

## 结论
- 自适应在 superblue1 上收益 **-7.17%**，远大于 superblue18 的 -1.35%。
- 学到相关性：`df` +0.68~+0.89（更强）、`hier` +0.62~+0.74、**`reg` 翻正 +0.25~+0.62**。
- **修正**：`reg` 不是「一致为负」，而是**符号随 benchmark 变化**。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue1,3 7 11,503,331,019,-7.17%,529,879,509
fixed_global,superblue1,3 7 11,542,211,915,-0.00%,559,944,107
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
