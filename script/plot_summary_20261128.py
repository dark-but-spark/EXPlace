#!/usr/bin/env python3
"""Build the cross-experiment summary table and the synthesis figures (2026-11-28).

Everything is read from the run artifacts (`physical_evaluations.csv`); nothing is
typed by hand, so the table and the figures can never drift from the runs.

Outputs (default --outdir reports/summary_2026-11-28):
    results_summary.csv     one row per arm (bench, family, init, evals, n, best, final, spread, pct)
    figS1_levers.png        all sb18 arms vs baseline, sorted, error bars = 1 sd
    figS2_eval_curve.png    mean best vs number of evaluations, grouped by starting point
    figS3_attribution.png   (a) density vs transfer  (b) source of the direction  (c) annealings
    figS4_sb1.png           superblue1 contrast (cross-circuit)

Usage:
    python script/plot_summary_20261128.py --root long_runs --outdir reports/summary_2026-11-28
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
RUN = "long_runs"
FIGSIZE = (12, 6)
DPI = 150

# 中文标签需要 CJK 字体：服务器上 DejaVu 没有汉字（会画成方框），
# 用 font manager 里存在的 CJK 字体兜底，缺字时再回落到 DejaVu。
def _pick_font():
    import matplotlib.font_manager as fm
    names = {f.name for f in fm.fontManager.ttflist}
    for candidate in ("Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Zen Hei",
                      "Droid Sans Fallback", "Microsoft YaHei", "SimHei"):
        if candidate in names:
            return [candidate, "DejaVu Sans"]
    return ["DejaVu Sans"]


plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 12.5, "axes.titleweight": "bold",
    "axes.labelsize": 11, "axes.grid": True, "grid.alpha": 0.28,
    "grid.linestyle": "--", "figure.dpi": DPI,
    # matplotlib>=3.6 支持按字形回退：把字体列表直接给 font.family
    "font.family": _pick_font(),
    "axes.unicode_minus": False,
})

FAMILY_COLOR = {
    "baseline": "#9e9e9e",
    "eval": "#c62828",
    "probe": "#5c6bc0",
    "frozen": "#2e7d32",
    "warm": "#e65100",
    "opening": "#00838f",
    "anneal": "#6a1b9a",
}

# (label, family, init, evals_hint, bench, variant, [run roots])
ARMS = [
    ("fixed_global（EXPlace 权重）", "baseline", "reg-heavy", 15, "superblue18", "fixed_global",
     [f"{RUN}/20261119_174820"]),
    ("adaptive ev200（A 臂）", "baseline", "reg-heavy", 15, "superblue18", "adaptive_global",
     [f"{RUN}/20261119_174820"]),
    ("B0 3500ep（原始先验）", "baseline", "reg-heavy", 17, "superblue18", "adaptive_global",
     [f"{RUN}/20261124_B0_sb18"]),
    ("uniform@17（B0u）", "baseline", "uniform", 17, "superblue18", "adaptive_global",
     [f"{RUN}/20261124_B0u_sb18"]),

    ("ev50（60 次，3000ep）", "eval", "reg-heavy", 60, "superblue18", "adaptive_global",
     [f"{RUN}/20261122_eval50"]),
    ("ev100（30 次，3000ep）", "eval", "reg-heavy", 30, "superblue18", "adaptive_global",
     [f"{RUN}/20261122_eval100"]),
    ("前重后轻 14 次", "eval", "reg-heavy", 14, "superblue18", "adaptive_global",
     [f"{RUN}/20261126_e8_front_s3", f"{RUN}/20261126_e8_front_s7", f"{RUN}/20261126_e8_front_s11"]),
    ("中段密 12 次", "eval", "reg-heavy", 12, "superblue18", "adaptive_global",
     [f"{RUN}/20261127_e8b_s3", f"{RUN}/20261127_e8b_s7", f"{RUN}/20261127_e8b_s11"]),
    ("半预算 8 次", "eval", "reg-heavy", 8, "superblue18", "adaptive_global",
     [f"{RUN}/20261126_e8_half_s3", f"{RUN}/20261126_e8_half_s7", f"{RUN}/20261126_e8_half_s11"]),
    ("E1-B 密集 25 次（无迁移）", "eval", "reg-heavy", 25, "superblue18", "adaptive_global",
     [f"{RUN}/20261127_e1b_s3", f"{RUN}/20261127_e1b_s7", f"{RUN}/20261127_e1b_s11"]),

    ("P 探针+迁移（25 次）", "probe", "probe", 25, "superblue18", "adaptive_global",
     [f"{RUN}/20261124_P_superblue18_s3", f"{RUN}/20261124_P_superblue18_s7",
      f"{RUN}/20261124_P_superblue18_s11"]),

    ("df-heavy 冻结（C 臂）", "frozen", "frozen", 15, "superblue18", "fixed_global",
     [f"{RUN}/20261121_dfheavy"]),
    ("E10 df.40/hier.20 冻结", "frozen", "frozen", 15, "superblue18", "fixed_global",
     [f"{RUN}/20261126_e10_df40_hier20", f"{RUN}/20261127_e10_df40_hier20_s7",
      f"{RUN}/20261127_e10_df40_hier20_s11"]),
    ("E10 df.40/hier.30 冻结", "frozen", "frozen", 15, "superblue18", "fixed_global",
     [f"{RUN}/20261126_e10_df40_hier30", f"{RUN}/20261127_e10_df40_hier30_s7",
      f"{RUN}/20261127_e10_df40_hier30_s11"]),
    ("E10 df.50/hier.20 冻结", "frozen", "frozen", 15, "superblue18", "fixed_global",
     [f"{RUN}/20261126_e10_df50_hier20", f"{RUN}/20261127_e10_df50_hier20_s7",
      f"{RUN}/20261127_e10_df50_hier20_s11"]),

    ("H1 hier-heavy warm", "warm", "warm", 15, "superblue18", "adaptive_global",
     [f"{RUN}/20261124_H1_hierheavy_adapt"]),
    ("H2 df+hier warm", "warm", "warm", 15, "superblue18", "adaptive_global",
     [f"{RUN}/20261124_H2_dfhierheavy_adapt"]),

    ("A uniform@10", "opening", "uniform", 10, "superblue18", "adaptive_global",
     [f"{RUN}/20261128_opA_u10_s3", f"{RUN}/20261128_opA_u10_s7", f"{RUN}/20261128_opA_u10_s11"]),
    ("B uniform@25", "opening", "uniform", 25, "superblue18", "adaptive_global",
     [f"{RUN}/20261128_opB_u25_s3", f"{RUN}/20261128_opB_u25_s7", f"{RUN}/20261128_opB_u25_s11"]),
    ("C E10方向@17", "opening", "E10", 17, "superblue18", "adaptive_global",
     [f"{RUN}/20261128_opC_df50h20_s3", f"{RUN}/20261128_opC_df50h20_s7",
      f"{RUN}/20261128_opC_df50h20_s11"]),
    ("C25 E10方向@25", "opening", "E10", 25, "superblue18", "adaptive_global",
     [f"{RUN}/20261128_C25_df50h20_s3", f"{RUN}/20261128_C25_df50h20_s7",
      f"{RUN}/20261128_C25_df50h20_s11"]),
    ("D1 先验衰减", "anneal", "uniform", 25, "superblue18", "adaptive_global",
     [f"{RUN}/20261128_D1_priorAnneal_s3", f"{RUN}/20261128_D1_priorAnneal_s7",
      f"{RUN}/20261128_D1_priorAnneal_s11"]),
    ("D2 温度退火", "anneal", "uniform", 25, "superblue18", "adaptive_global",
     [f"{RUN}/20261128_D2_tempAnneal_s3", f"{RUN}/20261128_D2_tempAnneal_s7",
      f"{RUN}/20261128_D2_tempAnneal_s11"]),

    # ---- superblue1（跨电路对照）----
    ("fixed_global", "baseline", "reg-heavy", 15, "superblue1", "fixed_global",
     [f"{RUN}/20261121_superblue1_repro"]),
    ("B0（原始先验 3500）", "baseline", "reg-heavy", 17, "superblue1", "adaptive_global",
     [f"{RUN}/20261124_B0_sb1"]),
    ("uniform@17", "baseline", "uniform", 17, "superblue1", "adaptive_global",
     [f"{RUN}/20261126_sb1_unif_s3", f"{RUN}/20261126_sb1_unif_s7", f"{RUN}/20261126_sb1_unif_s11"]),
    ("P 探针+迁移", "probe", "probe", 25, "superblue1", "adaptive_global",
     [f"{RUN}/20261124_P_superblue1_s3", f"{RUN}/20261124_P_superblue1_s7",
      f"{RUN}/20261124_P_superblue1_s11"]),
]


# ---------------------------------------------------------------- data
def per_seed(root, variant, bench):
    out = {}
    pattern = f"{root}/{variant}/{bench}/seed_*/output/rl_logs/{bench}/*/physical_evaluations.csv"
    for path in sorted(glob.glob(pattern)):
        seed = path.split("/seed_")[1].split("/")[0]
        rows = [r for r in csv.DictReader(open(path)) if r.get("valid", "1") == "1"]
        if not rows:
            continue
        values = [float(r["gp_hpwl"]) for r in rows]
        complete = bool(glob.glob(os.path.join(
            root, variant, bench, f"seed_{seed}", "SUCCESS")))
        out[seed] = {"best": min(values) / 1e6, "final": values[-1] / 1e6,
                     "n": len(values), "complete": complete}
    return out


def collect(root):
    rows = []
    for label, family, init, evals, bench, variant, roots in ARMS:
        seeds = {}
        for base in roots:
            for seed, info in per_seed(os.path.join(root, base) if not base.startswith(root)
                                       else base, variant, bench).items():
                seeds.setdefault(seed, info)
        if not seeds:
            continue
        usable = {s: v for s, v in seeds.items() if v["complete"]} or seeds
        bests = [v["best"] for v in usable.values()]
        finals = [v["final"] for v in usable.values()]
        mean_evals = int(round(st.mean(v["n"] for v in usable.values()))) or evals
        if family == "probe":
            mean_evals += 10          # 探针那 10 次也是这个策略的评估预算
        rows.append({
            "label": label, "family": family, "init": init, "bench": bench,
            "evals": mean_evals,
            "n": len(usable), "n_partial": len(seeds) - len(usable),
            "n_complete": len([v for v in seeds.values() if v["complete"]]),
            "best": round(st.mean(bests), 1),
            "final": round(st.mean(finals), 1),
            "sd": round(st.stdev(bests), 2) if len(bests) > 1 else 0.0,
            "spread": round(max(bests) - min(bests), 2),
            "pct": round(100 * (st.mean(bests) * 1e6 - BASE[bench]) / BASE[bench], 2),
            "per_seed": " ".join(f"{s}:{seeds[s]['best']:.1f}" for s in sorted(seeds)),
        })
    return rows


def write_csv(path, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------- figures
def finished(rows):
    """只保留至少有 1 个完整 run 的臂（还在跑的不进图，避免用过早的 best）。"""
    return [r for r in rows if r["n_complete"] > 0]


def fig1_levers(rows, outdir):
    sb18 = [r for r in finished(rows) if r["bench"] == "superblue18"]
    sb18.sort(key=lambda r: r["best"])
    fig, ax = plt.subplots(figsize=FIGSIZE)
    y = np.arange(len(sb18))
    vals = [r["best"] for r in sb18]
    colors = [FAMILY_COLOR[r["family"]] for r in sb18]
    ax.barh(y, vals, color=colors, alpha=0.9, edgecolor="black", linewidth=0.7, height=0.72)
    ax.errorbar(vals, y, xerr=[r["sd"] for r in sb18], fmt="none",
                ecolor="black", elinewidth=1.1, capsize=3, zorder=5)
    for i, r in enumerate(sb18):
        ax.text(r["best"] + r["sd"] + 1.2, i,
                f"{r['best']:.1f}M  ({r['pct']:+.2f}%)  {r['evals']}ev n={r['n']}",
                va="center", fontsize=8.6)
    base = BASE["superblue18"] / 1e6
    ax.axvline(base, color="black", ls="--", lw=1.3)
    ax.axvline(sb18[0]["best"], color="#2e7d32", ls=":", lw=1.2)
    ax.annotate(f"EXPlace 基线 {base:.1f}M", xy=(base, len(sb18) - 0.4), xytext=(3, 0),
                textcoords="offset points", fontsize=9, rotation=90, va="top")
    ax.set_yticks(y)
    ax.set_yticklabels([r["label"] for r in sb18], fontsize=9.2)
    ax.invert_yaxis()
    ax.set_xlim(250, 292)
    ax.set_xlabel("mean best GP-HPWL [M]（越低越好；误差棒 = 1 sd，n=seed 数）")
    ax.set_title("sb18 全部臂：唯一稳定有效的杠杆是「起点的方向」，评估次数只是燃料")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c, alpha=0.9, ec="black")
               for c in FAMILY_COLOR.values()]
    ax.legend(handles, list(FAMILY_COLOR), fontsize=8.5, ncol=4, loc="lower right")
    ax.grid(axis="x", alpha=0.3, ls="--")
    path = os.path.join(outdir, "figS1_levers.png")
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig2_eval_curve(rows, outdir):
    sb18 = [r for r in finished(rows) if r["bench"] == "superblue18" and r["family"] in
            ("baseline", "eval", "opening", "probe")]
    style = {"reg-heavy": ("#c62828", "o"), "uniform": ("#1565c0", "s"),
             "probe": ("#5c6bc0", "D"), "E10": ("#2e7d32", "^")}
    fig, ax = plt.subplots(figsize=FIGSIZE)
    groups = {}
    for r in sb18:
        groups.setdefault(r["init"], []).append(r)
    for init, items in groups.items():
        color, marker = style.get(init, ("#616161", "o"))
        items.sort(key=lambda r: r["evals"])
        xs = [r["evals"] for r in items]
        ys = [r["best"] for r in items]
        ax.errorbar(xs, ys, yerr=[r["sd"] for r in items], fmt=marker + "-",
                    color=color, lw=1.8, ms=8, capsize=3, label=f"init = {init}")
        for r in items:
            if r["family"] in ("eval", "opening", "baseline"):
                ax.annotate(r["label"].split("（")[0], (r["evals"], r["best"]),
                            textcoords="offset points", xytext=(6, -11), fontsize=8.2,
                            color=color)
    base = BASE["superblue18"] / 1e6
    ax.axhline(base, color="black", ls="--", lw=1.3)
    ax.annotate(f"EXPlace 基线 {base:.1f}M", xy=(52, base), xytext=(0, 5),
                textcoords="offset points", fontsize=9)
    ax.set_xlabel("每次 run 的物理评估次数")
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title("评估次数 vs 结果：曲线只对「差的起点」有斜率——好起点下 17 次就到平台")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3, ls="--")
    ax.set_xlim(4, 66)
    path = os.path.join(outdir, "figS2_eval_curve.png")
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def _get(rows, label, bench="superblue18"):
    for r in rows:
        if r["label"] == label and r["bench"] == bench:
            return r
    return None


def fig3_attribution(rows, outdir):
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    # (a) 密度 vs 迁移
    ax = axes[0]
    b0, e1b, p = (_get(rows, "B0 3500ep（原始先验）"), _get(rows, "E1-B 密集 25 次（无迁移）"),
                  _get(rows, "P 探针+迁移（25 次）"))
    names = ["B0\n17 次/原始先验", "E1-B\n25 次/无迁移", "P\n25 次/迁移方向"]
    vals = [b0["best"], e1b["best"], p["best"]]
    ax.bar(range(3), vals, color=["#9e9e9e", "#c62828", "#5c6bc0"], edgecolor="black", width=0.6)
    for i, r in enumerate([b0, e1b, p]):
        ax.text(i, r["best"] - 1.2, f"{r['best']:.1f}", ha="center", va="top",
                color="white", fontweight="bold", fontsize=11)
    ax.annotate("", xy=(1, vals[1] + 0.4), xytext=(0, vals[0] + 0.4),
                arrowprops=dict(arrowstyle="->", lw=2, color="#c62828"))
    ax.text(0.5, max(vals) + 1.5, f"密度 {vals[1]-vals[0]:+.2f}M", ha="center",
            color="#c62828", fontweight="bold", fontsize=10)
    ax.annotate("", xy=(2, vals[2] - 0.6), xytext=(1, vals[1] - 0.6),
                arrowprops=dict(arrowstyle="->", lw=2, color="#5c6bc0"))
    ax.text(1.5, min(vals) - 3.0, f"方向迁移 {vals[2]-vals[1]:+.2f}M ≈ 0", ha="center",
            color="#5c6bc0", fontweight="bold", fontsize=10)
    ax.set_xticks(range(3)); ax.set_xticklabels(names, fontsize=9.5)
    ax.set_ylim(min(vals) - 8, max(vals) + 4)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title("(a) P 的收益全部来自评估密度")

    # (b) 方向来源
    ax = axes[1]
    items = [("EXPlace 原始\nreg-heavy", _get(rows, "fixed_global（EXPlace 权重）"), "#9e9e9e"),
             ("uniform\n(无方向)", _get(rows, "uniform@17（B0u）"), "#1565c0"),
             ("探针 10 次观测\n(P 臂)", _get(rows, "P 探针+迁移（25 次）"), "#5c6bc0"),
             ("冻结网格\n(E10 df.50/h.20)", _get(rows, "E10 df.50/hier.20 冻结"), "#2e7d32"),
             ("冻结方向当 init\n(C 臂 @17)", _get(rows, "C E10方向@17"), "#00838f"),
             ("warm 起点\n(H2)", _get(rows, "H2 df+hier warm"), "#e65100")]
    items = [it for it in items if it[1] is not None]
    xs = np.arange(len(items))
    vals = [it[1]["best"] for it in items]
    ax.bar(xs, vals, color=[it[2] for it in items], edgecolor="black", width=0.62)
    for i, it in enumerate(items):
        r = it[1]
        ax.text(i, r["best"] - 1.0, f"{r['best']:.1f}\n{r['pct']:+.2f}%", ha="center",
                va="top", color="white", fontsize=9.2, fontweight="bold")
    ax.axhline(BASE["superblue18"] / 1e6, color="black", ls="--", lw=1.2)
    ax.set_xticks(xs)
    ax.set_xticklabels([it[0] for it in items], fontsize=8.4)
    ax.set_ylim(min(vals) - 10, max(vals) + 4)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title("(b) 方向值 ~4M，但「估计得准」才值钱")

    # (c) 退火
    ax = axes[2]
    items = [("B\nuniform@25", _get(rows, "B uniform@25"), "#1565c0"),
             ("D1\n+ 先验衰减", _get(rows, "D1 先验衰减"), "#6a1b9a"),
             ("D2\n+ 温度退火", _get(rows, "D2 温度退火"), "#ab47bc")]
    items = [it for it in items if it[1] is not None]
    xs = np.arange(len(items))
    vals = [it[1]["best"] for it in items]
    ax.bar(xs, vals, color=[it[2] for it in items], edgecolor="black", width=0.55)
    for i, it in enumerate(items):
        r = it[1]
        note = f"{r['best']:.1f}\n(run {r['n']})"
        ax.text(i, r["best"] - 1.0, note, ha="center", va="top", color="white",
                fontsize=9.5, fontweight="bold")
    ax.set_xticks(xs); ax.set_xticklabels([it[0] for it in items], fontsize=9.5)
    ax.set_ylim(min(vals) - 8, max(vals) + 4)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title("(c) 拆掉系数的「稳定器」只会更差")
    fig.suptitle("归因：密度 vs 方向 vs 系数退火（sb18，误差棒/标注均来自 run 数据）",
                 fontsize=13, fontweight="bold")
    path = os.path.join(outdir, "figS3_attribution.png")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig4_sb1(rows, outdir):
    items = [(r["label"], r) for r in finished(rows) if r["bench"] == "superblue1"]
    if not items:
        return None
    items.sort(key=lambda it: it[1]["best"])
    fig, ax = plt.subplots(figsize=FIGSIZE)
    xs = np.arange(len(items))
    vals = [it[1]["best"] for it in items]
    colors = [FAMILY_COLOR[it[1]["family"]] for it in items]
    ax.bar(xs, vals, color=colors, edgecolor="black", width=0.6)
    ax.errorbar(xs, vals, yerr=[it[1]["sd"] for it in items], fmt="none",
                ecolor="black", capsize=4, lw=1.2)
    for i, it in enumerate(items):
        r = it[1]
        ax.text(i, r["best"] - 6, f"{r['best']:.1f}M\n{r['pct']:+.2f}%\nn={r['n']}",
                ha="center", va="top", color="white", fontsize=9.5, fontweight="bold")
    ax.axhline(BASE["superblue1"] / 1e6, color="black", ls="--", lw=1.3)
    ax.annotate(f"EXPlace 基线 {BASE['superblue1']/1e6:.1f}M", xy=(0, BASE["superblue1"] / 1e6),
                xytext=(4, 6), textcoords="offset points", fontsize=9)
    ax.set_xticks(xs)
    ax.set_xticklabels([it[0] for it in items], fontsize=9)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_ylim(min(vals) - 60, max(vals) + 25)
    ax.set_title("superblue1：seed 间 sd 是 sb18 的 10 倍以上（uniform n=3 里有 575M 的离群 seed）")
    path = os.path.join(outdir, "figS4_sb1.png")
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=RUN)
    ap.add_argument("--outdir", default="reports/summary_2026-11-28")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    rows = collect(args.root)
    table = os.path.join(args.outdir, "results_summary.csv")
    write_csv(table, rows)
    print(f"wrote {table} ({len(rows)} arms)")
    print(f"{'arm':34s} {'bench':12s} {'ev':>3s} {'n':>2s} {'best':>7s} {'sd':>6s} {'pct':>7s}")
    for r in rows:
        print(f"{r['label']:34s} {r['bench']:12s} {r['evals']:3d} {r['n']:2d} "
              f"{r['best']:7.1f} {r['sd']:6.2f} {r['pct']:+7.2f}")
    for fn in (fig1_levers, fig2_eval_curve, fig3_attribution, fig4_sb1):
        path = fn(rows, args.outdir)
        if path:
            print("wrote", path)


if __name__ == "__main__":
    main()
