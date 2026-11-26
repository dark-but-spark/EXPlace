# 补 seed 17/23/29（superblue18）

> run：`long_runs/20261122_seeds172329`　归档：2026-11-24

把 superblue18 的 seed 从 3 个扩到 6 个，检验自适应收益是否稳健。

## 配置
`adaptive_global_e200`；superblue18 × seed 17/23/29；`fixed_global` / `adaptive_global`。

## 结果
| 臂 | seed 17/23/29 mean best | 6 seed（3/7/11/17/23/29）mean best |
|---|---|---|
| fixed_global | 278,938,507 | 275,742,149 |
| adaptive_global | 279,897,536 | **274,378,923** |

## 结论（重要，需如实报告）
- 在**新增的 3 个 seed 上自适应反而略差**（279.90M vs 278.94M）。
- 合并 6 seed 后，自适应的优势从 3 seed 时的 **-1.35% 缩小到 -0.49%**。
- → 「自适应收益随 seed 增多变弱」，不能写成统计显著。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue18,17 23 29,279,897,536,-48.38%,290,866,944
fixed_global,superblue18,17 23 29,278,938,507,-48.56%,287,778,976
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
