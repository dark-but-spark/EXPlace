#!/usr/bin/env python3
"""按**电路**分组的实验结果图（每个电路一套）。

与 plot_week_sketch.py 的区别：
  * 一张图只讲一个电路（sb18 / sb1 / sb3 / sb4 / sb10 …），不再把两片电路挤在一张图上；
  * 坐标范围、基线、图注都按该电路自己的数量级自动定（sb18 ≈ 255–282M，sb1 ≈ 450–550M）；
  * 臂的清单从 `long_runs` **自动发现**（`<run>/<variant>/<bench>/seed_*/...`），
    因此任何电路、任何批次都自动进图，不需要手工维护列表。

每个电路最多 5 张：
  fig_<bench>_1_direction.svg      方向类（frozen / warm / probe / init / uniform）
  fig_<bench>_2_eval_density.svg   评估点 rug 图（每根线 = 一次物理评估）
  fig_<bench>_3_eval_budget.svg    评估次数 → best
  fig_<bench>_4_coefficients.svg   系数类（先验/温度退火、静态温度）
  fig_<bench>_5_ranking.svg        该电路全部臂排名（best ± 1 sd）

用法：python script/plot_circuit_reports.py --outdir reports/by_circuit [--also-png]
"""

import argparse
import csv
import glob
import json
import os
import re
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np

ALSO_PNG = False
PX_PER_M = 1e6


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

# run 目录名 → (友好名, 家族)。未命中的用目录名 + 自动家族。
FRIENDLY = [
    (r"^20261119_174820$", "EXPlace 原始权重", "基线"),
    (r"^20261121_superblue1_repro$", "EXPlace 原始权重", "基线"),
    (r"^20261124_B0_sb18$|^20261124_B0_sb1$", "原始先验 3500 轮", "基线"),
    (r"^20261124_B0u_sb18$|^20261126_sb1_unif_", "uniform 开局", "基线"),
    (r"^20261201_openA00|^20261202_openA00", "alpha=0（df 路径）", "开局"),
    (r"^20261201_openA05_|^20261202_openA05_s", "alpha=0.5（df 路径）", "开局"),
    (r"^2026120[12]_openA05u", "alpha=0.5（uniform 路径）", "开局"),
    (r"^20261128_opC_df50h20|^20261129_opC_df50h20|^20261202_opC_df50h20", "方向 init@17（C）", "方向"),
    (r"^20261128_C25_", "方向 init@25（C25）", "方向"),
    (r"^20261129_opC_ta|^20261201_opC_ta", "方向 init + 温度退火", "系数"),
    (r"^20261129_opT010|^20261202_opT010", "T=0.10 静态", "系数"),
    (r"^20261129_opT050|^20261130_opT050", "T=0.50 静态", "系数"),
    (r"^20261129_opT100", "T=1.00 静态", "系数"),
    (r"^20261128_D1_priorAnneal", "先验退火", "系数"),
    (r"^20261128_D2_tempAnneal", "温度退火（uniform 起点）", "系数"),
    (r"^20261128_opB_u25", "uniform@25（对照）", "基线"),
    (r"^20261128_opA_u10", "uniform@10", "评估"),
    (r"^20261121_dfheavy", "df-heavy 冻结", "方向"),
    (r"^20261122_dfheavy_superblue1", "df-heavy 冻结", "方向"),
    (r"^20261126_e10_df50_hier20|^20261127_e10_df50_hier20|^20261202_e10df50h20",
     "E10 df.50/h.20 冻结", "方向"),
    (r"^20261126_e10_df40_hier30|^20261127_e10_df40_hier30", "E10 df.40/h.30 冻结", "方向"),
    (r"^20261126_e10_df40_hier20|^20261127_e10_df40_hier20", "E10 df.40/h.20 冻结", "方向"),
    (r"^20261124_H1_hierheavy", "H1 hier-heavy warm", "方向"),
    (r"^20261124_H2_dfhierheavy", "H2 df+hier warm", "方向"),
    (r"^20261124_P_superblue|^20261124_P_", "P 探针→迁移", "探针"),
    (r"^20261126_e8_front", "前重后轻 14 次", "评估"),
    (r"^20261127_e8b", "中段密 12 次", "评估"),
    (r"^20261126_e8_half", "半预算 8 次", "评估"),
    (r"^20261127_e1b", "密集 25 次（E1-B）", "评估"),
    (r"^20261129_e1b_sb1", "密集 25 次（E1-B）", "评估"),
    (r"^20261122_eval100", "ev100（30 次）", "评估"),
    (r"^20261122_eval50", "ev50（60 次）", "评估"),
    (r"^20261[12].*trig_sb1", "触发式（sb1）", "评估"),
    (r"^2026[0-9]{4}_trig_s[0-9]+$", "触发式（>3%）", "评估"),
    (r"^20261202_surtrig", "surrogate 触发式", "评估"),
    (r"^2026[0-9]{4}_sb1_dir_s[0-9]+$", "方向 init（sb1）", "方向"),
    (r"^20261123_dfscan_040", "df=.40 起点 warm", "方向"),
    (r"^20261123_dfscan_050", "df=.50 起点 warm", "方向"),
    (r"^20261122_warmstart_dfinit", "df=.33 起点 warm", "方向"),
    (r"^20261123_ep15000", "df=.33 warm 15000ep", "方向"),
    (r"^20261122_ep10000", "原始初始 10000ep", "基线"),
]
COLOR = {"基线": "#9e9e9e", "方向": "#2e7d32", "探针": "#5c6bc0",
         "评估": "#c62828", "系数": "#6a1b9a", "开局": "#00838f"}


