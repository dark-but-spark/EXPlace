#!/usr/bin/env python3
"""Group-meeting figures for the EXPlace reward-weight study.

All figures share one standard canvas: 12 x 6 inches @ 150 dpi (1800x900 px),
which fits a 16:9 slide without rescaling.

Figures
    fig1_directions      horizontal bars, absolute GP-HPWL + big % delta
    fig2_convergence     weight trajectory + rank correlation over episode
    fig3_probe_radar     radar of probe-derived weight direction per seed
    fig4_regime          line charts: eval frequency, training length
    fig5_weight_heatmap  annotated heatmap (arm x proxy) -> read exact numbers

Usage:
    python script/plot_group_meeting.py --outdir reports/group_meeting_2026-11-25
"""

import argparse
import csv
import glob
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# ---------------------------------------------------------------- config
FIGSIZE = (12, 6)
DPI = 150
BASE = {"superblue18": 272545792.0, "superblue1": 542211915.0}
SEEDS = ["3", "7", "11"]
RUN = "long_runs"
PROXIES = ["reg", "hier", "df", "wire"]
PROXY_COLOR = {"reg": "#c62828", "hier": "#ef6c00", "df": "#2e7d32", "wire": "#1565c0"}

plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 11,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "figure.dpi": DPI,
})


def rgba(hexcolor, alpha=1.0):
    h = hexcolor.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (r, g, b, alpha)


# ---------------------------------------------------------------- data
def physical_rows(root, variant, bench, seed):
    pat = (f"{root}/{variant}/{bench}/seed_{seed}/output/rl_logs/"
           f"{bench}/*/physical_evaluations.csv")
    files = sorted(glob.glob(pat), key=os.path.getmtime)
    if not files:
        return []
    with open(files[-1], newline="") as fh:
        rows = [r for r in csv.DictReader(fh)
                if r.get("valid", "1").strip().lower() not in {"0", "false", "no"}]
    out = []
    for r in rows:
        try:
            out.append((int(float(r["episode"])), float(r["gp_hpwl"])))
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(out)


def best_final(root, variant, bench, seeds=SEEDS):
    bests, finals = [], []
    for s in seeds:
        rows = physical_rows(root, variant, bench, s)
        if not rows:
            continue
        bests.append(min(v for _, v in rows))
        finals.append(rows[-1][1])
    return bests, finals


def weights_series(root, bench, seed, variant="adaptive_global"):
    pat = (f"{root}/{variant}/{bench}/seed_{seed}/output/rl_logs/"
           f"{bench}/*/reward_weights.csv")
    files = sorted(glob.glob(pat), key=os.path.getmtime)
    if not files:
        return []
    with open(files[-1], newline="") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for r in rows:
        try:
            rec = {"episode": int(float(r["episode"])), "updated": int(float(r.get("updated", 0)))}
            for p in PROXIES:
                rec[p] = float(r[f"weight_{p}"])
                raw = r.get(f"corr_{p}", "")
                rec[f"corr_{p}"] = float(raw) if raw not in ("", None) else None
            out.append(rec)
        except (KeyError, TypeError, ValueError):
            continue
    return out


def best_final_curves(entries, bench="superblue18"):
    """每个 seed 先做 best-so-far，再跨 seed 平均 —— 与报告用的「mean best」口径一致。

    返回 (episodes, mean_best_so_far, mean_final_at_end)。
    只保留所有 seed 都有的评估点，保证逐点平均有意义。
    """
    per_seed = {}
    for seed, root, variant in entries:
        rows = physical_rows(root, variant, bench, seed)
        if not rows:
            continue
        eps, raw, best, bs = [], [], float("inf"), []
        for ep, v in rows:
            best = min(best, v / 1e6)
            eps.append(ep)
            raw.append(v / 1e6)
            bs.append(best)
        per_seed[seed] = (eps, bs, raw)

    if not per_seed:
        return [], [], None

    common = None
    for eps, _, _ in per_seed.values():
        common = set(eps) if common is None else (common & set(eps))
    grid = sorted(common or [])

    mean_bs = []
    for ep in grid:
        vals = []
        for eps, bs, _ in per_seed.values():
            vals.append(bs[eps.index(ep)])
        mean_bs.append(statistics.mean(vals))

    # final = 每个 seed 最后一次评估值，再跨 seed 平均（用各自最后一行，不要求同 episode）
    finals = [raw[-1] for _, _, raw in per_seed.values()]
    return grid, mean_bs, statistics.mean(finals)


