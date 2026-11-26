# B0-uniform：3500 轮 + 四维等权起点（真·无方向）

> run：`long_runs/20261124_B0u_sb18`　归档：2026-11-26

对照组：起点 `[0.2375 x4, 0.05]`（四个 mask 等权），**自适应仍开着**（prior=uniform）。

## 结论（重要）
- best **264.6M（−2.91%）**，而 EXPlace 原始（reg-heavy）272.5M → **去掉 reg 主导即可得 −2.9%**；
- 终点权重自己漂到 df=0.493 → **learner 有「df 吸引子」**；
- 但 final 274.0M、best→final 退化 +9.4M（df 方向只有 +4.1M）→ 有方向还能守住末段。

## 本目录文件
- `task_summary.csv` — 任务状态与时长
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global,superblue18,3 7 11,3,17;17;17,264628149,273982581,-2.91%
```