HISTORY_PATTERNS = (r"^optimization_", r"^compare_", r"^halo", r"^spread_", r"^strat_",
                    r"^repro_", r"^legalization_", r"^2026092", r"^202610", r"^global_multidesign",
                    r"^20261109", r"^20261116", r"^20261117", r"^20261118", r"^p12_")


def is_main_arm(label, variant, run_name):
    """主线 = 当前研究线（方向/评估/系数/开局），排除 step 粒度与历史优化批次。"""
    if variant.endswith("_step"):
        return False
    if label.startswith("EXPlace 原始权重") and "step" in label:
        return False
    return not any(re.search(pat, run_name) for pat in HISTORY_PATTERNS)


def friendly(run_name):
    for pattern, label, family in FRIENDLY:
        if re.search(pattern, run_name):
            return label, family
    return run_name, "其他"


def discover(bench, root="long_runs"):
    """该电路上所有 (label, family) → 逐 seed 数据。"""
    arms = {}
    pattern = f"{root}/*/*/{bench}/seed_*/output/rl_logs/{bench}/*/physical_evaluations.csv"
    for path in glob.glob(pattern):
        if "failed" in path or "_partial" in path:
            continue
        run_name = path.split("/")[1]
        variant = path.split("/")[2]
        seed = path.split("/seed_")[1].split("/")[0]
        task_dir = path.split("/output/")[0]
        rows = [r for r in csv.DictReader(open(path)) if r.get("valid", "1") == "1"]
        if not rows:
            continue
        eps = [int(float(r["episode"])) for r in rows]
        vals = [float(r["gp_hpwl"]) for r in rows]
        label, family = friendly(run_name)
        entry = arms.setdefault((label, family, variant), {})
        prev = entry.get(seed)
        candidate = {"eps": eps, "best": min(vals) / PX_PER_M, "final": vals[-1] / PX_PER_M,
                     "variant": variant, "done": os.path.exists(os.path.join(task_dir, "SUCCESS")),
                     "run": run_name}
        # 同一个 seed 可能有多次尝试：优先保留跑完的
        if prev is None or (candidate["done"] and not prev["done"]):
            entry[seed] = candidate
    # 同一个 label 出现在多个 variant 时，显示名带上 variant，避免读者误以为是一件事
    label_variants = {}
    for (label, family, variant) in arms:
        label_variants.setdefault(label, set()).add(variant)
    out = {}
    for (label, family, variant), seeds in arms.items():
        if len(label_variants[label]) > 1:
            label = f"{label}［{variant.replace('_global','').replace('_step','-step')}］"
        usable = {s: v for s, v in seeds.items() if v["done"]} or seeds
        bests = [v["best"] for v in usable.values()]
        first = next(iter(usable.values()))
        out[label] = {"family": family, "seeds": seeds, "n": len(bests),
                      "main": is_main_arm(label, first["variant"], first["run"]),
                      "n_complete": sum(1 for v in seeds.values() if v["done"]),
                      "best": st.mean(bests),
                      "sd": st.stdev(bests) if len(bests) > 1 else 0.0,
                      "variant": next(iter(usable.values()))["variant"]}
    return out


