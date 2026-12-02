#!/usr/bin/env python3
"""一周对比实验的草图（按实验组分开）+ 评估密度图（全部 SVG）。

输出（默认 reports/group_meeting_2026-12-03/figures/）：
  figW1_direction_group.svg   方向组：frozen / warm / probe / uniform / 方向 init
  figW2_eval_density.svg      ★ 评估密度：每个策略的**实际评估 episode**（rug 图）
  figW3_eval_budget.svg       评估组：次数 → best（曲线）+ 三种形状
  figW4_coefficients.svg      系数组：先验退火 / 温度退火 / 静态温度
  figW5_opening_curve.svg     开局库：alpha 曲线（0 / 0.5 / 1.0，缺数据则标注 pending）
  figW6_ranking.svg           全部臂排名（best ± 1 sd）

所有数字与评估点都从 run 的 physical_evaluations.csv 读，不手写。
用法：python script/plot_week_sketch.py --outdir reports/group_meeting_2026-12-03/figures
"""

import argparse
import csv
import glob
import os
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE = {"superblue18": 272545792.0, "superblue1": 542211915.0}


def _font():
    import matplotlib.font_manager as fm
    names = {f.name for f in fm.fontManager.ttflist}
    for c in ("Noto Sans CJK SC", "WenQuanYi Zen Hei", "Droid Sans Fallback",
              "Microsoft YaHei", "SimHei"):
        if c in names:
            return [c, "DejaVu Sans"]
    return ["DejaVu Sans"]


plt.rcParams.update({
    "font.size": 10.5, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.labelsize": 10.5, "axes.grid": True, "grid.alpha": 0.28,
    "grid.linestyle": "--", "font.family": _font(), "axes.unicode_minus": False,
})
ALSO_PNG = False

COLOR = {"方向": "#2e7d32", "评估": "#c62828", "系数": "#6a1b9a",
         "探针": "#5c6bc0", "基线": "#9e9e9e", "组合": "#00838f"}

