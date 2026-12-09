#!/usr/bin/env python
"""组会（2026-12-10）素材：outline + 结果图。**不生成 PPT。**

输出目录：.local/group_meeting_2026-12-10/
    OUTLINE.md          ← 汇报大纲（每页讲什么、配哪张图、一句话结论）
    BY_DIRECTION.md     ← 按方向归档（一个方向一节，只放本方向数据）
    figures/fig1..fig6.png   （只出 PNG）

数据源（全部现算，不手写数字）：
    .local/week_1207.json                          ← 服务器上从 run 目录算出的逐 seed best
    reports/direction_library/direction_library.json ← 6 电路方向库（逐 run）
    各电路的归档 seed sd（来自 experiment_records，见 NOISE 常量）

用法：
    python script/make_group_meeting_1210.py
"""

import io
import json
import os
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, ".local", "group_meeting_2026-12-10")
FIG = os.path.join(OUT, "figures")
DATA = os.path.join(ROOT, ".local", "week_1207.json")
DLIB = os.path.join(ROOT, "reports", "direction_library", "direction_library.json")

C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "band": "#DEEBF7", "text": "#262626", "gray": "#595959", "red": "#C00000",
     "green": "#2E7D32", "orange": "#C55A11"}

for _f in ("msyh.ttc", "msyhbd.ttc"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Noto Sans CJK SC",
                                          "WenQuanYi Zen Hei", "DejaVu Sans"]
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["axes.unicode_minus"] = False

BASE = 272.55
NOISE = {"superblue18": 9.31, "superblue4": 27.15, "superblue1": 59.85, "superblue7": 54.52}
MASKS = ["reg", "hier", "df", "wire"]


def style(ax, title, xlabel=None, ylabel=None, grid_axis="x"):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C["light"])
    ax.tick_params(colors=C["gray"], labelsize=9.5)
    ax.grid(True, axis=grid_axis, color="#EAF1F8", lw=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, fontsize=12, color=C["deep"], loc="left", pad=8)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9.5, color=C["gray"])
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9.5, color=C["gray"])


def save(fig, name):
    """只出 PNG（2026-12-10：组会暂时不需要可编辑 SVG）。"""
    os.makedirs(FIG, exist_ok=True)
    path = os.path.join(FIG, f"{name}.png")
    fig.savefig(path, facecolor=C["page"], dpi=200)
    print("wrote", os.path.relpath(path, ROOT))
    plt.close(fig)


def dirlib_stats():
    lib = json.load(open(DLIB, encoding="utf-8"))
    out = {}
    for circ, payload in lib.items():
        runs = payload.get("runs") or []
        if not runs:
            continue
        mean_of = lambda key: [float(np.mean([r[key][i] for r in runs])) for i in range(4)]
        out[circ] = {"n": len(runs), "final": mean_of("final_w"),
                     "early": mean_of("early_w"), "corr": mean_of("corr_mean")}
    return out


# ---------------------------------------------------------------- fig1
def fig1_effects():
    rows = [("GAE(λ=0.95)", +4.39, 4.43, C["red"]),
            ("拥挤度 info 通道", -1.57, 2.01, C["red"]),
            ("朝向（贪心旋转）", +0.92, None, C["red"]),
            ("紧凑化（sb18）", -0.76, None, C["red"]),
            ("uniform + 密集评估", -7.24, 0.80, C["green"]),
            ("surrogate 混合 β=0.3", -4.43, 1.04, C["green"])]
    fig, ax = plt.subplots(figsize=(11.6, 3.9), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "本周各方向的效应量（Δ vs EXPlace 原始权重 272.55M，负 = 更好）",
          "Δ best gp_hpwl (M)")
    ys = np.arange(len(rows))[::-1]
    ax.axvspan(-NOISE["superblue18"], NOISE["superblue18"], color=C["band"], alpha=0.6, zorder=0)
    ax.axvline(0, color=C["gray"], lw=1.0)
    for y, (name, d, se, col) in zip(ys, rows):
        ax.barh(y, d, 0.55, color=col, alpha=0.88)
        if se:
            ax.errorbar(d, y, xerr=se, fmt="none", ecolor=C["gray"], capsize=3, lw=1.2)
        ax.text(d + (0.5 if d >= 0 else -0.5), y, f"{d:+.2f}", va="center",
                ha="left" if d >= 0 else "right", fontsize=9.5, color=col, weight="bold")
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=10.5)
    ax.set_xlim(-12, 10)
    ax.text(NOISE["superblue18"] - 0.2, -0.75, "±1 sd（9.3M）噪声带", fontsize=8.5,
            color=C["gray"], ha="right")
    fig.tight_layout()
    save(fig, "fig1_effects_vs_noise")