ARMS = [
    ("Baseline (EXPlace weights)", "#9e9e9e", {
        "superblue18": (f"{RUN}/20261119_174820", "fixed_global"),
        "superblue1": (f"{RUN}/20261121_superblue1_repro", "fixed_global")}),
    ("Adaptive (orig init)", "#90caf9", {
        "superblue18": (f"{RUN}/20261119_174820", "adaptive_global"),
        "superblue1": (f"{RUN}/20261121_superblue1_repro", "adaptive_global")}),
    ("df-heavy frozen (C)", "#a5d6a7", {
        "superblue18": (f"{RUN}/20261121_dfheavy", "fixed_global"),
        "superblue1": (f"{RUN}/20261122_dfheavy_superblue1", "fixed_global")}),
    ("df=0.33 warm (B)", "#66bb6a", {
        "superblue18": (f"{RUN}/20261122_warmstart_dfinit", "adaptive_global"),
        "superblue1": (f"{RUN}/20261122_warmstart_dfinit", "adaptive_global")}),
    ("df=0.40 warm", "#2e7d32", {
        "superblue18": (f"{RUN}/20261123_dfscan_040", "adaptive_global"),
        "superblue1": None}),
    ("df=0.50 warm", "#1b5e20", {
        "superblue18": (f"{RUN}/20261123_dfscan_050", "adaptive_global"),
        "superblue1": None}),
    ("hier-heavy warm (H1)", "#ffb74d", {
        "superblue18": (f"{RUN}/20261124_H1_hierheavy_adapt", "adaptive_global"),
        "superblue1": (f"{RUN}/20261124_H1_hierheavy_adapt", "adaptive_global")}),
    ("df+hier warm (H2)", "#e65100", {
        "superblue18": (f"{RUN}/20261124_H2_dfhierheavy_adapt", "adaptive_global"),
        "superblue1": (f"{RUN}/20261124_H2_dfhierheavy_adapt", "adaptive_global")}),
]


