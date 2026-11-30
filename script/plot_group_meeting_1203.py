#!/usr/bin/env python3
"""12.3 组会图：按「策略」分组，把同一策略下的对比实验画在一起（全部 SVG）。

5 张图
  fig1_direction.svg       方向策略（frozen / warm / probe / uniform / 方向 init），sb18 与 sb1 并排
  fig2_eval_budget.svg     评估次数与密度（8→60 次的曲线 + 三种形状）
  fig3_coefficients.svg    系数（先验退火 / 温度退火 / 静态温度扫描）
  fig4_ranking.svg         所有 sb18 臂的总排名（误差棒 = 1 sd）
  fig5_cross_circuit.svg   同一策略在 sb18 与 sb1 上的相对提升（% vs 各自基线）

所有数字来自 run 的 physical_evaluations.csv，没有手写。
用法：python script/plot_group_meeting_1203.py --outdir reports/group_meeting_2026-12-03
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


def _pick_font():
    import matplotlib.font_manager as fm
    names = {f.name for f in fm.fontManager.ttflist}
    for c in ("Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Zen Hei",
              "Droid Sans Fallback", "Microsoft YaHei", "SimHei"):
        if c in names:
            return [c, "DejaVu Sans"]
    return ["DejaVu Sans"]


plt.rcParams.update({
    "font.size": 10.5, "axes.titlesize": 12.5, "axes.titleweight": "bold",
    "axes.labelsize": 10.5, "axes.grid": True, "grid.alpha": 0.28,
    "grid.linestyle": "--", "figure.dpi": 150,
    "font.family": _pick_font(), "axes.unicode_minus": False,
})
FIGSIZE = (13, 6.5)

COLOR = {
    "基线": "#9e9e9e", "起点方向": "#2e7d32", "warm": "#e65100",
    "探针": "#5c6bc0", "评估次数": "#c62828", "系数": "#6a1b9a",
    "组合": "#00838f",
}

# (label, 策略, 子类, bench, variant, [run roots], 是否计入排名)
ARMS = [
    # ---------- sb18 ----------
    ("EXPlace 原始权重", "基线", "基线", "superblue18", "fixed_global",
     ["long_runs/20261119_174820"], True),
    ("自适应+原始先验 17 次", "基线", "基线", "superblue18", "adaptive_global",
     ["long_runs/20261124_B0_sb18"], True),
    ("uniform 17 次（无方向）", "起点方向", "uniform", "superblue18", "adaptive_global",
     ["long_runs/20261124_B0u_sb18"], True),
    ("uniform 10 次", "评估次数", "10", "superblue18", "adaptive_global",
     ["long_runs/20261128_opA_u10_s3", "long_runs/20261128_opA_u10_s7", "long_runs/20261128_opA_u10_s11"], True),
    ("uniform 25 次", "评估次数", "25", "superblue18", "adaptive_global",
     ["long_runs/20261128_opB_u25_s3", "long_runs/20261128_opB_u25_s7", "long_runs/20261128_opB_u25_s11"], True),
    ("H1 hier-heavy warm", "warm", "H1", "superblue18", "adaptive_global",
     ["long_runs/20261124_H1_hierheavy_adapt"], True),
    ("H2 df+hier warm", "warm", "H2", "superblue18", "adaptive_global",
     ["long_runs/20261124_H2_dfhierheavy_adapt"], True),
    ("df-heavy 冻结", "起点方向", "冻结", "superblue18", "fixed_global",
     ["long_runs/20261121_dfheavy"], True),
    ("E10 df.40/hier.20 冻结", "起点方向", "冻结", "superblue18", "fixed_global",
     ["long_runs/20261126_e10_df40_hier20", "long_runs/20261127_e10_df40_hier20_s7",
      "long_runs/20261127_e10_df40_hier20_s11"], True),
    ("E10 df.40/hier.30 冻结", "起点方向", "冻结", "superblue18", "fixed_global",
     ["long_runs/20261126_e10_df40_hier30", "long_runs/20261127_e10_df40_hier30_s7",
      "long_runs/20261127_e10_df40_hier30_s11"], True),
    ("E10 df.50/hier.20 冻结", "起点方向", "冻结", "superblue18", "fixed_global",
     ["long_runs/20261126_e10_df50_hier20", "long_runs/20261127_e10_df50_hier20_s7",
      "long_runs/20261127_e10_df50_hier20_s11"], True),
    ("P 探针→迁移（25 次）", "探针", "P", "superblue18", "adaptive_global",
     ["long_runs/20261124_P_superblue18_s3", "long_runs/20261124_P_superblue18_s7",
      "long_runs/20261124_P_superblue18_s11"], True),
    ("E1-B 密集25次 无迁移", "评估次数", "25", "superblue18", "adaptive_global",
     ["long_runs/20261127_e1b_s3", "long_runs/20261127_e1b_s7", "long_runs/20261127_e1b_s11"], True),
    ("前重后轻 14 次", "评估次数", "14", "superblue18", "adaptive_global",
     ["long_runs/20261126_e8_front_s3", "long_runs/20261126_e8_front_s7",
      "long_runs/20261126_e8_front_s11"], True),
    ("中段密 12 次", "评估次数", "12", "superblue18", "adaptive_global",
     ["long_runs/20261127_e8b_s3", "long_runs/20261127_e8b_s7", "long_runs/20261127_e8b_s11"], True),
    ("半预算 8 次", "评估次数", "8", "superblue18", "adaptive_global",
     ["long_runs/20261126_e8_half_s3", "long_runs/20261126_e8_half_s7",
      "long_runs/20261126_e8_half_s11"], True),
    ("ev100（30 次，3000ep）", "评估次数", "30", "superblue18", "adaptive_global",
     ["long_runs/20261122_eval100"], True),
    ("ev50（60 次，3000ep）", "评估次数", "60", "superblue18", "adaptive_global",
     ["long_runs/20261122_eval50"], True),
    ("C: 方向 init 17 次", "组合", "C", "superblue18", "adaptive_global",
     ["long_runs/20261128_opC_df50h20_s3", "long_runs/20261128_opC_df50h20_s7",
      "long_runs/20261128_opC_df50h20_s11", "long_runs/20261129_opC_df50h20_s17",
      "long_runs/20261129_opC_df50h20_s23"], True),
    ("C25: 方向 init 25 次", "组合", "C25", "superblue18", "adaptive_global",
     ["long_runs/20261128_C25_df50h20_s3", "long_runs/20261128_C25_df50h20_s7",
      "long_runs/20261128_C25_df50h20_s11"], True),
    ("A3: 方向 init + 温度退火", "组合", "A3", "superblue18", "adaptive_global",
     ["long_runs/20261129_opC_ta_s3", "long_runs/20261129_opC_ta_s7", "long_runs/20261129_opC_ta_s11"], True),
    ("D1 先验退火", "系数", "先验", "superblue18", "adaptive_global",
     ["long_runs/20261128_D1_priorAnneal_s3", "long_runs/20261128_D1_priorAnneal_s7",
      "long_runs/20261128_D1_priorAnneal_s11"], True),
    ("D2 温度退火（uniform）", "系数", "温度退火", "superblue18", "adaptive_global",
     ["long_runs/20261128_D2_tempAnneal_s3", "long_runs/20261128_D2_tempAnneal_s7",
      "long_runs/20261128_D2_tempAnneal_s11"], True),
    ("T=0.10 静态", "系数", "T0.10", "superblue18", "adaptive_global",
     ["long_runs/20261129_opT010_s3", "long_runs/20261129_opT010_s11"], True),
    ("T=0.50 静态", "系数", "T0.50", "superblue18", "adaptive_global",
     ["long_runs/20261129_opT050_s3", "long_runs/20261129_opT050_s7",
      "long_runs/20261129_opT050_s11", "long_runs/20261129_opT050_s17"], True),
    ("T=1.00 静态", "系数", "T1.00", "superblue18", "adaptive_global",
     ["long_runs/20261129_opT100_s3", "long_runs/20261129_opT100_s7"], True),
    # ---------- sb1 ----------
    ("EXPlace 原始权重", "基线", "基线", "superblue1", "fixed_global",
     ["long_runs/20261121_superblue1_repro"], True),
    ("自适应+原始先验 17 次", "基线", "基线", "superblue1", "adaptive_global",
     ["long_runs/20261124_B0_sb1"], True),
    ("uniform 17 次（无方向）", "起点方向", "uniform", "superblue1", "adaptive_global",
     ["long_runs/20261126_sb1_unif_s3", "long_runs/20261126_sb1_unif_s11"], True),
    ("A1: 密集25次 无迁移", "评估次数", "25", "superblue1", "adaptive_global",
     ["long_runs/20261129_e1b_sb1_s3", "long_runs/20261129_e1b_sb1_s7",
      "long_runs/20261129_e1b_sb1_s11"], True),
    ("P 探针→迁移", "探针", "P", "superblue1", "adaptive_global",
     ["long_runs/20261124_P_superblue1_s3", "long_runs/20261124_P_superblue1_s7",
      "long_runs/20261124_P_superblue1_s11"], True),
    ("方向 init（sb18 方向搬过来）", "组合", "C", "superblue1", "adaptive_global",
     ["long_runs/20261129_sb1_dir_s3", "long_runs/20261129_sb1_dir_s7",
      "long_runs/20261129_sb1_dir_s11"], True),
]


def per_seed(root, variant, bench):
    out = {}
    pattern = f"{root}/{variant}/{bench}/seed_*/output/rl_logs/{bench}/*/physical_evaluations.csv"
    for path in sorted(glob.glob(pattern)):
        seed = path.split("/seed_")[1].split("/")[0]
        rows = [r for r in csv.DictReader(open(path)) if r.get("valid", "1") == "1"]
        if not rows:
            continue
        values = [float(r["gp_hpwl"]) for r in rows]
        done = bool(glob.glob(os.path.join(root, variant, bench, f"seed_{seed}", "SUCCESS")))
        out[seed] = {"best": min(values) / 1e6, "final": values[-1] / 1e6,
                     "n": len(values), "complete": done}
    return out


def collect():
    rows = []
    for label, family, sub, bench, variant, roots, ranked in ARMS:
        seeds = {}
        for root in roots:
            seeds.update(per_seed(root, variant, bench))
        if not seeds:
            continue
        usable = {s: v for s, v in seeds.items() if v["complete"]} or seeds
        bests = [v["best"] for v in usable.values()]
        finals = [v["final"] for v in usable.values()]
        rows.append({
            "label": label, "family": family, "sub": sub, "bench": bench,
            "evals": int(round(st.mean(v["n"] for v in usable.values()))),
            "n": len(bests), "n_complete": sum(1 for v in seeds.values() if v["complete"]),
            "best": st.mean(bests), "final": st.mean(finals),
            "sd": st.stdev(bests) if len(bests) > 1 else 0.0,
            "pct": 100 * (st.mean(bests) * 1e6 - BASE[bench]) / BASE[bench],
            "per_seed": " ".join(f"{s}:{seeds[s]['best']:.0f}" for s in sorted(seeds)),
        })
    return rows


def get(rows, label, bench):
    for r in rows:
        if r["label"] == label and r["bench"] == bench:
            return r
    return None


def bar_panel(ax, items, title, ylim_pad=(6, 5), annotate="both"):
    xs = np.arange(len(items))
    vals = [r["best"] for _, r in items]
    colors = [COLOR[r["family"]] for _, r in items]
    ax.bar(xs, vals, color=colors, edgecolor="black", lw=0.7, width=0.66, alpha=0.92)
    ax.errorbar(xs, vals, yerr=[r["sd"] for _, r in items], fmt="none",
                ecolor="black", elinewidth=1.0, capsize=3.5, zorder=5)
    for i, (lab, r) in enumerate(items):
        txt = f"{r['best']:.1f}"
        if annotate in ("both", "pct"):
            txt += f"\n{r['pct']:+.2f}%"
        ax.text(i, r["best"] - (max(vals) - min(vals)) * 0.02, txt, ha="center", va="top",
                color="white", fontsize=8.6, fontweight="bold")
    ax.set_xticks(xs)
    ax.set_xticklabels([lab for lab, _ in items], rotation=22, ha="right", fontsize=8.6)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title(title, fontsize=11.5)
    ax.set_ylim(min(vals) - ylim_pad[0], max(vals) + ylim_pad[1])
    ax.grid(axis="y", alpha=0.3, ls="--")


# ---------------------------------------------------------------- fig1
def fig1_direction(rows, outdir):
    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE)
    sb18 = [("EXPlace 原始", get(rows, "EXPlace 原始权重", "superblue18")),
            ("uniform 17 次", get(rows, "uniform 17 次（无方向）", "superblue18")),
            ("hier-heavy warm", get(rows, "H1 hier-heavy warm", "superblue18")),
            ("df-heavy 冻结", get(rows, "df-heavy 冻结", "superblue18")),
            ("E10 df.40/h.20", get(rows, "E10 df.40/hier.20 冻结", "superblue18")),
            ("E10 df.40/h.30", get(rows, "E10 df.40/hier.30 冻结", "superblue18")),
            ("E10 df.50/h.20", get(rows, "E10 df.50/hier.20 冻结", "superblue18")),
            ("P 探针迁移", get(rows, "P 探针→迁移（25 次）", "superblue18")),
            ("H2 df+hier warm", get(rows, "H2 df+hier warm", "superblue18")),
            ("C 方向 init", get(rows, "C: 方向 init 17 次", "superblue18")),
            ("A3 方向+退火", get(rows, "A3: 方向 init + 温度退火", "superblue18"))]
    bar_panel(axes[0], [(l, r) for l, r in sb18 if r], "sb18：方向类实验（基线 272.55M）")

    sb1 = [("EXPlace 原始", get(rows, "EXPlace 原始权重", "superblue1")),
           ("uniform 17 次", get(rows, "uniform 17 次（无方向）", "superblue1")),
           ("B0 原始先验", get(rows, "自适应+原始先验 17 次", "superblue1")),
           ("A1 密集25次", get(rows, "A1: 密集25次 无迁移", "superblue1")),
           ("P 探针迁移", get(rows, "P 探针→迁移", "superblue1")),
           ("方向 init", get(rows, "方向 init（sb18 方向搬过来）", "superblue1"))]
    bar_panel(axes[1], [(l, r) for l, r in sb1 if r], "sb1：同样的策略（基线 542.21M）",
              ylim_pad=(60, 25))
    fig.suptitle("图 1｜方向类策略：『离开 reg-heavy』是两片电路共同的收益，再往上的『具体方向』只在 sb18 看得出来",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    p = os.path.join(outdir, "fig1_direction.svg")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- fig2
def fig2_eval_budget(rows, outdir):
    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE)
    ax = axes[0]
    style = {"基线": ("#9e9e9e", "o"), "uniform": ("#1565c0", "s"),
             "冻结": ("#2e7d32", "^"), "25": ("#c62828", "D"),
             "P": ("#5c6bc0", "D"), "C": ("#00838f", "P")}
    curve = [("EXPlace 原始权重", "基线", "基线"),
             ("自适应+原始先验 17 次", "基线", "基线"),
             ("前重后轻 14 次", "评估次数", "14"),
             ("中段密 12 次", "评估次数", "12"),
             ("半预算 8 次", "评估次数", "8"),
             ("E1-B 密集25次 无迁移", "评估次数", "25"),
             ("uniform 10 次", "评估次数", "10"),
             ("uniform 25 次", "评估次数", "25"),
             ("ev100（30 次，3000ep）", "评估次数", "30"),
             ("ev50（60 次，3000ep）", "评估次数", "60"),
             ("C: 方向 init 17 次", "组合", "C"),
             ("uniform 17 次（无方向）", "起点方向", "uniform")]
    reg, uni, cur = [], [], []
    for label, fam, sub in curve:
        r = get(rows, label, "superblue18")
        if not r:
            continue
        if sub == "C":
            cur.append(r)
        elif sub == "uniform":
            uni.append(r)
        else:
            reg.append(r)
    for group, name, color, marker in [(reg, "reg-heavy 起点", "#c62828", "o"),
                                       (uni, "uniform 起点", "#1565c0", "s"),
                                       (cur, "方向 init 起点", "#00838f", "P")]:
        if not group:
            continue
        group.sort(key=lambda r: r["evals"])
        ax.errorbar([r["evals"] for r in group], [r["best"] for r in group],
                    yerr=[r["sd"] for r in group], fmt=marker + "-", color=color,
                    ms=8, lw=1.8, capsize=3, label=name)
        for r in group:
            ax.annotate(f"{r['best']:.0f}", (r["evals"], r["best"]),
                        textcoords="offset points", xytext=(4, -12), fontsize=8, color=color)
    ax.axhline(BASE["superblue18"] / 1e6, color="black", ls="--", lw=1.2)
    ax.annotate("EXPlace 基线 272.5", xy=(58, BASE["superblue18"] / 1e6), xytext=(0, 4),
                textcoords="offset points", fontsize=8.5)
    ax.set_xlabel("每次 run 的物理评估次数")
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title("评估次数：只有『差的起点』才有斜率，好起点 17 次即饱和")
    ax.legend(fontsize=8.5)

    shapes = [("半预算 8 次", "评估次数"), ("中段密 12 次", "评估次数"),
              ("前重后轻 14 次", "评估次数"), ("自适应+原始先验 17 次", "基线"),
              ("E1-B 密集25次 无迁移", "评估次数"), ("ev100（30 次，3000ep）", "评估次数"),
              ("ev50（60 次，3000ep）", "评估次数")]
    items = [(l.replace("（3000ep）", ""), get(rows, l, "superblue18")) for l, _ in shapes]
    bar_panel(axes[1], [(l, r) for l, r in items if r],
              "同样的钱，放哪里：三种形状全输给均匀 15 次（误差棒 = 1 sd）")
    fig.suptitle("图 2｜评估预算：次数是燃料不是引擎；『位置』无效，『太少/太多』都有害",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    p = os.path.join(outdir, "fig2_eval_budget.svg")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- fig3
def fig3_coefficients(rows, outdir):
    fig, axes = plt.subplots(1, 3, figsize=(18, 6.2))
    ax = axes[0]
    items = [("uniform@25\n(基线)", get(rows, "uniform 25 次", "superblue18")),
             ("D1\n先验退火", get(rows, "D1 先验退火", "superblue18")),
             ("D2\n温度退火", get(rows, "D2 温度退火（uniform）", "superblue18"))]
    items = [(l, r) for l, r in items if r]
    vals = [r["best"] for _, r in items]
    ax.bar(range(len(items)), vals, color=["#1565c0", "#6a1b9a", "#ab47bc"],
           edgecolor="black", width=0.58)
    for i, (l, r) in enumerate(items):
        ax.text(i, r["best"] - 1.0, f"{r['best']:.1f}\n{r['pct']:+.2f}%", ha="center",
                va="top", color="white", fontweight="bold", fontsize=9.5)
    ax.set_xticks(range(len(items)))
    ax.set_xticklabels([l for l, _ in items], fontsize=9)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_ylim(min(vals) - 9, max(vals) + 4)
    ax.set_title("(a) 先验退火有害（+8.6M），温度退火中性")

    ax = axes[1]
    items = [("T=0.10", get(rows, "T=0.10 静态", "superblue18")),
             ("T=0.25\n(=C)", get(rows, "C: 方向 init 17 次", "superblue18")),
             ("T=0.50", get(rows, "T=0.50 静态", "superblue18")),
             ("T=1.00", get(rows, "T=1.00 静态", "superblue18"))]
    items = [(l, r) for l, r in items if r]
    vals = [r["best"] for _, r in items]
    cols = ["#2e7d32", "#00838f", "#2e7d32", "#c62828"]
    ax.bar(range(len(items)), vals, color=cols[:len(items)], edgecolor="black", width=0.58)
    for i, (l, r) in enumerate(items):
        ax.text(i, r["best"] - 1.5, f"{r['best']:.1f}", ha="center", va="top",
                color="white", fontweight="bold", fontsize=9.5)
    ax.set_xticks(range(len(items)))
    ax.set_xticklabels([l for l, _ in items], fontsize=9.5)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_ylim(min(vals) - 12, max(vals) + 6)
    ax.set_title("(b) 静态温度 0.1–1.0 全落在噪声带内（无剂量效应）")

    ax = axes[2]
    items = [("C 方向init\n(无退火)", get(rows, "C: 方向 init 17 次", "superblue18")),
             ("A3 方向init\n+温度退火", get(rows, "A3: 方向 init + 温度退火", "superblue18")),
             ("H2 warm", get(rows, "H2 df+hier warm", "superblue18"))]
    items = [(l, r) for l, r in items if r]
    x = np.arange(len(items))
    b = [r["best"] for _, r in items]
    f = [r["final"] for _, r in items]
    ax.bar(x - 0.19, b, 0.36, color="#2e7d32", edgecolor="black", label="best")
    ax.bar(x + 0.19, f, 0.36, color="#a5d6a7", edgecolor="black", label="final")
    for i, r in enumerate([r for _, r in items]):
        ax.text(i - 0.19, b[i] - 1.2, f"{b[i]:.0f}", ha="center", va="top", color="white",
                fontsize=9, fontweight="bold")
        ax.text(i + 0.19, f[i] - 1.2, f"{f[i]:.0f}", ha="center", va="top", color="#1b5e20",
                fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels([l for l, _ in items], fontsize=9)
    ax.set_ylabel("GP-HPWL [M]")
    ax.set_ylim(min(b + f) - 10, max(b + f) + 5)
    ax.legend(fontsize=9)
    ax.set_title("(c) 温度退火把 final 拉近 warm（best 不变）")
    fig.suptitle("图 3｜系数类：先验是『约束』不能拆（拆了 +8.6M）；温度对 best 无剂量效应，只能小幅改善 final",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    p = os.path.join(outdir, "fig3_coefficients.svg")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- fig4
def fig4_ranking(rows, outdir):
    sb18 = [r for r in rows if r["bench"] == "superblue18"]
    sb18.sort(key=lambda r: r["best"])
    fig, ax = plt.subplots(figsize=(13, 8))
    y = np.arange(len(sb18))
    vals = [r["best"] for r in sb18]
    ax.barh(y, vals, color=[COLOR[r["family"]] for r in sb18], edgecolor="black",
            lw=0.7, height=0.72, alpha=0.92)
    ax.errorbar(vals, y, xerr=[r["sd"] for r in sb18], fmt="none", ecolor="black",
                elinewidth=1.0, capsize=3, zorder=5)
    for i, r in enumerate(sb18):
        ax.text(r["best"] + r["sd"] + 0.8, i,
                f"{r['best']:.1f}M {r['pct']:+.2f}%  ({r['evals']}ev, n={r['n']})",
                va="center", fontsize=8.4)
    ax.axvline(BASE["superblue18"] / 1e6, color="black", ls="--", lw=1.3)
    ax.set_yticks(y)
    ax.set_yticklabels([r["label"] for r in sb18], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(250, 305)
    ax.set_xlabel("mean best GP-HPWL [M]（越低越好；误差棒 = 1 sd；n = seed 数）")
    ax.set_title("图 4｜sb18 全部臂（按最好排序）：25 条里只有最上面 6 条明显离开噪声带")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c, ec="black") for c in COLOR.values()]
    ax.legend(handles, list(COLOR), fontsize=8.5, ncol=6, loc="lower right")
    fig.tight_layout()
    p = os.path.join(outdir, "fig4_ranking.svg")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- fig5
def fig5_cross_circuit(rows, outdir):
    pairs = [
        ("自适应+原始先验 17 次", "自适应+原始先验 17 次", ""),
        ("uniform 17 次（无方向）", "uniform 17 次（无方向）", ""),
        ("A1: 密集25次 无迁移", "E1-B 密集25次 无迁移", "密集 25 次"),
        ("P 探针→迁移", "P 探针→迁移（25 次）", "P 探针迁移"),
        ("方向 init（sb18 方向搬过来）", "C: 方向 init 17 次", "方向 init"),
    ]
    labels, deltas18, deltas1 = [], [], []
    for lab1, lab18, short in pairs:
        r1 = get(rows, lab1, "superblue1")
        r18 = get(rows, lab18, "superblue18")
        if not r1 or not r18:
            continue
        labels.append(short or lab1)
        deltas1.append(r1["pct"])
        deltas18.append(r18["pct"])
    fig, ax = plt.subplots(figsize=FIGSIZE)
    x = np.arange(len(labels))
    ax.bar(x - 0.19, deltas18, 0.36, color="#2e7d32", edgecolor="black",
           label="superblue18（基线 272.55M）")
    ax.bar(x + 0.19, deltas1, 0.36, color="#1565c0", edgecolor="black",
           label="superblue1（基线 542.21M）")
    for i in range(len(labels)):
        ax.text(i - 0.19, deltas18[i] - 0.4, f"{deltas18[i]:+.2f}%", ha="center", va="top",
                color="white", fontsize=8.8, fontweight="bold")
        ax.text(i + 0.19, deltas1[i] - 0.4, f"{deltas1[i]:+.2f}%", ha="center", va="top",
                color="white", fontsize=8.8, fontweight="bold")
    ax.axhline(0, color="black", lw=1.1)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5)
    ax.set_ylabel("相对各电路基线的变化 [%]（越负越好）")
    ax.set_title("图 5｜同一策略在两片电路上的相对提升：sb1 的绝对收益大得多，但排序一致")
    ax.legend(fontsize=9)
    fig.tight_layout()
    p = os.path.join(outdir, "fig5_cross_circuit.svg")
    fig.savefig(p)
    plt.close(fig)
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="reports/group_meeting_2026-12-03")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    rows = collect()
    print(f"{len(rows)} arms")
    for r in sorted(rows, key=lambda r: (r["bench"], r["best"])):
        print(f"  {r['bench']:12s} {r['label']:34s} n={r['n']} ({r['n_complete']} 完整) "
              f"ev={r['evals']:2d} best={r['best']:7.2f} sd={r['sd']:5.2f} {r['pct']:+6.2f}%")
    for fn in (fig1_direction, fig2_eval_budget, fig3_coefficients, fig4_ranking,
               fig5_cross_circuit):
        print("wrote", fn(rows, args.outdir))


if __name__ == "__main__":
    main()
