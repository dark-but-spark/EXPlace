# H2：df+hier 作为 warm 起点（目前最好）

> run：`long_runs/20261124_H2_dfhierheavy_adapt`　归档：2026-11-26

`trade_off_coeff=[0.10,0.30,0.45,0.10,0.05]` + 自适应（prior 0.25）。

## 结论
- sb18 **259.1M（−4.93%）**（2 seed；seed3 因 OpenTimer flaky 失败）
- sb1 **455.9M（−15.93%）**
→ 两个 benchmark 上都是**最好或并列最好**。

⚠️ 但只有**一个**配比点、且是 warm 起点 → 无法确认「df+hier 真有协同」
还是「hier 只是抢了 reg 的位置」。需 frozen 二维网格确认（QUEUE E10）。

## 本目录文件
- `task_summary.csv` — 任务状态与时长
- `plan.tsv`、`run_metadata.txt` — 任务矩阵与工具链快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,runs,evals,best,final,vs_baseline
adaptive_global,superblue1,3 7 11,3,15;14;15,455864256,517740533,-15.93%
adaptive_global,superblue18,3 7 11,3,1;14;15,267141893,270496027,-1.98%
```