# ---------------------------------------------------------------- fig1
def fig1(outdir):
    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE)
    for ax, bench in zip(axes, ["superblue18", "superblue1"]):
        rows = []
        for label, color, src in ARMS:
            s = src.get(bench)
            if s is None:
                continue
            bests, _ = best_final(s[0], s[1], bench)
            if not bests:
                continue
            mean = statistics.mean(bests)
            rows.append((label, mean, 100 * (mean - BASE[bench]) / BASE[bench], color, len(bests)))
        rows.sort(key=lambda r: r[2])           # best (most negative) on top

        labels = [r[0] for r in rows]
        vals = [r[1] / 1e6 for r in rows]
        pcts = [r[2] for r in rows]
        y = np.arange(len(rows))

        bars = ax.barh(y, vals, color=[rgba(r[3], 0.88) for r in rows],
                       edgecolor="black", linewidth=0.8, height=0.68)
        ax.invert_yaxis()
        ax.set_yticks(y)
        ax.set_yticklabels([f"{r[0]}  (n={r[4]})" for r in rows], fontsize=10)
        base = BASE[bench] / 1e6
        ax.axvline(base, color="black", ls="--", lw=1.6, zorder=0)
        ax.set_xlim(0, max(vals) * 1.42)
        ax.set_xlabel("mean best GP-HPWL  [M]   (lower is better)")

        # 绝对值和相对改善都写在条上：百分比放大加粗，越绿越靠上
        for bar, val, pct, row in zip(bars, vals, pcts, rows):
            r, g, b, _ = rgba(row[3], 1.0)
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            inside_color = "black" if lum > 0.62 else "white"
            ax.text(val * 0.02, bar.get_y() + bar.get_height() / 2, f"{val:.1f}M",
                    va="center", ha="left", fontsize=9.5, color=inside_color, fontweight="bold")
            ax.text(val + max(vals) * 0.012, bar.get_y() + bar.get_height() / 2, f"{pct:+.2f}%",
                    va="center", ha="left", fontsize=14.5, fontweight="bold",
                    color="#1b5e20" if pct < -3 else ("#2e7d32" if pct < -1 else "#616161"))
        ax.set_title(bench, pad=10)

    fig.suptitle("Reward-weight direction vs EXPlace baseline   (number = improvement in mean best GP-HPWL)",
                 fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path = os.path.join(outdir, "fig1_directions.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


# ---------------------------------------------------------------- fig2
def fig2(outdir):
    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE)

    ax = axes[0]
    for seed, ls in zip(["3", "7"], ["-", "--"]):
        ser = weights_series(f"{RUN}/20261123_ep15000", "superblue18", seed)
        if not ser:
            continue
        ep = [s["episode"] for s in ser]
        ax.plot(ep, [s["df"] for s in ser], ls, color="#2e7d32", lw=2,
                marker="o", ms=3, label=f"df weight (seed {seed})")
        ax.plot(ep, [s["reg"] for s in ser], ls, color="#c62828", lw=1.6,
                marker="s", ms=2.6, alpha=0.85, label=f"reg weight (seed {seed})")
    ax.axvspan(6000, 15000, color="#2e7d32", alpha=0.07)
    ax.annotate("plateau after ~ep6000", xy=(11000, 0.585), xytext=(4200, 0.72),
                fontsize=10, color="#2e7d32", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="#2e7d32"))
    ax.set_xlabel("episode")
    ax.set_ylabel("reward weight")
    ax.set_title("How the weights evolve and converge")
    ax.set_ylim(0, 0.82)
    ax.legend(fontsize=8.5, ncol=2, loc="lower left")

    ax = axes[1]
    ser = weights_series(f"{RUN}/20261123_ep15000", "superblue18", "3")
    if ser:
        sub = [s for s in ser if s.get("corr_df") is not None]
        ep = [s["episode"] for s in sub]
        ax.plot(ep, [s["corr_df"] for s in sub], "-o", ms=3.5, color="#2e7d32",
                lw=2, label="corr(df, PPA penalty)")
        ax.plot(ep, [s["corr_reg"] for s in sub], "-s", ms=3.5, color="#c62828",
                lw=2, label="corr(reg, PPA penalty)")
        ax.axhline(0, color="black", lw=1.2, ls="--")
        ax.fill_between(ep, 0, 1, color="#2e7d32", alpha=0.05)
        ax.fill_between(ep, -1, 0, color="#c62828", alpha=0.05)
        ax.text(250, 0.70, "df predicts PPA  ->  up-weight", color="#2e7d32", fontsize=9.5)
        ax.text(250, -0.86, "reg anti-correlates  ->  down-weight", color="#c62828", fontsize=9.5)
    ax.set_xlabel("episode")
    ax.set_ylabel("Spearman correlation with PPA penalty")
    ax.set_title("Why the weights move: rank correlation (seed 3)")
    ax.set_ylim(-1, 1)
    ax.legend(fontsize=9.5, loc="center right")

    fig.suptitle("Weight convergence and the correlation signal driving it (sb18, 15000 eps, df-heavy init)",
                 fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path = os.path.join(outdir, "fig2_convergence.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


# ---------------------------------------------------------------- fig3
def fig3(outdir):
    """Radar: probe-derived weight direction (4 learnable proxies, sum=0.95)."""
    probes = {"superblue18": ["3", "7"], "superblue1": ["3", "7", "11"]}
    angles = np.linspace(0, 2 * np.pi, len(PROXIES), endpoint=False).tolist()
    angles += angles[:1]

    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE, subplot_kw=dict(polar=True))
    seed_colors = {"3": "#1e88e5", "7": "#e65100", "11": "#6a1b9a"}

    for ax, bench in zip(axes, ["superblue18", "superblue1"]):
        for seed in probes[bench]:
            ser = weights_series(f"{RUN}/20261124_probe_rest", bench, seed)
            if not ser:
                ser = weights_series(f"{RUN}/20261124_probe_sb18", bench, seed)
            upd = [s for s in ser if s["updated"] == 1]
            if not upd:
                continue
            last = upd[-1]
            vals = [last[p] for p in PROXIES]
            vals += vals[:1]
            ax.plot(angles, vals, "-o", lw=2, color=seed_colors[seed], label=f"seed {seed}")
            ax.fill(angles, vals, color=seed_colors[seed], alpha=0.13)
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(PROXIES, fontsize=12, fontweight="bold")
        ax.set_ylim(0, 0.65)
        ax.set_yticks([0.15, 0.30, 0.45, 0.60])
        ax.set_yticklabels(["0.15", "0.30", "0.45", "0.60"], fontsize=8.5, color="grey")
        ax.set_title(f"{bench}  (probe @500 eps)", pad=18)
        ax.legend(loc="upper right", bbox_to_anchor=(1.16, 1.10), fontsize=9)

    fig.suptitle("Probe-derived weight direction: sb18 consistently points to df; sb1 is inconsistent",
                 fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    path = os.path.join(outdir, "fig3_probe_radar.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


# ---------------------------------------------------------------- fig4
def fig4(outdir):
    """评估频率：左=汇总，右=对应的 best-so-far 曲线（同一批实验）。"""
    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE)

    INTERVALS = [
        (50, f"{RUN}/20261122_eval50", "eval=50  (60 evals)", "#90caf9", "--"),
        (100, f"{RUN}/20261122_eval100", "eval=100 (30 evals)  <- best", "#2e7d32", "-"),
        (200, f"{RUN}/20261119_174820", "eval=200 (15 evals)", "#bdbdbd", ":"),
    ]
    SEEDS_27 = ["3", "7"]

    # ---- 左：三个 eval 间隔的 mean best（与右图同源）----
    ax = axes[0]
    labels, vals, colors = [], [], []
    for iv, root, label, color, _ in INTERVALS:
        eps, bs, fin = best_final_curves(
            [(s, root, "adaptive_global") for s in SEEDS_27], "superblue18")
        if not eps:
            continue
        labels.append(f"eval={iv}")
        vals.append(bs[-1])
        colors.append(color)
    x = np.arange(len(labels))
    bars = ax.bar(x, vals, 0.55, color=[rgba(c, 0.92) for c in colors],
                  edgecolor="black", linewidth=0.7, zorder=3)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.12, f"{v:.1f}M",
                ha="center", fontsize=11.5, fontweight="bold")
    best_i = vals.index(min(vals))
    ax.set_xticks(x)
    ax.set_xticklabels([lbl + (chr(10) + "WINNER") if i == best_i else lbl
                        for i, lbl in enumerate(labels)], fontsize=11)
    ax.set_xlabel("evaluation interval  [episodes]")
    ax.set_ylabel("mean best GP-HPWL  [M]")
    ax.set_title("Evaluation frequency (sb18, seeds 3/7)")
    ax.set_ylim(min(vals) - 1.6, max(vals) + 1.4)
    ax.grid(axis="y", alpha=0.3, ls="--")

    # ---- 右：同一批实验的 best-so-far 曲线 ----
    ax = axes[1]
    allv = []
    for iv, root, label, color, ls in INTERVALS:
        eps, bs, fin = best_final_curves(
            [(s, root, "adaptive_global") for s in SEEDS_27], "superblue18")
        if not eps:
            continue
        allv.extend(bs)
        ax.plot(eps, bs, ls, color=color, lw=2.6, marker="o", ms=4.2,
                markerfacecolor="white", markeredgewidth=1.3, label=label, zorder=3)
        ax.plot([eps[-1]], [bs[-1]], "o", ms=10, color=color, mec="white", mew=1.3, zorder=5)
        ax.annotate(f"{bs[-1]:.1f}", xy=(eps[-1], bs[-1]), textcoords="offset points",
                    xytext=(6, -3), fontsize=9.5, color=color, fontweight="bold")
    ax.set_xlabel("episode")
    ax.set_ylabel("best-so-far GP-HPWL  [M]")
    ax.set_title("Same three arms: best-so-far curves")
    ax.set_xlim(-100, 3600)
    if allv:
        ax.set_ylim(min(allv) - 1.0, max(allv) + 1.6)
    ax.grid(alpha=0.3, ls="--")
    ax.legend(fontsize=9, loc="upper right", framealpha=0.95)

    fig.suptitle("Evaluation frequency: denser evaluation does NOT help "
                 "(eval=100 best, eval=50 wastes wall-clock)",
                 fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    path = os.path.join(outdir, "fig4_eval_frequency.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig8_training(outdir):
    """训练长度 / 预算：6 条历史 run 的 best-so-far 曲线（标签含参数）。"""
    ax = None
    fig, ax = plt.subplots(figsize=FIGSIZE)
    R, S = RUN, SEEDS
    SERIES = [
        ("fixed | orig w | 1500ep ev100",
         [(s, f"{R}/global_multidesign_legacy_20261008_111740", "fixed_global") for s in S],
         "#9e9e9e", "--", 2.0, -200),
        ("adaptive | orig w | 3000ep ev200",
         [(s, f"{R}/20261119_174820", "adaptive_global") for s in S],
         "#1565c0", "-", 2.6, -100),
        ("adaptive | orig w | 10000ep ev200",
         [(s, f"{R}/20261122_ep10000", "adaptive_global") for s in S],
         "#ef6c00", "-", 2.6, 0),
        ("adaptive | warm df.33 | 3000ep ev200",
         [(s, f"{R}/20261122_warmstart_dfinit", "adaptive_global") for s in S],
         "#66bb6a", "--", 2.4, 120),
        ("adaptive | warm df.33 | 15000ep ev200",
         [(s, f"{R}/20261123_ep15000", "adaptive_global") for s in ["3", "7"]],
         "#0d47a1", "-", 2.6, 0),
        ("adaptive | probe warm (P) | 3000ep ev200",
         [(s, f"{R}/20261124_P_superblue18_s{s}", "adaptive_global") for s in S],
         "#1b5e20", "-.", 2.4, 300),
    ]
    allv = []
    for label, entries, color, ls, lw, xoff in SERIES:
        eps, bs, fin = best_final_curves(entries)
        if not eps:
            continue
        allv.extend(bs)
        allv.append(fin)
        ax.plot(eps, bs, ls, color=color, lw=lw, label=label, zorder=3)
        xend = eps[-1] + xoff
        ax.plot([xend], [bs[-1]], "o", ms=9.5, color=color, mec="white", mew=1.2, zorder=5)
        ax.plot([xend], [fin], "s", ms=8, color="white", mec=color, mew=1.9, zorder=5)
        ax.plot([xend, xend], [bs[-1], fin], ":", color=color, lw=1.3, zorder=4)
        ax.annotate(f"{fin:.1f}", xy=(xend, fin), textcoords="offset points",
                    xytext=(6, 1), fontsize=8.2, color=color, fontweight="bold")
    ax.set_xlabel("episode")
    ax.set_ylabel("best-so-far GP-HPWL  [M]")
    ax.set_title("Training budget / initial weights (sb18) — parameters in legend")
    ax.text(0.015, 0.02, "● best-so-far at end   □ final (last eval)",
            transform=ax.transAxes, ha="left", va="bottom", fontsize=8.2,
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#bdbdbd", alpha=0.95))
    ax.set_xlim(-300, 20500)
    if allv:
        ax.set_ylim(min(allv) - 1.2, max(allv) + 2.2)
    ax.grid(alpha=0.3, ls="--")
    ax.legend(fontsize=8.2, loc="upper right", framealpha=0.95)
    fig.tight_layout()
    path = os.path.join(outdir, "fig8_training_budget.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig5(outdir):
    """Annotated heatmap: every cell prints its exact value."""
    arms = [
        ("Baseline (EXPlace)", f"{RUN}/20261119_174820", "fixed_global"),
        ("Adaptive (orig init)", f"{RUN}/20261119_174820", "adaptive_global"),
        ("df heavy frozen (C)", f"{RUN}/20261121_dfheavy", "fixed_global"),
        ("df=0.33 warm (B)", f"{RUN}/20261122_warmstart_dfinit", "adaptive_global"),
        ("df=0.40 warm", f"{RUN}/20261123_dfscan_040", "adaptive_global"),
        ("df=0.50 warm", f"{RUN}/20261123_dfscan_050", "adaptive_global"),
        ("hier-heavy warm (H1)", f"{RUN}/20261124_H1_hierheavy_adapt", "adaptive_global"),
        ("df+hier warm (H2)", f"{RUN}/20261124_H2_dfhierheavy_adapt", "adaptive_global"),
        ("15000 eps", f"{RUN}/20261123_ep15000", "adaptive_global"),
    ]
    STATIC = {"Baseline (EXPlace)": {"reg": 0.45, "hier": 0.20, "df": 0.15, "wire": 0.15}}
    labels, matrix = [], []
    for label, root, variant in arms:
        if label in STATIC:
            labels.append(f"{label}  (fixed)")
            matrix.append([STATIC[label][p] for p in PROXIES])
            continue
        series = []
        for seed in SEEDS:
            s = weights_series(root, "superblue18", seed, variant)
            if s:
                series.append(s[-1])
        if not series:
            continue
        labels.append(f"{label}  (n={len(series)})")
        matrix.append([statistics.mean(x[p] for x in series) for p in PROXIES])
    matrix = np.array(matrix)

    fig, ax = plt.subplots(figsize=FIGSIZE)
    im = ax.imshow(matrix, cmap="YlGn", aspect="auto", vmin=0, vmax=0.6)
    ax.set_xticks(np.arange(len(PROXIES)))
    ax.set_xticklabels([p.upper() for p in PROXIES], fontsize=13, fontweight="bold")
    ax.set_yticks(np.arange(len(labels)))
    ax.set_yticklabels(labels, fontsize=10.5)
    ax.grid(False)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix[i, j]
            ax.text(j, i, f"{v:.3f}", ha="center", va="center", fontsize=12,
                    fontweight="bold", color="white" if v > 0.35 else "black")
    # 标出每行的主导项
    for i in range(matrix.shape[0]):
        j = int(np.argmax(matrix[i]))
        ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False,
                                   edgecolor="#c62828", lw=3))
    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("final weight value", fontsize=10)
    ax.set_title("Final reward weight per arm (sb18). Red box = dominant proxy of that arm",
                 fontsize=12.5, fontweight="bold", pad=12)

    fig.tight_layout()
    path = os.path.join(outdir, "fig5_weight_heatmap.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig6_heavy(outdir):
    """不同 heavy 方向的 best-so-far 曲线对比（都是 sb18, 3000ep ev200）。"""
    R = RUN
    S = SEEDS
    SERIES = [
        # label, entries, color, ls, lw, xoff
        ("baseline [.45,.20,.15,.15] = reg-heavy",
         [(s, f"{R}/20261119_174820", "fixed_global") for s in S],
         "#9e9e9e", "--", 2.0, -420),
        ("uniform [.24 x4] = no direction",
         [(s, f"{R}/20261124_B0u_sb18", "adaptive_global") for s in S],
         "#5c6bc0", ":", 2.4, -260),
        ("df-heavy frozen [.19,.29,.33,.14]",
         [(s, f"{R}/20261121_dfheavy", "fixed_global") for s in S],
         "#a5d6a7", "-", 2.0, -300),
        ("df=.33 warm [.19,.29,.33,.14]",
         [(s, f"{R}/20261122_warmstart_dfinit", "adaptive_global") for s in S],
         "#66bb6a", "-", 2.4, -100),
        ("df=.40 warm [.15,.25,.40,.15]",
         [(s, f"{R}/20261123_dfscan_040", "adaptive_global") for s in S],
         "#2e7d32", "-", 2.4, 120),
        ("df=.50 warm [.10,.20,.50,.15]",
         [(s, f"{R}/20261123_dfscan_050", "adaptive_global") for s in S],
         "#1b5e20", "-", 2.4, 340),
        ("hier-heavy H1 [.20,.45,.20,.10]",
         [(s, f"{R}/20261124_H1_hierheavy_adapt", "adaptive_global") for s in S],
         "#ffb74d", "-", 2.4, 560),
        ("df+hier H2 [.10,.30,.45,.10]",
         [(s, f"{R}/20261124_H2_dfhierheavy_adapt", "adaptive_global") for s in S],
         "#e65100", "-", 2.8, 780),
    ]

    fig, ax = plt.subplots(figsize=FIGSIZE)
    allv = []
    rows = []
    for label, entries, color, ls, lw, xoff in SERIES:
        eps, seq, yfinal = best_final_curves(entries)
        if not eps:
            continue
        allv.extend(seq)
        allv.append(yfinal)
        ax.plot(eps, seq, ls, color=color, lw=lw, label=label, zorder=3)

        xend = eps[-1] + xoff
        ybest = seq[-1]
        n_seeds = sum(1 for s, r, v_ in entries if physical_rows(r, v_, "superblue18", s))
        ax.plot([xend], [ybest], "o", ms=10, color=color, mec="white", mew=1.3, zorder=5)
        ax.plot([xend], [yfinal], "s", ms=8.5, color="white", mec=color, mew=2.0, zorder=5)
        ax.plot([xend, xend], [ybest, yfinal], ":", color=color, lw=1.4, zorder=4)
        ax.annotate(f"{ybest:.1f}", xy=(xend, ybest), textcoords="offset points",
                    xytext=(0, -16), ha="center", fontsize=8.6, color=color, fontweight="bold")
        rows.append((label, n_seeds, ybest, yfinal))

    ax.set_xlabel("episode")
    ax.set_ylabel("best-so-far GP-HPWL  [M]")
    ax.set_title("Heavy-direction comparison (sb18, 3000 eps, ev200) — ● best / □ final")
    ax.set_xlim(-300, 6400)
    if allv:
        ax.set_ylim(min(allv) - 1.5, max(allv) + 2.5)
    ax.grid(alpha=0.3, ls="--")
    ax.legend(fontsize=8.6, loc="upper right", framealpha=0.95, title="direction (reg,hier,df,wire)",
              title_fontsize=8.6)
    fig.tight_layout()
    path = os.path.join(outdir, "fig6_heavy_directions.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)

    for label, n_seeds, yb, yf in sorted(rows, key=lambda r: r[2]):
        print(f"{label:40} {n_seeds} {yb:6.1f} {yf:7.1f} {yf - yb:+6.1f}")
    return path


def fig7_probe(outdir):
    """探针策略：左=逐 seed 配对（归一化到 B0=100%），右=best/final 归一化柱状。"""
    R = RUN
    S = SEEDS
    BENCH = ["superblue18", "superblue1"]

    def arm_best_final(bench):
        """返回 {arm: ({seed: best}, ({seed: final}) )}，单位 M。"""
        specs = {
            "B0": [(s, f"{R}/20261124_B0_sb18", "adaptive_global") for s in S] if bench == "superblue18"
                  else [(s, f"{R}/20261124_B0_sb1", "adaptive_global") for s in S],
            "uniform": [(s, f"{R}/20261124_B0u_sb18", "adaptive_global") for s in S] if bench == "superblue18" else None,
            "P": [(s, f"{R}/20261124_P_{'superblue18' if bench == 'superblue18' else 'superblue1'}_s{s}", "adaptive_global") for s in S],
        }
        out = {}
        for arm, entries in specs.items():
            if not entries:
                continue
            bests, finals = {}, {}
            for seed, root, variant in entries:
                eps, bs, fin = best_final_curves([(seed, root, variant)], bench)
                if eps:
                    bests[seed] = bs[-1]
                    finals[seed] = fin
            if bests:
                out[arm] = (bests, finals)
        return out

    data = {b: arm_best_final(b) for b in BENCH}

    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE)

    # ---------- 左：逐 seed 配对 dumbbell ----------
    ax = axes[0]
    rows, ylabels, divider = [], [], None
    for bench in BENCH:
        for seed in S:
            b = data[bench].get("B0", ({}, {}))[0].get(seed)
            pv = data[bench].get("P", ({}, {}))[0].get(seed)
            if b is None or pv is None:
                continue
            u = data[bench].get("uniform", ({}, {}))[0].get(seed)
            rows.append((bench, seed, b, pv, u))
        if bench == BENCH[0]:
            divider = len(rows) - 0.5

    for i, (bench, seed, b, pv, u) in enumerate(rows):
        pc_b = 100.0
        pc_p = 100.0 * pv / b
        ax.plot([pc_b, pc_p], [i, i], "-", color="#9e9e9e", lw=2.4, zorder=2)
        ax.scatter([pc_b], [i], s=95, color="#ef6c00", edgecolors="black", zorder=3)
        ax.scatter([pc_p], [i], s=95, color="#2e7d32", edgecolors="black", zorder=3)
        if u is not None:
            ax.scatter([100.0 * u / b], [i], s=70, marker="D", color="#5c6bc0",
                       edgecolors="black", zorder=3)
        ax.annotate(f"{100 * (pv - b) / b:+.2f}%", xy=(min(pc_p, pc_b) - 0.55, i),
                    ha="right", va="center", fontsize=10, fontweight="bold",
                    color="#1b5e20")
        ylabels.append(f"{bench.replace('superblue','sb')} s{seed}")

    ax.axvline(100, color="#ef6c00", ls="--", lw=1.4, zorder=1)
    if divider:
        ax.axhline(divider, color="#bdbdbd", lw=1.0, ls=":")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(ylabels, fontsize=10)
    ax.invert_yaxis()
    ax.set_xlabel("best GP-HPWL  [% of that seed's B0]")
    ax.set_title("Per-seed paired comparison: P vs B0 (all 6 improve)")
    lo = min(100 * r[3] / r[2] for r in rows)
    ax.set_xlim(lo - 7, 104)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker="o", ls="", ms=9, mfc="#ef6c00", mec="black", label="B0 (3500ep, no probe)"),
               Line2D([], [], marker="o", ls="", ms=9, mfc="#2e7d32", mec="black", label="P (500 probe + 3000)"),
               Line2D([], [], marker="D", ls="", ms=7, mfc="#5c6bc0", mec="black", label="uniform (no direction, sb18)")]
    ax.legend(handles=handles, fontsize=8.2, loc="lower left", framealpha=0.95)
    ax.grid(axis="x", alpha=0.3, ls="--")

    # ---------- 右：best / final 归一化柱状 ----------
    ax = axes[1]
    arm_specs = [("B0", "#ef6c00"), ("uniform", "#5c6bc0"), ("P", "#2e7d32")]
    positions, ticklabels = [], []
    xpos = 0.0
    for bench in BENCH:
        base_b = statistics.mean(data[bench]["B0"][0].values())
        base_f = statistics.mean(data[bench]["B0"][1].values())
        for arm, color in arm_specs:
            if arm not in data[bench]:
                continue
            bb = 100.0 * statistics.mean(data[bench][arm][0].values()) / base_b
            ff = 100.0 * statistics.mean(data[bench][arm][1].values()) / base_f
            ax.bar(xpos - 0.19, bb, 0.36, color=rgba(color, 0.92), edgecolor="black",
                   linewidth=0.7, zorder=3)
            ax.bar(xpos + 0.19, ff, 0.36, color=rgba(color, 0.35), edgecolor="black",
                   linewidth=0.7, zorder=3)
            ax.text(xpos - 0.19, bb - 0.6, f"{bb:.1f}", ha="center", va="top",
                    fontsize=9, fontweight="bold", color="white", zorder=5)
            ax.text(xpos + 0.19, ff - 0.6, f"{ff:.1f}", ha="center", va="top",
                    fontsize=8.5, color="#37474f", zorder=5)
            positions.append(xpos)
            ticklabels.append(f"{bench.replace('superblue','sb')}{chr(10)}{arm}")
            xpos += 1.0
        xpos += 0.6

    ax.axhline(100, color="black", ls="--", lw=1.2, zorder=2)
    ax.set_xticks(positions)
    ax.set_xticklabels(ticklabels, fontsize=8.6)
    ax.set_ylabel("GP-HPWL  [% of that benchmark's B0]")
    ax.set_title("best (solid) vs final (light): P improves both")
    lo2 = min(min(ax.patches[i].get_height() for i in range(len(ax.patches))), 100)
    ax.set_ylim(min(90.0, lo2 - 1.5), 103.5)
    ax.grid(axis="y", alpha=0.3, ls="--")

    fig.suptitle("Probe strategy at equal budget (3500 eps): P beats B0 on 6/6 seed pairs, "
                 "larger gain on the bigger design", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    path = os.path.join(outdir, "fig7_probe_strategy.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


# ------------------------------------------------------- fig9/fig10 (2026-11-26 批次)
ARCHIVE = "experiment_records"


def archive_rows(relative):
    """读 script/archive_queue_20261126.py 生成的归档表（不做任何手写）。"""
    path = os.path.join(ARCHIVE, relative)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"缺少 {path}：先跑 script/archive_queue_20261126.py")
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def fig9_e10_terrain(outdir):
    """E10: (df x hier) 冻结网格的地形（左热力图，右同 hier 扫 df）。"""
    rows = archive_rows(os.path.join("20261126_e10_grid", "grid_summary.csv"))
    dfs = sorted({float(r["df"]) for r in rows})
    hiers = sorted({float(r["hier"]) for r in rows}, reverse=True)
    best, pct = {}, {}
    for r in rows:
        key = (float(r["hier"]), float(r["df"]))
        best[key] = float(r["best_gp_hpwl"]) / 1e6
        pct[key] = float(r["pct_vs_baseline"])
    grid = np.full((len(hiers), len(dfs)), np.nan)
    for i, h in enumerate(hiers):
        for j, d in enumerate(dfs):
            if (h, d) in pct:
                grid[i, j] = pct[(h, d)]
    champion = min(best, key=best.get)

    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE,
                             gridspec_kw={"width_ratios": [1.25, 1.0]})
    ax = axes[0]
    im = ax.imshow(np.ma.masked_invalid(grid), cmap="RdYlGn_r",
                   vmin=-4, vmax=1.5, aspect="auto")
    for i, h in enumerate(hiers):
        for j, d in enumerate(dfs):
            if np.isnan(grid[i, j]):
                ax.text(j, i, "reg=0\n(排除)", ha="center", va="center",
                        fontsize=8.5, color="#616161")
                continue
            ax.text(j, i, f"{best[(h, d)]:.1f}M\n{pct[(h, d)]:+.2f}%",
                    ha="center", va="center", fontsize=10, fontweight="bold",
                    color="white" if abs(grid[i, j]) > 2.4 else "black")
    ax.set_xticks(range(len(dfs)))
    ax.set_xticklabels([f"{d:.2f}" for d in dfs])
    ax.set_yticks(range(len(hiers)))
    ax.set_yticklabels([f"{h:.2f}" for h in hiers])
    ax.set_xlabel("df weight (dose)")
    ax.set_ylabel("hier weight (dose)")
    ax.set_title("frozen grid: best GP-HPWL (M) and delta vs fixed_global")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.02)
    cb.set_label("vs baseline [%] (greener = better)")

    ax = axes[1]
    colors = ["#c62828", "#ef6c00", "#2e7d32", "#1565c0"]
    for h, color in zip(sorted({h for h in hiers}), colors):
        xs = [d for d in dfs if (h, d) in best]
        ys = [best[(h, d)] for d in xs]
        ax.plot(xs, ys, "o-", color=color, lw=2.2, ms=7, label=f"hier={h:.2f}")
    base = BASE["superblue18"] / 1e6
    ax.axhline(base, color="black", ls="--", lw=1.3)
    ax.annotate(f"fixed_global {base:.1f}M", xy=(dfs[0], base), xytext=(4, 6),
                textcoords="offset points", fontsize=9)
    ax.set_xlabel("df weight (dose)")
    ax.set_ylabel("best GP-HPWL [M]")
    ax.set_title("sweep df within each hier")
    ax.legend(fontsize=9, title="hier")

    seeds = " ".join(sorted({s for r in rows for s in r.get("seeds", "").split()}))
    fig.suptitle(
        f"E10 - frozen (df, hier) terrain (seeds {seeds}): best cell df={champion[1]:.2f} "
        f"hier={champion[0]:.2f} -> {best[champion]:.1f}M ({pct[champion]:+.2f}%)",
        fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path = os.path.join(outdir, "fig9_e10_terrain.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def fig10_e8_schedule(outdir):
    """E8: 评估调度两臂 vs fixed-200 控制臂（含每 seed 有效评估数）。"""
    rows = archive_rows(os.path.join("20261126_e8_eval_schedule", "arm_summary.csv"))
    per = archive_rows(os.path.join("20261126_e8_eval_schedule", "per_seed_metrics.csv"))
    ctrl_b, ctrl_f = best_final(f"{RUN}/20261119_174820", "adaptive_global", "superblue18")
    ctrl_best = statistics.mean(ctrl_b)

    palette = {"e8_frontloaded_14ev": "#2e7d32", "e8_halfbudget_8ev": "#ef6c00"}
    arms = [("fixed-200\n15 evals", ctrl_best, statistics.mean(ctrl_f), "#9e9e9e")]
    for r in sorted(rows, key=lambda r: -float(r["best_gp_hpwl"])):
        cfg = r["config"]
        arms.append((cfg.replace("e8_", ""),
                     float(r["best_gp_hpwl"]), float(r["final_gp_hpwl"]),
                     palette.get(cfg, "#1565c0")))

    fig, axes = plt.subplots(1, 2, figsize=FIGSIZE,
                             gridspec_kw={"width_ratios": [1.0, 1.1]})
    ax = axes[0]
    x = np.arange(len(arms))
    for i, (label, b, f, color) in enumerate(arms):
        ax.bar(i - 0.19, b / 1e6, 0.36, color=rgba(color, 0.92), edgecolor="black", lw=0.7)
        ax.bar(i + 0.19, f / 1e6, 0.36, color=rgba(color, 0.35), edgecolor="black", lw=0.7)
        ax.text(i - 0.19, b / 1e6 - 0.4, f"{b/1e6:.1f}", ha="center", va="top",
                fontsize=9, fontweight="bold", color="white")
        ax.text(i + 0.19, f / 1e6 - 0.4, f"{f/1e6:.1f}", ha="center", va="top",
                fontsize=8.5, color="#37474f")
        ax.text(i, max(b, f) / 1e6 + 0.9, f"{100*(b-ctrl_best)/ctrl_best:+.2f}%",
                ha="center", fontsize=9, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([a[0] for a in arms], fontsize=9)
    ax.set_ylabel("GP-HPWL [M]")
    ax.set_title("best (solid) vs final (light), mean over 3 seeds")
    ax.grid(axis="y", alpha=0.3, ls="--")

    ax = axes[1]
    for cfg, color in palette.items():
        pts = [r for r in per if r["config"] == cfg]
        ax.scatter([int(r["evals"]) for r in pts],
                   [float(r["best_gp_hpwl"]) / 1e6 for r in pts],
                   s=95, color=color, edgecolors="black", zorder=3,
                   label=cfg.replace("e8_", ""))
        for r in pts:
            ax.annotate(f"s{r['seed']} / invalid={r['invalid_evals']}",
                        (int(r["evals"]), float(r["best_gp_hpwl"]) / 1e6),
                        textcoords="offset points", xytext=(7, 3), fontsize=8.5)
    ax.axhline(ctrl_best / 1e6, color="black", ls="--", lw=1.3,
               label="fixed-200 control (15 evals)")
    ax.set_xlabel("valid physical evaluations per seed")
    ax.set_ylabel("best GP-HPWL [M]")
    ax.set_title("每 seed：有效评估数 vs best（少评估的 seed 更差）")
    ax.legend(fontsize=8.5, loc="lower right")
    seeds = " ".join(sorted({s for r in per for s in [r["seed"]]}))
    fig.suptitle(f"E8 - evaluation schedule on sb18 (seeds {seeds}): front-loading and "
                 f"halving both lose to fixed-200", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    path = os.path.join(outdir, "fig10_e8_schedule.png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="reports/group_meeting")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    for fn in (fig1, fig2, fig3, fig4, fig5, fig6_heavy, fig7_probe, fig8_training,
               fig9_e10_terrain, fig10_e8_schedule):
        try:
            print("wrote", fn(args.outdir))
        except Exception as exc:
            print(f"FAILED {fn.__name__}: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