def baselines(data, bench):
    """该电路的两条参考线：EXPlace 原始权重（fixed_global）与 uniform 开局。

    选择顺序（先到先得）：label 精确等于 "uniform 开局" → 含 "uniform@" 且 n 最大 →
    含 "alpha=0"。sb18 的答案应是 B0u = 264.63M（n=3），sb1 是 455.06M（n=2）。
    """
    ex = uni = None
    ex_labels = [l for l in data if l.startswith("EXPlace 原始权重")]
    fixed = [l for l in ex_labels if "fixed" in l] or ex_labels
    if fixed:
        ex = min(data[l]["best"] for l in fixed)
    if "uniform 开局" in data:
        uni = data["uniform 开局"]["best"]
    else:
        cands = [(d["n"], -abs(d["best"])) for l, d in data.items() if l.startswith("uniform@")]
        if cands:
            n_max = max(c[0] for c in cands)
            pool = [d["best"] for l, d in data.items()
                    if l.startswith("uniform@") and d["n"] == n_max]
            uni = min(pool) if pool else None
        elif any(l.startswith("alpha=0") for l in data):
            uni = min(d["best"] for l, d in data.items() if l.startswith("alpha=0"))
    return ex, uni


def save(fig, outdir, bench, idx, title):
    path = os.path.join(outdir, f"fig_{bench}_{idx}_{title}.svg")
    fig.tight_layout()
    fig.savefig(path)
    if ALSO_PNG:
        fig.savefig(path[:-4] + ".png", dpi=200)
    plt.close(fig)
    return path


MAIN_ONLY = True


def pick(data, families=None, require_main=True):
    items = [(l, d) for l, d in data.items()
             if d["n_complete"] > 0 and (families is None or d["family"] in families)]
    if require_main and MAIN_ONLY:
        items = [(l, d) for l, d in items if d.get("main", True)]
    return items


def bar_panel(ax, items, bench, ex, uni, unit_title):
    x = np.arange(len(items))
    vals = [d["best"] for _, d in items]
    ax.bar(x, vals, color=[COLOR.get(d["family"], "#607d8b") for _, d in items],
           edgecolor="black", lw=0.7, width=0.66, alpha=0.92)
    ax.errorbar(x, vals, yerr=[d["sd"] for _, d in items], fmt="none", ecolor="black",
                capsize=3.5, lw=1.0)
    span = max(vals) - min(vals)
    for i, (_, d) in enumerate(items):
        txt = f"{d['best']:.1f}\n(n={d['n']})"
        if uni:
            txt += f"\n{100*(d['best']-uni)/uni:+.1f}%"
        ax.text(i, d["best"] - span * 0.03, txt, ha="center", va="top", color="white",
                fontsize=8.4, fontweight="bold")
    if ex is not None:
        ax.axhline(ex, color="#9e9e9e", ls=":", lw=1.4)
        ax.annotate(f"EXPlace {ex:.1f}M", xy=(0, ex), xytext=(2, 3),
                    textcoords="offset points", fontsize=8, color="#616161")
    if uni is not None:
        ax.axhline(uni, color="#1565c0", ls="--", lw=1.5)
        ax.annotate(f"uniform {uni:.1f}M", xy=(0, uni), xytext=(2, -10),
                    textcoords="offset points", fontsize=8, color="#1565c0")
    ax.set_xticks(x)
    ax.set_xticklabels([l for l, _ in items], rotation=22, ha="right", fontsize=8.6)
    lo = min(list(vals) + ([ex] if ex else []) + ([uni] if uni else []))
    hi = max(list(vals) + ([ex] if ex else []) + ([uni] if uni else []))
    pad = max((hi - lo) * 0.22, 3)
    ax.set_ylim(lo - pad, hi + pad * 0.8)
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title(f"{bench}｜{unit_title}")


def fig_direction(data, bench, outdir):
    items = pick(data, ("方向", "探针"))
    items.sort(key=lambda kv: kv[1]["best"])
    if len(items) < 2:
        return None
    ex, uni = baselines(data, bench)
    fig, ax = plt.subplots(figsize=(12, 5.2))
    bar_panel(ax, items, bench, ex, uni, "方向类：冻结 / warm / 探针 / 方向 init")
    return save(fig, outdir, bench, 1, "direction")