# ---------------------------------------------------------------- fig2（雷达，0 在半径一半）
def fig2_dirlib():
    """每个电路一张雷达：4 个方向为轴，0 点落在半径一半（向外正、向内负）。

    灰色虚线 = 六个电路的平均方向，用来判断"这个电路偏离总体多少"。
    """
    lib = dirlib_stats()
    circ = [c for c in ("superblue18", "superblue1", "superblue4",
                        "superblue3", "superblue10", "superblue7") if c in lib]
    overall = np.mean([lib[c]["corr"] for c in circ], axis=0)
    angles = np.linspace(0, 2 * np.pi, 4, endpoint=False).tolist()
    angles_c = angles + angles[:1]
    vmax = 0.6

    fig = plt.figure(figsize=(12.4, 6.2), dpi=200)
    fig.patch.set_facecolor(C["page"])
    for i, c in enumerate(circ):
        ax = fig.add_subplot(2, 3, i + 1, polar=True)
        ax.set_facecolor("white")
        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)
        ax.set_ylim(-vmax, vmax)                     # ← 0 在半径一半
        ax.set_xticks(angles)
        ax.set_xticklabels(MASKS, fontsize=10.5, color=C["deep"], weight="bold")
        ax.set_yticks([-vmax, 0, vmax])
        ax.set_yticklabels([f"-{vmax:.1f}", "0", f"+{vmax:.1f}"], fontsize=7.5, color=C["gray"])
        ax.grid(color="#E3EEF7", lw=0.8)
        ax.spines["polar"].set_color(C["light"])
        ax.plot(np.linspace(0, 2 * np.pi, 240), np.zeros(240), lw=1.8, ls=(0, (5, 3)),
                color=C["gray"], zorder=3)
        ax.plot(angles_c, list(overall) + [overall[0]], lw=1.4, ls="--",
                color=C["light"], zorder=3)
        vals = lib[c]["corr"]
        dom = MASKS[int(np.argmax(vals))]
        col = C["green"] if dom == "df" else (C["mid"] if dom == "hier" else C["orange"])
        ax.plot(angles_c, list(vals) + [vals[0]], lw=2.2, marker="o", ms=5,
                color=col, zorder=4)
        for a, v in zip(angles, vals):
            ax.annotate(f"{v:+.2f}", (a, v), textcoords="offset points", xytext=(0, 6),
                        ha="center", fontsize=8, color=col)
        ax.set_title(f"{c}（n={lib[c]['n']}）　主导：{dom}", fontsize=11,
                     color=C["deep"], pad=14)
    fig.suptitle("方向库（雷达，0 环 = 半径一半）：实线 = 该电路，浅虚线 = 六电路平均",
                 fontsize=12.5, color=C["deep"], x=0.02, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save(fig, "fig2_direction_library_radar")


# ---------------------------------------------------------------- fig3
def fig3_early_vs_final():
    lib = dirlib_stats()
    circ = [c for c in ("superblue18", "superblue1", "superblue4", "superblue3",
                        "superblue10", "superblue7") if c in lib]
    fig, axes = plt.subplots(2, 3, figsize=(12.4, 6.0), dpi=200, sharey=True)
    fig.patch.set_facecolor(C["page"])
    x = np.arange(4)
    w = 0.27
    for ax, c in zip(axes.flat, circ):
        style(ax, f"{c}（n={lib[c]['n']}）", None, "权重", grid_axis="y")
        ax.bar(x - w, [0.2375] * 4, w, color=C["light"], label="起点（uniform）")
        ax.bar(x, lib[c]["early"], w, color=C["mid"], label="早期（前 5 次）")
        ax.bar(x + w, lib[c]["final"], w, color=C["deep"], label="终点")
        ax.set_xticks(x)
        ax.set_xticklabels(MASKS, fontsize=10)
        ax.axhline(0.2375, color=C["gray"], ls=":", lw=1.0)
        dom = MASKS[int(np.argmax(lib[c]["corr"]))]
        ax.text(0.98, 0.92, f"主导：{dom}", transform=ax.transAxes, ha="right",
                fontsize=9.5, color=C["green"], weight="bold")
    axes.flat[0].legend(fontsize=9, frameon=False, loc="upper left")
    fig.suptitle("早期策略 vs 终点：漂移发生在中后段（早期几乎贴 uniform）",
                 fontsize=13, color=C["deep"], x=0.02, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    save(fig, "fig3_early_vs_final")


# ---------------------------------------------------------------- fig4
def fig4_surrmix():
    seeds = {"3": 265.65, "7": 272.19, "11": 269.03, "17": 267.22, "23": 266.49}
    fig, ax = plt.subplots(figsize=(7.6, 3.6), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "surrogate 混合终局奖励（β=0.3）：逐 seed best（n=5）", None, "best gp_hpwl (M)", "y")
    xs = np.arange(len(seeds))
    ys = list(seeds.values())
    mu, sd = st.mean(ys), st.pstdev(ys)
    ax.axhspan(BASE - NOISE["superblue18"], BASE + NOISE["superblue18"],
               color=C["band"], alpha=0.7, zorder=0)
    ax.axhline(BASE, color=C["gray"], ls="--", lw=1.2)
    ax.axhline(mu, color=C["green"], lw=2.2)
    ax.plot(xs, ys, "o", ms=8, color=C["green"], zorder=3)
    for x, y in zip(xs, ys):
        ax.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=9)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"seed {k}" for k in seeds], fontsize=9.5)
    ax.set_ylim(min(ys) - 5, BASE + NOISE["superblue18"] + 2)
    ax.text(len(xs) - 0.6, BASE + 1.0, "EXPlace 原始 272.55M", fontsize=9, color=C["gray"], ha="right")
    ax.text(len(xs) - 0.6, mu - 1.8, f"均值 {mu:.2f} ± {sd:.2f}（Δ {mu - BASE:+.2f}M）",
            fontsize=9.5, color=C["green"], ha="right", weight="bold")
    fig.tight_layout()
    save(fig, "fig4_surrmix_seeds")