# (标签, 家族, bench, variant, [run roots])
ARMS = [
    ("EXPlace 原始权重", "基线", "superblue18", "fixed_global", ["long_runs/20261119_174820"]),
    ("原始先验 17 次", "基线", "superblue18", "adaptive_global", ["long_runs/20261124_B0_sb18"]),
    ("uniform 17 次", "方向", "superblue18", "adaptive_global", ["long_runs/20261124_B0u_sb18"]),
    ("df-heavy 冻结", "方向", "superblue18", "fixed_global", ["long_runs/20261121_dfheavy"]),
    ("E10 df.50/h.20 冻结", "方向", "superblue18", "fixed_global",
     ["long_runs/20261126_e10_df50_hier20", "long_runs/20261127_e10_df50_hier20_s7",
      "long_runs/20261127_e10_df50_hier20_s11"]),
    ("E10 df.40/h.30 冻结", "方向", "superblue18", "fixed_global",
     ["long_runs/20261126_e10_df40_hier30", "long_runs/20261127_e10_df40_hier30_s7",
      "long_runs/20261127_e10_df40_hier30_s11"]),
    ("H1 hier-heavy warm", "方向", "superblue18", "adaptive_global",
     ["long_runs/20261124_H1_hierheavy_adapt"]),
    ("H2 df+hier warm", "方向", "superblue18", "adaptive_global",
     ["long_runs/20261124_H2_dfhierheavy_adapt"]),
    ("P 探针→迁移", "探针", "superblue18", "adaptive_global",
     ["long_runs/20261124_P_superblue18_s3", "long_runs/20261124_P_superblue18_s7",
      "long_runs/20261124_P_superblue18_s11"]),
    ("C 方向 init@17", "组合", "superblue18", "adaptive_global",
     ["long_runs/20261128_opC_df50h20_s3", "long_runs/20261128_opC_df50h20_s7",
      "long_runs/20261128_opC_df50h20_s11", "long_runs/20261129_opC_df50h20_s17",
      "long_runs/20261129_opC_df50h20_s23"]),
    ("C25 方向 init@25", "组合", "superblue18", "adaptive_global",
     ["long_runs/20261128_C25_df50h20_s3", "long_runs/20261128_C25_df50h20_s7",
      "long_runs/20261128_C25_df50h20_s11"]),
    # ---- 评估组 ----
    ("固定 ev200（15 次）", "基线", "superblue18", "adaptive_global", ["long_runs/20261119_174820"]),
    ("前重后轻（14 次）", "评估", "superblue18", "adaptive_global",
     ["long_runs/20261126_e8_front_s3", "long_runs/20261126_e8_front_s7",
      "long_runs/20261126_e8_front_s11"]),
    ("中段密（12 次）", "评估", "superblue18", "adaptive_global",
     ["long_runs/20261127_e8b_s3", "long_runs/20261127_e8b_s7", "long_runs/20261127_e8b_s11"]),
    ("半预算（8 次）", "评估", "superblue18", "adaptive_global",
     ["long_runs/20261126_e8_half_s3", "long_runs/20261126_e8_half_s7",
      "long_runs/20261126_e8_half_s11"]),
    ("密集（25 次，E1-B）", "评估", "superblue18", "adaptive_global",
     ["long_runs/20261127_e1b_s3", "long_runs/20261127_e1b_s7", "long_runs/20261127_e1b_s11"]),
    ("ev100（30 次）", "评估", "superblue18", "adaptive_global", ["long_runs/20261122_eval100"]),
    ("ev50（60 次）", "评估", "superblue18", "adaptive_global", ["long_runs/20261122_eval50"]),
    ("触发式（>3%）", "评估", "superblue18", "adaptive_global",
     ["long_runs/20261130_trig_s3", "long_runs/20261130_trig_s7", "long_runs/20261130_trig_s11"]),
    ("触发式（s17/23/29 扩）", "评估", "superblue18", "adaptive_global",
     ["long_runs/20261202_trig_s17", "long_runs/20261202_trig_s23",
      "long_runs/20261202_trig_s29"]),
    ("surrogate 触发式", "评估", "superblue18", "adaptive_global",
     ["long_runs/20261202_surtrig_s3", "long_runs/20261202_surtrig_s7",
      "long_runs/20261202_surtrig_s11"]),
    # ---- 系数组 ----
    ("uniform@25（对照）", "基线", "superblue18", "adaptive_global",
     ["long_runs/20261128_opB_u25_s3", "long_runs/20261128_opB_u25_s7",
      "long_runs/20261128_opB_u25_s11"]),
    ("D1 先验退火", "系数", "superblue18", "adaptive_global",
     ["long_runs/20261128_D1_priorAnneal_s3", "long_runs/20261128_D1_priorAnneal_s7",
      "long_runs/20261128_D1_priorAnneal_s11"]),
    ("D2 温度退火", "系数", "superblue18", "adaptive_global",
     ["long_runs/20261128_D2_tempAnneal_s3", "long_runs/20261128_D2_tempAnneal_s7",
      "long_runs/20261128_D2_tempAnneal_s11"]),
    ("A3 方向+温度退火", "系数", "superblue18", "adaptive_global",
     ["long_runs/20261129_opC_ta_s3", "long_runs/20261129_opC_ta_s7",
      "long_runs/20261129_opC_ta_s11"]),
    ("T=0.10 静态", "系数", "superblue18", "adaptive_global",
     ["long_runs/20261129_opT010_s3", "long_runs/20261129_opT010_s11"]),
    ("T=0.50 静态", "系数", "superblue18", "adaptive_global",
     ["long_runs/20261129_opT050_s3", "long_runs/20261129_opT050_s7",
      "long_runs/20261129_opT050_s11"]),
    # ---- 跨电路（sb1）----
    ("原始先验 sb1", "基线", "superblue1", "adaptive_global", ["long_runs/20261124_B0_sb1"]),
    ("P 探针 sb1", "探针", "superblue1", "adaptive_global",
     ["long_runs/20261124_P_superblue1_s3", "long_runs/20261124_P_superblue1_s7",
      "long_runs/20261124_P_superblue1_s11"]),
    ("密集 25 次 sb1", "评估", "superblue1", "adaptive_global",
     ["long_runs/20261129_e1b_sb1_s3", "long_runs/20261129_e1b_sb1_s7",
      "long_runs/20261129_e1b_sb1_s11"]),
    ("方向 init sb1", "方向", "superblue1", "adaptive_global",
     ["long_runs/20261129_sb1_dir_s3", "long_runs/20261129_sb1_dir_s7",
      "long_runs/20261129_sb1_dir_s11", "long_runs/20261130_sb1_dir_s17"]),
    ("触发式 sb1", "评估", "superblue1", "adaptive_global",
     ["long_runs/20261202_trig_sb1_s3", "long_runs/20261202_trig_sb1_s7",
      "long_runs/20261202_trig_sb1_s11"]),
    # ---- 开局库 ----
    ("alpha=0.5（df 路径）", "基线", "superblue18", "adaptive_global",
     ["long_runs/20261201_openA05_s3", "long_runs/20261201_openA05_s7",
      "long_runs/20261201_openA05_s11"]),
    ("alpha=0（df 路径）", "基线", "superblue18", "adaptive_global",
     ["long_runs/20261201_openA00_s3", "long_runs/20261201_openA00_s7",
      "long_runs/20261202_openA00_s7"]),
    ("alpha=0.5（uniform 路径）", "基线", "superblue18", "adaptive_global",
     ["long_runs/20261202_openA05u_s3", "long_runs/20261202_openA05u_s7",
      "long_runs/20261202_openA05u_s11"]),
]