def fig_eval_density(data, bench, outdir):
    items = pick(data, ("评估",))
    items.sort(key=lambda kv: st.mean(len(v["eps"]) for v in kv[1]["seeds"].values()))
    if not items:
        return None
    fig, ax = plt.subplots(figsize=(13, 1.1 + 0.55 * len(items)))
    xmax = max(max(v["eps"]) for _, d in items for v in d["seeds"].values())
    for i, (label, d) in enumerate(items):
        seed = sorted(d["seeds"])[0]
        eps = d["seeds"][seed]["eps"]
        ax.scatter(eps, [i] * len(eps), marker="|", s=240, linewidths=2.2,
                   color=COLOR[d["family"]], zorder=3)
        ax.text(xmax * 1.02, i, f"{len(eps)} 次  {d['best']:.1f}M",
                va="center", fontsize=8.6, color="#37474f")
    ax.axvspan(0, 500, color="#fff59d", alpha=0.35, zorder=0)
    ax.axvspan(1200, 2400, color="#c8e6c9", alpha=0.30, zorder=0)
    ax.set_yticks(range(len(items)))
    ax.set_yticklabels([l for l, _ in items], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(-60, xmax * 1.16)
    ax.set_xlabel("episode（每根竖线 = 一次物理评估）")
    ax.set_title(f"{bench}｜评估密度：各策略把评估撒在哪（右侧 = 次数与 best）")
    ax.grid(axis="x", alpha=0.3, ls="--")
    return save(fig, outdir, bench, 2, "eval_density")


def fig_eval_budget(data, bench, outdir):
    items = pick(data, ("评估",))
    if len(items) < 2:
        return None
    ex, uni = baselines(data, bench)
    fig, ax = plt.subplots(figsize=(11, 5.4))
    xs = [st.mean(len(v["eps"]) for v in d["seeds"].values()) for _, d in items]
    ys = [d["best"] for _, d in items]
    ax.errorbar(xs, ys, yerr=[d["sd"] for _, d in items], fmt="o", ms=9, color="#c62828",
                ecolor="black", capsize=3.5, lw=1.5)
    for (label, d), x, y in zip(items, xs, ys):
        ax.annotate(f"{label}\n{y:.1f}M", (x, y), textcoords="offset points",
                    xytext=(8, -8), fontsize=8.2)
    if ex is not None:
        ax.axhline(ex, color="#9e9e9e", ls=":", lw=1.4)
    if uni is not None:
        ax.axhline(uni, color="#1565c0", ls="--", lw=1.5)
    ax.set_xlabel("每次 run 的物理评估次数")
    ax.set_ylabel("mean best GP-HPWL [M]")
    ax.set_title(f"{bench}｜评估次数 → best（点是实测，误差棒 = 1 sd）")
    return save(fig, outdir, bench, 3, "eval_budget")


def fig_coefficients(data, bench, outdir):
    items = pick(data, ("系数",))
    if len(items) < 2:
        return None
    items.sort(key=lambda kv: kv[1]["best"])
    ex, uni = baselines(data, bench)
    fig, ax = plt.subplots(figsize=(11, 5.2))
    bar_panel(ax, items, bench, ex, uni, "系数类：先验退火 / 温度退火 / 静态温度")
    return save(fig, outdir, bench, 4, "coefficients")


def fig_ranking(data, bench, outdir, min_n=2, suffix="ranking"):
    items = [(l, d) for l, d in pick(data, None) if d["n"] >= min_n]
    if len(items) < 2:
        return None
    items.sort(key=lambda kv: kv[1]["best"])
    ex, uni = baselines(data, bench)
    fig, ax = plt.subplots(figsize=(12, 1.6 + 0.42 * len(items)))
    y = np.arange(len(items))
    vals = [d["best"] for _, d in items]
    ax.barh(y, vals, color=[COLOR.get(d["family"], "#607d8b") for _, d in items],
            edgecolor="black", lw=0.6, height=0.72, alpha=0.92)
    ax.errorbar(vals, y, xerr=[d["sd"] for _, d in items], fmt="none", ecolor="black",
                capsize=3, lw=1.0)
    for i, (label, d) in enumerate(items):
        txt = f"{d['best']:.1f}M  (n={d['n']})"
        if uni:
            txt += f"  {100*(d['best']-uni)/uni:+.1f}% vsU"
        ax.text(d["best"] + d["sd"] + 0.4, i, txt, va="center", fontsize=8)
    lo = min(vals + ([ex] if ex else []) + ([uni] if uni else []))
    hi = max(vals)
    pad = max((hi - lo) * 0.25, 3)
    ax.set_xlim(lo - pad, hi + pad * 2.2)
    if ex is not None:
        ax.axvline(ex, color="#9e9e9e", ls=":", lw=1.4)
    if uni is not None:
        ax.axvline(uni, color="#1565c0", ls="--", lw=1.5)
    ax.set_yticks(y)
    ax.set_yticklabels([l for l, _ in items], fontsize=8.6)
    ax.invert_yaxis()
    ax.set_xlabel("mean best GP-HPWL [M]")
    ax.set_title(f"{bench}｜臂排名（n≥{min_n}；灰点线 = EXPlace，蓝虚线 = uniform）")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c, ec="black") for c in COLOR.values()]
    ax.legend(handles, list(COLOR), fontsize=8, ncol=6, loc="lower right")
    return save(fig, outdir, bench, 5, suffix)