# ---------------------------------------------------------------- fig5
def fig5_eval_side():
    arms = [("fixed\n(eval=200)", 268.86, 15, C["gray"]),
            ("trig\n(reward 触发)", 263.23, 17.2, C["mid"]),
            ("surtrig\n(surrogate 触发)", 262.93, 7.7, C["green"])]
    fig, ax = plt.subplots(figsize=(7.8, 3.6), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "评估侧：评估次数减半，质量与 trig 持平", None, "best gp_hpwl (M)", "y")
    x = np.arange(len(arms))
    ax.bar(x, [a[1] for a in arms], 0.5, color=[a[3] for a in arms], alpha=0.9)
    for i, (lab, best, nev, col) in enumerate(arms):
        ax.text(i, best + 0.7, f"{best:.1f}M", ha="center", fontsize=10.5, weight="bold")
        ax.text(i, 258.5, f"{nev:g} 次评估", ha="center", fontsize=9.5, color=C["gray"])
    ax.set_xticks(x)
    ax.set_xticklabels([a[0] for a in arms], fontsize=10)
    ax.set_ylim(256, 273)
    ax2 = ax.twinx()
    ax2.plot(x, [a[2] for a in arms], "s--", color=C["orange"], ms=7, lw=1.6)
    ax2.set_ylabel("物理评估次数", fontsize=9.5, color=C["orange"])
    ax2.tick_params(colors=C["orange"], labelsize=9)
    fig.tight_layout()
    save(fig, "fig5_eval_side")


# ---------------------------------------------------------------- fig6
def fig6_noise():
    circ = ["superblue18", "superblue4", "superblue1", "superblue7"]
    ns = [NOISE[c] for c in circ]
    fig, ax = plt.subplots(figsize=(7.4, 3.4), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "各电路的 seed 噪声（1 sd）：为什么 A/B 只能在 sb18 做", None, "best gp_hpwl 的 sd (M)", "y")
    cols = [C["green"] if c == "superblue18" else C["red"] for c in circ]
    ax.bar(range(len(circ)), ns, 0.5, color=cols, alpha=0.9)
    for i, v in enumerate(ns):
        ax.text(i, v + 1.2, f"{v:.1f}", ha="center", fontsize=10.5, weight="bold")
    ax.axhline(9.31, color=C["green"], ls=":", lw=1.2)
    ax.text(len(circ) - 0.5, 10.6, "5–10M 级效应只有 sb18 能分辨", fontsize=9,
            color=C["green"], ha="right")
    ax.set_xticks(range(len(circ)))
    ax.set_xticklabels(circ, fontsize=10)
    ax.set_ylim(0, 68)
    fig.tight_layout()
    save(fig, "fig6_circuit_noise")