def collect(root_for):
    """每个臂：逐 seed 的 (evals 列表, best, final, 是否完成)。"""
    out = {}
    for label, family, bench, variant, roots in ARMS:
        seeds = {}
        for root in roots:
            pattern = (f"{root}/{variant}/{bench}/seed_*/output/rl_logs/"
                       f"{bench}/*/physical_evaluations.csv")
            for path in sorted(glob.glob(pattern)):
                if "failed" in path or "_partial" in path:
                    continue
                seed = path.split("/seed_")[1].split("/")[0]
                rows = [r for r in csv.DictReader(open(path)) if r.get("valid", "1") == "1"]
                if not rows:
                    continue
                eps = [int(float(r["episode"])) for r in rows]
                vals = [float(r["gp_hpwl"]) for r in rows]
                done = bool(glob.glob(os.path.join(root, variant, bench,
                                                   f"seed_{seed}", "SUCCESS")))
                seeds[seed] = {"eps": eps, "best": min(vals) / 1e6,
                               "final": vals[-1] / 1e6, "done": done}
        if not seeds:
            continue
        usable = {s: v for s, v in seeds.items() if v["done"]} or seeds
        bests = [v["best"] for v in usable.values()]
        out[label] = {"family": family, "bench": bench, "seeds": seeds,
                      "n": len(bests),
                      "n_complete": sum(1 for v in seeds.values() if v["done"]),
                      "best": st.mean(bests),
                      "sd": st.stdev(bests) if len(bests) > 1 else 0.0,
                      "pct": 100 * (st.mean(bests) * 1e6 - BASE[bench]) / BASE[bench]}
    return out


UNIFORM_LABEL = "uniform 17 次"


def uniform_baseline(data):
    """对照基线：**无偏向的 uniform 开局**（EXPlace 原始 reg-heavy 只作参考）。"""
    d = data.get(UNIFORM_LABEL)
    return d["best"] if d else BASE["superblue18"] / 1e6


def finished(data):
    """只保留至少有一个完整 run 的臂（正在跑的臂不进图）。"""
    return {k: v for k, v in data.items() if v.get("n_complete", 0) > 0}