def fig_cross(data_by_bench, outdir):
    """跨电路对照：同一家族里最好的臂，在两片电路上相对各自 uniform 的 Δ%。"""
    groups = [("方向", ("方向", "探针")), ("评估", ("评估",)), ("开局", ("开局",))]
    rows = []
    for gname, fams in groups:
        row = {"group": gname}
        for bench, data in data_by_bench.items():
            ex, uni = baselines(data, bench)
            if uni is None:
                continue
            cand = [(l, d) for l, d in pick(data, fams)]
            if not cand:
                continue
            label, d = min(cand, key=lambda kv: kv[1]["best"])
            row[bench] = (f"{label} {d['best']:.1f}M", 100 * (d["best"] - uni) / uni)
        rows.append(row)
    if not rows:
        return None
    benches = [b for b in data_by_bench if any(b in r for r in rows)]
    fig, ax = plt.subplots(figsize=(11, 0.9 + 0.9 * len(rows)))
    width = 0.36
    colors = ["#2e7d32", "#1565c0", "#00838f", "#e65100"]
    for i, row in enumerate(rows):
        for j, bench in enumerate(benches):
            if bench not in row:
                continue
            label, delta = row[bench]
            ax.barh(i + (j - 0.5) * width, delta, height=width * 0.92,
                    color=colors[j % len(colors)], edgecolor="black", lw=0.6)
            ax.text(delta - 0.08, i + (j - 0.5) * width, f"{delta:+.2f}%",
                    va="center", ha="right", fontsize=8.5, color="white", fontweight="bold")
            ax.text(0.05, i + (j - 0.5) * width, label, va="center", fontsize=7.6,
                    color="#37474f")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r["group"] for r in rows])
    ax.invert_yaxis()
    ax.axvline(0, color="black", lw=1.1)
    ax.set_xlabel("相对该电路 uniform 开局的变化 [%]（越负越好）")
    ax.set_title("跨电路对照：各组最好臂 vs 各自的 uniform 基线"
                 f"（{'/'.join(benches)}）")
    handles = [plt.Rectangle((0, 0), 1, 1, color=colors[j % len(colors)], ec="black")
               for j in range(len(benches))]
    ax.legend(handles, benches, fontsize=8.5, loc="lower left")
    return save(fig, outdir, "cross", 6, "circuit")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benches", nargs="*", default=None)
    ap.add_argument("--outdir", default="reports/by_circuit")
    ap.add_argument("--also-png", action="store_true")
    args = ap.parse_args()

    global ALSO_PNG
    ALSO_PNG = bool(args.also_png)
    os.makedirs(args.outdir, exist_ok=True)

    if args.benches:
        benches = args.benches
    else:
        found = {}
        for path in glob.glob("long_runs/*/*/*/seed_*/output/rl_logs/*/*/physical_evaluations.csv"):
            bench = path.split("/")[3]          # long_runs/<run>/<variant>/<bench>/seed_x/...
            found[bench] = found.get(bench, 0) + 1
        benches = [b for b, n in sorted(found.items(), key=lambda kv: -kv[1]) if n >= 3]

    payload = {}
    for bench in benches:
        data = discover(bench)
        if len(data) < 2:
            print(f"skip {bench} (only {len(data)} arms)")
            continue
        ex, uni = baselines(data, bench)
        payload[bench] = {"n_arms": len(data), "explace": ex, "uniform": uni,
                          "arms": {k: {kk: v[kk] for kk in
                                       ("family", "variant", "n", "n_complete", "best", "sd")}
                                   for k, v in data.items()}}
        made = [fn(data, bench, args.outdir)
                for fn in (fig_direction, fig_eval_density, fig_eval_budget,
                           fig_coefficients, fig_ranking)]
        # 附录：不做主线过滤、允许 n=1（把 step 粒度与历史批次也画出来）
        global MAIN_ONLY
        MAIN_ONLY = False
        made.append(fig_ranking(data, bench, args.outdir, min_n=1,
                                suffix="appendix_ranking"))
        MAIN_ONLY = True
        print(f"{bench}: {len(data)} arms, baselines ex={ex} uni={uni}")
        for path in made:
            if path:
                print("   wrote", path)
    if payload:
        collected = {b: discover(b) for b in payload}
        path = fig_cross(collected, args.outdir)
        if path:
            print("   wrote", path)
    with open(os.path.join(args.outdir, "by_circuit_numbers.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print("wrote", os.path.join(args.outdir, "by_circuit_numbers.json"))


if __name__ == "__main__":
    main()