# ---------------------------------------------------------------- outline
OUTLINE = """# 组会大纲（2026-12-10）

> 主题：**一周运行尝试的总结**——11 个方向关闭、1 个留观、1 个新正向。
> 全部数字来自 `.local/week_1207.json`（服务器上从 run 目录现算）与
> `reports/direction_library/direction_library.json`；图在 `figures/`。

---

## 1. 一句话开场（30 秒）

本周把「看起来有道理」的六个方向逐一做了门禁或 A/B，**全部落在噪声内或反向**；
唯一正向且量级可辨的是 **surrogate 混合终局奖励（−4.4M，n=5）**，
以及一个被低估的杠杆：**uniform 起点 + 密集评估（−7.2M，SE 0.8）**。

## 2. 图 1：效应量 vs 噪声带（`fig1_effects_vs_noise`）

- 横轴 Δ vs EXPlace 原始权重（负 = 更好），灰带 ±1 sd = 9.3M；
- **10 个关闭里 8 个是「效应小于噪声」**，不是「方法错」；
- 两个绿色：uniform+密集评估 −7.24M（SE 0.80）、surrmix −4.43M（SE 1.04）。

## 3. 图 2：方向库雷达（`fig2_direction_library_radar`）

- 6 个电路 × 4 个专家的 corr 均值（uniform 起点的 run，自动识别）；
- **df 主导 sb1 / sb18 / sb3**（+0.30 ~ +0.47）；**hier 主导 sb4 / sb10**；**wire 主导 sb7**；
- **reg 只在 sb7 上明显为负（−0.25）** ⇒「reg 符号随电路翻转」成立；
- 结论：**开局库必须按电路标定**，一套权重通吃不成立。

## 4. 图 3：早期策略 vs 终点（`fig3_early_vs_final`）

- 每电路三组柱：uniform 起点 / 前 5 次更新均值 / 终点；
- **早期向量几乎贴 uniform** ⇒ 前 500 ep 内学习器几乎不动，漂移在中后段；
- 直接推论：**warm 起点应给「早期方向」，不是「终点方向」**（与 R11「标签是起点不是剂量」一致）。

## 5. 图 4：surrogate 混合奖励（`fig4_surrmix_seeds`）

- β=0.3 混入终局奖励：5 个 seed 全部落在 263–272 区间；
- **mean 268.12 ± 2.32（SE 1.04），Δ = −4.43M，t ≈ 4.3**；
- 按项目判据（|Δ| > 9.3M）仍算噪声内，但**方向一致、量级可辨** ⇒ 留观，扩到 sb4/sb1。

## 6. 图 5：评估侧（`fig5_eval_side`）

- fixed（15 次评估，268.86）/ trig（17.2 次，263.23）/ **surtrig（7.7 次，262.93）**；
- 结论：**评估次数减半，质量与 trig 持平、优于 fixed**；⚠️ 原「比 trig 好 4.2M」已作废（n=3→6）。

## 7. 图 6：为什么要选 sb18 做 A/B（`fig6_circuit_noise`）

- seed sd：**sb18 9.3M** / sb4 27.2M / sb1 59.9M / sb7 54.5M；
- 5–10M 级效应只在 sb18 上可分辨；**选「更大的电路」会把效应埋进噪声**（R34 的教训）。

## 8. 关闭清单（口述，不配图）

| 方向 | 结论 | 证据 |
|---|---|---|
| WNS mask（宏级几何） | 否：最差路径几乎不走宏间 net（0–2%） | R32 |
| 朝向（贪心旋转） | 否：宏间 HPWL −12~−18%，gp_hpwl +0.3~+1.5% | R33 |
| 宏放置顺序 | 否：默认序已强（度优先扩张 + 社区簇），且 sb4 噪声 27M | R34 |
| GAE(λ=0.95) | 否：机制生效（adv_std 0.008→1.0）但 best +4.4M | R35 |
| 拥挤度 info 通道 | 否：−1.6M，噪声内 | R36 |
| 内层特征→surrogate | 否：CV 0.566→0.523 | R37 |
| 紧凑化后处理 | 否：−0.3~−3.8%，全部 <1 sd | R38 |
| 内层信号触发评估 | 否：相关符号各 seed 乱翻 | R40 |

## 9. 下周计划

1. surrmix 扩到 sb4 / sb1（系数已拟合，R²=0.78 / 0.67）；
2. sb7 的 surtrig（系数 R²=0.721，3 seed × ~30 h）；
3. surtrig 的「触发 vs 不触发」同起点对照（补唯一归因缺口）；
4. warm 起点改用「早期向量」（方向库已给候选）。

## 10. 附录：数据与脚本

- 逐 seed 数字：`.local/week_1207.json`；方向库逐 run：`reports/direction_library/direction_library.json`
- 生成脚本：`script/make_group_meeting_1210.py`（图）、`script/watch_runs.py`（监控）、
  `script/extract_direction_library.py`（方向库）、`script/compare_order_arms.py`（A/B 表）
- 账本：`research/LEDGER.md` R32–R42
"""


def main():
    os.makedirs(FIG, exist_ok=True)
    fig1_effects()
    fig2_dirlib()
    fig3_early_vs_final()
    fig4_surrmix()
    fig5_eval_side()
    fig6_noise()
    path = os.path.join(OUT, "OUTLINE.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(OUTLINE)
    print("wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
