# 长训练 15000 轮（收敛确认）

> run：`long_runs/20261123_ep15000`　归档：2026-11-24

在 warm-start（df-heavy 初始）基础上跑 15000 轮，确认权重收敛点。

## 配置
`adaptive_global_dfinit_ep15000`（df-heavy 初始 + **15000 轮**，eval=200）；
superblue18 × seed 3/7。

## 结果
| 臂 | mean best | mean final |
|---|---|---|
| 同配置 3000 轮（B 臂, seed 3/7） | 264,619,888 | 267,418,384 |
| **15000 轮** | **262,348,944（-0.86%）** | **265,047,472** |

df 权重轨迹（seed3）：ep0 0.330 → ep2000 0.498 → ep6000 **0.614** → ep15000 0.604。

## 结论
- **ep6000~8000 后进入平台**，之后 7000 轮权重基本不变。
- 3000 轮确实没跑够（漏掉 ~0.86% 收益，且 final 退化更多）。
- 只有 seed 3/7，**需补 seed 11** 才能与 3 seed 组公平比较。

## 本目录文件
- `task_summary.csv` — 任务状态与时长（含失败行留痕）
- `plan.tsv` — 任务矩阵
- `run_metadata.txt` — 工具链/工作区快照
- `per_seed_metrics.csv`、`aggregate_metrics.csv` — 由 `script/summarize_experiment.py` 生成

## 机器可读汇总
```
variant,benchmark,seeds,mean_best_gp_hpwl,vs_baseline,mean_final_gp_hpwl
adaptive_global,superblue18,3 7,262,348,944,-51.62%,265,047,472
```

基线：`fixed_global` + EXPlace 原始权重 `[0.45,0.20,0.15,0.15,0.05]`
（sb18 272,545,792 / sb1 542,211,915）。
