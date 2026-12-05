#!/usr/bin/env python3
"""ppo_stats 对照图：GAE vs 原 MC 路径（机制是否被激活 + PPA 有没有变化）。

四联图（横轴 episode）：
  1. critic_ev   价值函数解释方差（GAE 应更高）
  2. adv_std     优势幅度（MC 下近 0，GAE 归一化后 ≈1）
  3. kl_abs      策略改动幅度（是否失控）
  4. best-so-far gp_hpwl（机制变了，结果有没有变）

每组按 seed 取均值，带 ±1 sd 的阴影。

用法（服务器，数据在 long_runs 下）：
    /usr/bin/python3 script/plot_ppo_stats.py \
        --groups gae095=20261205_gae095_sb18_* mc_ctrl=20261205_mc_ctrl_sb18_* \
        --bench superblue18 --outdir reports/figures
"""

import argparse
import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "text": "#262626", "gray": "#595959", "red": "#C00000", "green": "#2E7D32"}
# 中文字体：本机是雅黑，服务器一般只有 Noto/文泉驿，按可用性回退
_CJK = ["Microsoft YaHei", "Noto Sans CJK SC", "Noto Sans SC", "WenQuanYi Zen Hei",
        "WenQuanYi Micro Hei", "SimHei", "DejaVu Sans"]
for _f in ("msyh.ttc", "msyhbd.ttc"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = _CJK
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["axes.unicode_minus"] = False


def read_series(pattern, name, bench):
    """返回 {seed: {episode: value}}，name = ppo 列名 或 'best'。"""
    out = {}
    for run in sorted(glob.glob(f"long_runs/{pattern}")):
        for sd in sorted(glob.glob(os.path.join(run, f"*/*/seed_*"))):
            if bench not in sd:
                continue
            seed = sd.rsplit("seed_", 1)[-1]
            if name == "best":
                pe = glob.glob(os.path.join(sd, "**", "physical_evaluations.csv"), recursive=True)
                if not pe:
                    continue
                best, series = None, {}
                for r in csv.DictReader(open(pe[0])):
                    try:
                        v = float(r["gp_hpwl"]) / 1e6
                    except (TypeError, ValueError):
                        continue
                    if r.get("valid", "1") in ("0", "False", "false"):
                        continue
                    best = v if best is None else min(best, v)
                    series[int(float(r["episode"]))] = best
                out[seed] = series
            else:
                ps = glob.glob(os.path.join(sd, "**", "ppo_stats.csv"), recursive=True)
                if not ps:
                    continue
                series = {}
                for r in csv.DictReader(open(ps[0])):
                    try:
                        ep = int(float(r["episode"]))
                        val = float(r[name])
                    except (TypeError, ValueError):
                        continue
                    if val == val:          # 跳过 nan
                        series[ep] = val
                out[seed] = series
    return out


def band(ax, data, color, label, smooth=20):
    if not data:
        return
    common = sorted(set.intersection(*[set(s) for s in data.values()])) if len(data) > 1 \
        else sorted(next(iter(data.values())))
    if len(common) < 3:
        return
    mat = np.array([[data[s][e] for e in common] for s in sorted(data)])
    mu = mat.mean(axis=0)
    if smooth > 1 and len(mu) > smooth:
        k = np.ones(smooth) / smooth
        mu_s = np.convolve(mu, k, mode="valid")
        sd_s = np.array([mat[:, i:i + smooth].mean(axis=1).std() for i in range(len(mu) - smooth + 1)])
        xs = common[smooth - 1:]
    else:
        mu_s, sd_s, xs = mu, mat.std(axis=0), common
    ax.plot(xs, mu_s, lw=2.2, color=color, label=label)
    ax.fill_between(xs, mu_s - sd_s, mu_s + sd_s, color=color, alpha=0.16, lw=0)


def style(ax, title, ylabel):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C["light"])
    ax.tick_params(colors=C["gray"], labelsize=9)
    ax.grid(True, color="#EAF1F8", lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, fontsize=11.5, color=C["deep"], loc="left", pad=6)
    ax.set_ylabel(ylabel, fontsize=9.5, color=C["gray"])
    ax.set_xlabel("episode", fontsize=9.5, color=C["gray"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", nargs="+", required=True, help="name=pattern")
    ap.add_argument("--bench", default="superblue18")
    ap.add_argument("--outdir", default="reports/figures")
    ap.add_argument("--name", default="fig_ppo_stats")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    groups = []
    for spec in args.groups:
        name, pattern = spec.split("=", 1)
        groups.append((name, pattern))
    palette = [C["green"], C["gray"], C["red"], C["mid"]]

    panels = [("critic_ev", "critic 解释方差", ""), ("adv_std", "优势标准差 adv_std", ""),
              ("kl_abs", "|KL(old‖new)|", ""), ("best", "best-so-far gp_hpwl", "M")]
    fig, axes = plt.subplots(1, 4, figsize=(15.5, 3.4), dpi=200)
    fig.patch.set_facecolor(C["page"])
    for ax, (key, title, unit) in zip(axes, panels):
        style(ax, title, unit)
        for (gname, pat), color in zip(groups, palette):
            band(ax, read_series(pat, key, args.bench), color, gname)
        if key in ("critic_ev", "kl_abs"):
            ax.axhline(0, color=C["gray"], lw=0.9)
    axes[0].legend(fontsize=9, frameon=False)
    fig.tight_layout()
    for ext in ("svg", "png"):
        path = os.path.join(args.outdir, f"{args.name}.{ext}")
        fig.savefig(path, facecolor=C["page"], dpi=200 if ext == "png" else None)
        print("wrote", path)
    plt.close(fig)


if __name__ == "__main__":
    main()