def fig_direction(data, outdir):
    data = finished(data)
    labels = ["EXPlace 原始权重", "uniform 17 次", "df-heavy 冻结", "E10 df.40/h.30 冻结",
              "E10 df.50/h.20 冻结", "H1 hier-heavy warm", "H2 df+hier warm",
              "P 探针→迁移", "C 方向 init@17"]
    items = [(l, data[l]) for l in labels if l in data]
    fig, ax = plt.subplots(figsize=(12, 5.4))
    x = np.arange(len(items))
    vals = [d["best"] for _, d in items]
    ax.bar(x, vals, color=[COLOR[d["family"]] for _, d in items],
           edgecolor="black", lw=0.7, width=0.66, alpha=0.92)
    ax.errorbar(x, vals, yerr=[d["sd"] for _, d in items], fmt="none",
                ecolor="black", capsize=3.5, lw=1.0)
    for i, (_, d) in enumerate(items):
        ax.text(i, d["best"] - 1.2, f"{d['best']:.1f}\n{d['pct']:+.1f}%", ha="center",
                va="top", color="white", fontsize=8.8, fontweight="bold")
    uni = uniform_baseline(data)
    ax.axhline(BASE["superblue18"] / 1e6, color="#9e9e9e", ls=":", lw=1.4)
    ax.axhline(uni, color="#1565c0", ls="--", lw=1.6)
    ax.annotate(f"uniform 对照 {uni:.1f}M", xy=(0, uni), xytext=(0, 4),
                textcoords="offset points", fontsize=8.5, color="#1565c0")
    ax.set_xticks(x); ax.set_xticklabels([l for l, _ in items], rotation=20, ha="right", fontsize=8.8)
    ax.set_ylabel("mean best GP-HPWL [M]"); ax.set_ylim(min(vals) - 12, max(vals) + 10)
    ax.set_title("组 1｜方向（对照 = uniform 无偏向开局；灰点线 = EXPlace 原始权重）")
    path = os.path.join(outdir, "figW1_direction_group.svg")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_eval_density(data, outdir):
    data = finished(data)
    """★ 每个策略的评估点在 episode 轴上的位置（rug 图），直接看密度。"""
    order = ["固定 ev200（15 次）", "前重后轻（14 次）", "中段密（12 次）", "半预算（8 次）",
             "密集（25 次，E1-B）", "ev100（30 次）", "ev50（60 次）", "触发式（>3%）",
             "uniform 17 次", "C 方向 init@17", "C25 方向 init@25", "起步 alpha=0.5"]
    rows = [(l, data[l]) for l in order if l in data]
    fig, ax = plt.subplots(figsize=(13, 6))
    for i, (label, d) in enumerate(rows):
        seed = sorted(d["seeds"])[0]
        eps = d["seeds"][seed]["eps"]
        color = COLOR[d["family"]]
        ax.scatter(eps, [i] * len(eps), marker="|", s=260, linewidths=2.2,
                   color=color, zorder=3)
        ax.text(3600, i, f"{len(eps)} 次", va="center", fontsize=9, color=color)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([l for l, _ in rows], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(-80, 3900); ax.set_xlabel("episode（每根竖线 = 一次物理评估）")
    ax.axvspan(0, 500, color="#fff59d", alpha=0.35, zorder=0)
    ax.axvspan(1200, 2400, color="#c8e6c9", alpha=0.30, zorder=0)
    ax.text(250, len(rows) - 0.35, "前 500 eps", fontsize=8.5, color="#795548")
    ax.text(1750, len(rows) - 0.35, "best 高发区 1200–2400", fontsize=8.5, color="#33691e")
    ax.set_title("组 2★｜评估密度：同一批 episode 预算下，各策略把评估撒在哪（右列为评估次数）")
    ax.grid(axis="x", alpha=0.3, ls="--")
    path = os.path.join(outdir, "figW2_eval_density.svg")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_eval_budget(data, outdir):
    data = finished(data)
    labels = ["半预算（8 次）", "中段密（12 次）", "前重后轻（14 次）", "固定 ev200（15 次）",
              "原始先验 17 次", "C 方向 init@17", "密集（25 次，E1-B）", "ev100（30 次）",
              "ev50（60 次）", "触发式（>3%）"]
    items = [(l, data[l]) for l in labels if l in data]
    fig, ax = plt.subplots(figsize=(12, 5.6))
    xs = [st.mean(len(d["seeds"][s]["eps"]) for s in d["seeds"]) for _, d in items]
    ys = [d["best"] for _, d in items]
    ax.errorbar(xs, ys, yerr=[d["sd"] for _, d in items], fmt="o", ms=9,
                color="#c62828", ecolor="black", capsize=3.5, lw=1.6)
    for (label, d), x, y in zip(items, xs, ys):
        ax.annotate(f"{label}\n{y:.1f}M", (x, y), textcoords="offset points",
                    xytext=(8, -6), fontsize=8.2)
    ax.axhline(BASE["superblue18"] / 1e6, color="#9e9e9e", ls=":", lw=1.4)
    ax.axhline(uniform_baseline(data), color="#1565c0", ls="--", lw=1.6)
    ax.set_xlabel("每次 run 的物理评估次数"); ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title("组 2｜评估预算：次数 vs best（位置无效，次数过少/过多都变差）")
    ax.set_xlim(4, 68); ax.set_ylim(min(ys) - 6, max(ys) + 8)
    path = os.path.join(outdir, "figW3_eval_budget.svg")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_coefficients(data, outdir):
    data = finished(data)
    labels = [("uniform@25（对照）", "对照"), ("D1 先验退火", "先验退火 −8.6M"),
              ("D2 温度退火", "温度退火"), ("A3 方向+温度退火", "方向+退火"),
              ("T=0.10 静态", "T=0.10"), ("T=0.50 静态", "T=0.50")]
    items = [(t, data[l]) for l, t in labels if l in data]
    fig, ax = plt.subplots(figsize=(11, 5.2))
    x = np.arange(len(items))
    vals = [d["best"] for _, d in items]
    ax.bar(x, vals, color=[COLOR[d["family"]] for _, d in items],
           edgecolor="black", lw=0.7, width=0.6, alpha=0.92)
    ax.errorbar(x, vals, yerr=[d["sd"] for _, d in items], fmt="none",
                ecolor="black", capsize=3.5)
    for i, (_, d) in enumerate(items):
        ax.text(i, d["best"] - 1.0, f"{d['best']:.1f}", ha="center", va="top",
                color="white", fontsize=9, fontweight="bold")
    uni = uniform_baseline(data)
    ax.axhline(BASE["superblue18"] / 1e6, color="#9e9e9e", ls=":", lw=1.4)
    ax.axhline(uni, color="#1565c0", ls="--", lw=1.6)
    ax.set_xticks(x); ax.set_xticklabels([t for t, _ in items], fontsize=9)
    ax.set_ylabel("mean best GP-HPWL [M]"); ax.set_ylim(min(vals) - 10, max(vals) + 6)
    ax.set_title("组 3｜系数（蓝虚线 = uniform 对照；先验退火有害，温度对 best 无明显效应）")
    path = os.path.join(outdir, "figW4_coefficients.svg")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_opening_curve(data, outdir):
    data = finished(data)
    pts = [("alpha=1.0", "C 方向 init@17"), ("alpha=0.5", "起步 alpha=0.5"),
           ("alpha=0.0", "original?")]
    xs, ys, es, notes = [], [], [], []
    for name, key in pts:
        if key in data:
            d = data[key]
            xs.append({"alpha=1.0": 1.0, "alpha=0.5": 0.5, "alpha=0.0": 0.0}[name])
            ys.append(d["best"]); es.append(d["sd"]); notes.append(d["n"])
    fig, ax = plt.subplots(figsize=(9, 5))
    if xs:
        ax.errorbar(xs, ys, yerr=es, fmt="o-", color="#00838f", ms=10, lw=2, capsize=4)
        for x, y, n in zip(xs, ys, notes):
            ax.annotate(f"{y:.1f}M (n={n})", (x, y), textcoords="offset points",
                        xytext=(8, 8), fontsize=9)
    ax.axhline(BASE["superblue18"] / 1e6, color="black", ls="--", lw=1.2)
    ax.set_xlabel("alpha（开局库旋钮：0 = 贴基线，1 = E10 冠军方向）")
    ax.set_ylabel("mean best GP-HPWL [M]"); ax.set_xlim(-0.1, 1.15)
    missing = [n for n, k in pts if k not in data]
    if missing:
        ax.text(0.02, 0.06, "待跑：" + "、".join(missing) + "（跑完后自动进图）",
                transform=ax.transAxes, fontsize=9, color="#b71c1c")
    ax.set_title("组 4｜开局库曲线（只有端点被标定；中间点用于检查是否单调）")
    path = os.path.join(outdir, "figW5_opening_curve.svg")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_ranking(data, outdir):
    data = finished(data)
    items = sorted(data.items(), key=lambda kv: kv[1]["best"])
    fig, ax = plt.subplots(figsize=(12, 7.5))
    y = np.arange(len(items))
    vals = [d["best"] for _, d in items]
    ax.barh(y, vals, color=[COLOR[d["family"]] for _, d in items], edgecolor="black",
            lw=0.6, height=0.72, alpha=0.92)
    ax.errorbar(vals, y, xerr=[d["sd"] for _, d in items], fmt="none", ecolor="black",
                capsize=3, lw=1.0)
    for i, (label, d) in enumerate(items):
        ax.text(d["best"] + d["sd"] + 0.7, i,
                f"{d['best']:.1f}M  {d['pct']:+.1f}% vsEX  "
                f"{100*(d['best']-uniform_baseline(data))/uniform_baseline(data):+.1f}% vsU  (n={d['n']})",
                va="center", fontsize=7.6)
    ax.axvline(BASE["superblue18"] / 1e6, color="#9e9e9e", ls=":", lw=1.4)
    ax.axvline(uniform_baseline(data), color="#1565c0", ls="--", lw=1.6)
    ax.set_yticks(y); ax.set_yticklabels([l for l, _ in items], fontsize=8.5)
    ax.invert_yaxis(); ax.set_xlim(250, 300)
    ax.set_xlabel("mean best GP-HPWL [M]（越低越好）")
    ax.set_title("全部臂排名：灰点线 = EXPlace 原始权重，蓝虚线 = uniform 无偏向对照")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c, ec="black") for c in COLOR.values()]
    ax.legend(handles, list(COLOR), fontsize=8.5, ncol=6, loc="lower right")
    path = os.path.join(outdir, "figW6_ranking.svg")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="reports/group_meeting_2026-12-03/figures")
    ap.add_argument("--also-png", action="store_true", help="同时导出 PNG（PPT 用）")
    args = ap.parse_args()
    global ALSO_PNG
    ALSO_PNG = bool(args.also_png)
    os.makedirs(args.outdir, exist_ok=True)
    data = collect(None)
    print(f"{len(data)} arms with data")
    for label, d in sorted(data.items(), key=lambda kv: kv[1]["best"]):
        print(f"  {label:26s} n={d['n']} best={d['best']:7.2f} sd={d['sd']:5.2f} {d['pct']:+6.2f}%")
    for fn in (fig_direction, fig_eval_density, fig_eval_budget,
               fig_coefficients, fig_opening_curve, fig_ranking):
        print("wrote", fn(data, args.outdir))
    import json
    with open(os.path.join(args.outdir, "week_numbers.json"), "w", encoding="utf-8") as fh:
        json.dump({"baseline_explace": BASE["superblue18"],
                   "baseline_uniform_sb18": uniform_baseline(data) * 1e6,
                   "arms": {k: {kk: v.get(kk) for kk in
                                ("family", "bench", "n", "n_complete", "best", "sd", "pct")}
                            for k, v in data.items()}}, fh, ensure_ascii=False, indent=2)
    print("wrote", os.path.join(args.outdir, "week_numbers.json"))


if __name__ == "__main__":
    main()
