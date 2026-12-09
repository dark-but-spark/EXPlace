#!/usr/bin/env python
"""组会 deck（2026-12-10）· 图表版：一页一张图，图旁注方法。

比「每实验一页文字」更轻：20 个实验压成 8 张图，每张图右侧固定三块
  · 方法：这张图上的数字是怎么来的（口径/公式/判据）
  · 实验组：对应的 long_runs 批次
  · 结论：一句话 + 判定色条

生成：
    python script/build_week_fig_deck_1210.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 组会_图表版_20261210.pptd --out .local/创新实践/组会_图表版_20261210.pptx
"""

import io
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECK = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
GM = os.path.join(DECK, "figures_gm")
SPEC = "组会_图表版_20261210.pptd"
DLIB = os.path.join(ROOT, "reports", "direction_library", "direction_library.json")

W, H = 960, 540
C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "band": "#DEEBF7", "text": "#262626", "gray": "#595959", "red": "#C00000",
     "green": "#2E7D32", "orange": "#C55A11"}
MD = "微软雅黑"
BASE = 272.55

for _f in ("msyh.ttc", "msyhbd.ttc"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Noto Sans CJK SC",
                                          "WenQuanYi Zen Hei", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False


def style(ax, title=None, xlabel=None, ylabel=None, grid="x"):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C["light"])
    ax.tick_params(colors=C["gray"], labelsize=10)
    ax.grid(True, axis=grid, color="#EAF1F8", lw=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, fontsize=12.5, color=C["deep"], loc="left", pad=8)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=10, color=C["gray"])
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=10, color=C["gray"])


def save(fig, name):
    os.makedirs(GM, exist_ok=True)
    p = os.path.join(GM, name + ".png")
    fig.savefig(p, facecolor=C["page"], dpi=200)
    print("wrote", os.path.relpath(p, ROOT))
    plt.close(fig)


# ---------------------------------------------------------------- 新图
def fig_start_direction():
    rows = [("sb18", 265.31, 1.38, BASE), ("sb4", 388.05, 9.40, 411.34),
            ("sb7", 910.60, 38.83, 907.84)]
    fig, ax = plt.subplots(figsize=(6.4, 3.9), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "uniform 起点 vs EXPlace 固定权重（Δ% 相对各自基线）", None,
          "Δ best gp_hpwl (%)", "y")
    x = np.arange(len(rows))
    d = [(b - f) / f * 100 for _, b, _, f in rows]
    e = [sd / f * 100 for _, _, sd, f in rows]
    cols = [C["green"] if v < 0 else C["red"] for v in d]
    ax.bar(x, d, 0.5, color=cols, alpha=0.9)
    ax.errorbar(x, d, yerr=e, fmt="none", ecolor=C["gray"], capsize=4, lw=1.3)
    for i, (v, ee) in enumerate(zip(d, e)):
        ax.text(i, v + (0.35 if v >= 0 else -0.6), "%+.2f%%" % v, ha="center",
                fontsize=11, weight="bold", color=cols[i])
        ax.text(i, -7.9, "%.1f sd" % (abs(v) / ee), ha="center", fontsize=9, color=C["gray"])
    ax.axhline(0, color=C["gray"], lw=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels(["%s\n(固定 %.0fM)" % (c, f) for c, _, _, f in rows], fontsize=10)
    ax.set_ylim(-9, 3.5)
    fig.tight_layout()
    save(fig, "fig7_start_direction")


def fig_reg_sign():
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 3.7), dpi=200)
    fig.patch.set_facecolor(C["page"])
    cases = [("sb18", 265.31, 288.20, 9.31, "+22.89M", C["red"], "1 sd = 9.3M"),
             ("sb7", 910.60, 882.35, 54.52, "−28.25M", C["orange"], "1 sd = 54.5M")]
    for ax, (c, pos, neg, sd, lab, col, nlab) in zip(axes, cases):
        style(ax, c, None, "best gp_hpwl (M)", "y")
        ax.bar([0, 1], [pos, neg], 0.55, color=[C["mid"], col], alpha=0.9)
        for i, v in enumerate((pos, neg)):
            ax.text(i, v + sd * 0.02, "%.1f" % v, ha="center", fontsize=10.5, weight="bold")
        lo = min(pos, neg)
        ax.axhspan(lo - sd * 0.5, lo + sd * 0.5, color=C["band"], alpha=0.5, zorder=0)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["reg +1（对照）", "reg −1"], fontsize=9.5)
        ax.set_ylim(lo * 0.94, max(pos, neg) * 1.02)
        ax.text(0.5, 0.05, "Δ %s（%s）" % (lab, nlab), transform=ax.transAxes,
                ha="center", fontsize=10.5, color=col, weight="bold")
    fig.suptitle("reg 符号翻转：sb18 决定性有害，sb7 方向对但测不出",
                 fontsize=12.5, color=C["deep"], x=0.02, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    save(fig, "fig8_reg_sign")


def fig_gated():
    rows = [("E1 拥挤度通道", -0.57, "sb18"), ("E3 朝向（贪心旋转）", +0.34, "sb18"),
            ("E5 紧凑化", -0.28, "sb18"), ("E5 紧凑化", -1.54, "sb1"),
            ("E5 紧凑化", -4.38, "sb4")]
    fig, ax = plt.subplots(figsize=(6.4, 3.9), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "结构/后处理五个方向：全部落在各自 1 sd 以内", "Δ gp_hpwl (%)", None, "y")
    ys = np.arange(len(rows))[::-1]
    for y, (name, v, circ) in zip(ys, rows):
        col = C["red"] if abs(v) > 3 else C["orange"]
        ax.barh(y, v, 0.55, color=col, alpha=0.88)
        ax.text(v + (-0.12 if v < 0 else 0.12), y, "%+.2f%%  (%s)" % (v, circ),
                va="center", ha="right" if v < 0 else "left", fontsize=10,
                color=col, weight="bold")
    ax.axvline(0, color=C["gray"], lw=1.0)
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=10)
    ax.set_xlim(-6.5, 2.5)
    fig.tight_layout()
    save(fig, "fig9_gated_directions")


def dirlib_stats():
    lib = json.load(open(DLIB, encoding="utf-8"))
    out = {}
    for circ, payload in lib.items():
        runs = payload.get("runs") or []
        if not runs:
            continue
        mean_of = lambda k: [float(np.mean([r[k][i] for r in runs])) for i in range(4)]
        out[circ] = {"n": len(runs), "final": mean_of("final_w"),
                     "early": mean_of("early_w"), "corr": mean_of("corr_mean")}
    return out


def fig_radar():
    lib = dirlib_stats()
    circ = [c for c in ("superblue18", "superblue1", "superblue4",
                        "superblue3", "superblue10", "superblue7") if c in lib]
    masks = ["reg", "hier", "df", "wire"]
    angles = np.linspace(0, 2 * np.pi, 4, endpoint=False).tolist()
    ac = angles + angles[:1]
    overall = np.mean([lib[c]["corr"] for c in circ], axis=0)
    fig = plt.figure(figsize=(6.6, 4.0), dpi=200)
    fig.patch.set_facecolor(C["page"])
    for i, c in enumerate(circ):
        ax = fig.add_subplot(2, 3, i + 1, polar=True)
        ax.set_facecolor("white")
        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)
        ax.set_ylim(-0.6, 0.6)
        ax.set_xticks(angles)
        ax.set_xticklabels(masks, fontsize=8.5, color=C["deep"], weight="bold")
        ax.set_yticks([-0.6, 0, 0.6])
        ax.set_yticklabels(["-0.6", "0", "+0.6"], fontsize=6.5, color=C["gray"])
        ax.grid(color="#E3EEF7", lw=0.7)
        ax.spines["polar"].set_color(C["light"])
        ax.plot(np.linspace(0, 2 * np.pi, 200), np.zeros(200), lw=1.5, ls=(0, (4, 3)),
                color=C["gray"], zorder=3)
        ax.plot(ac, list(overall) + [overall[0]], lw=1.2, ls="--", color=C["light"], zorder=3)
        vals = lib[c]["corr"]
        dom = masks[int(np.argmax(vals))]
        col = C["green"] if dom == "df" else (C["mid"] if dom == "hier" else C["orange"])
        ax.plot(ac, list(vals) + [vals[0]], lw=2.0, marker="o", ms=4, color=col, zorder=4)
        ax.set_title("%s（n=%d）%s" % (c.replace("superblue", "sb"), lib[c]["n"], dom),
                     fontsize=9.5, color=C["deep"], pad=9)
    fig.tight_layout()
    save(fig, "fig2b_radar")


def fig_early():
    lib = dirlib_stats()
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.6), dpi=200)
    fig.patch.set_facecolor(C["page"])
    masks = ["reg", "hier", "df", "wire"]
    for ax, c in zip(axes, ("superblue18", "superblue7")):
        style(ax, c.replace("superblue", "sb"), None, "权重", "y")
        x = np.arange(4)
        ax.bar(x - 0.27, [0.2375] * 4, 0.26, color=C["light"], label="起点 uniform")
        ax.bar(x, lib[c]["early"], 0.26, color=C["mid"], label="早期（前 5 次）")
        ax.bar(x + 0.27, lib[c]["final"], 0.26, color=C["deep"], label="终点")
        ax.set_xticks(x)
        ax.set_xticklabels(masks, fontsize=9.5)
        ax.axhline(0.2375, color=C["gray"], ls=":", lw=1.0)
    axes[0].legend(fontsize=8.5, frameon=False, loc="upper left")
    fig.suptitle("早期策略几乎等于起点：漂移发生在中后段",
                 fontsize=12.5, color=C["deep"], x=0.02, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    save(fig, "fig3b_early")


# ---------------------------------------------------------------- 元素
def txt(eid, b, text, size=11.5, color="$text", bold=False, align=None, lh=1.4):
    t = str(text).replace("<br/>", "</p><p>")
    if "<p>" in t and not t.lstrip().startswith("<p>"):
        t = "<p>" + t + "</p>"
    c = {"text": t, "fontSize": size, "lineHeight": lh}
    if color:
        c["color"] = color
    if bold:
        c["bold"] = True
    if align:
        c["align"] = align
    return {"elementId": eid, "elementType": "text", "bounds": b, "content": c}


def rect(eid, b, color, name="rect"):
    return {"elementId": eid, "elementType": "shape", "bounds": b, "shapeName": name,
            "fill": {"type": "solid", "color": color}}


def img(eid, b, name):
    return {"elementId": eid, "elementType": "image", "bounds": b,
            "src": "figures_gm/%s.png" % name, "fit": {"mode": "contain"}}


def footer(no):
    return [txt("fl", [36, 508, 520, 18], "组会｜2026-12-10", 10.5, "$light"),
            txt("fr", [884, 508, 40, 18], str(no), 10.5, "$light", align=["right", "top"])]


def page(title, sub, els, no):
    head = [rect("hb", [0, 0, W, 66], "$xlight"),
            txt("t", [34, 8, 890, 34], title, 23, "$primary", True),
            rect("bar", [34, 54, 110, 4], "$mid")]
    if sub:
        head.append(txt("s", [36, 62, 886, 18], sub, 11.5, "$gray"))
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": head + els + footer(no)}


def panel(method, group, verdict, vcolor, concl):
    """左栏：① 算法 ② 实验组 ③ 结论；图放右侧。"""
    x, w = 24, 384
    return [rect("mh", [x, 84, w, 20], "$mid"),
            txt("ml", [x + 6, 86, w - 12, 16], "① 算法（这张图的数字怎么算出来）", 10.5, "#FFFFFF", True),
            txt("mt", [x, 108, w, 146], method, 9.8, "$text", lh=1.45),
            rect("gh", [x, 260, w, 20], "$deep"),
            txt("gl", [x + 6, 262, w - 12, 16], "② 实验组（对应的 run 批次）", 10.5, "#FFFFFF", True),
            txt("gt", [x, 284, w, 84], group, 8.8, "$text", lh=1.42),
            rect("vh", [x, 374, w, 20], "$light"),
            txt("vl", [x + 6, 376, 96, 16], "③ 结论", 10.5, "$deep", True),
            rect("vr", [x + 100, 375, w - 100, 18], vcolor, name="roundRect"),
            txt("vt", [x + 104, 376, w - 108, 16], verdict, 9.8, "#FFFFFF", True,
                align=["center", "top"]),
            txt("ct", [x, 400, w, 98], concl, 9.8, "$text", lh=1.45)]


def figpage(no, title, sub, figname, method, group, verdict, vcolor, concl):
    els = panel(method, group, verdict, vcolor, concl)
    els.append(img("i", [420, 84, 516, 412], figname))
    return page(title, sub, els, no)


def main():
    fig_start_direction()
    fig_reg_sign()
    fig_gated()
    fig_radar()
    fig_early()

    pages, slugs = [], []

    # 1 封面
    pages.append({"pageType": "content", "background": {"type": "solid", "color": "$bg"},
                  "elements": [rect("hb", [0, 0, W, 196], "$xlight"),
                               txt("k", [60, 252, 840, 26], "组会材料｜2026-12-10", 15, "$mid", True),
                               txt("t", [60, 288, 840, 60], "一周实验：八张图与它们的方法", 30,
                                   "$primary", True),
                               rect("l", [60, 356, 200, 5], "$mid"),
                               txt("s", [60, 372, 860, 66],
                                   "一页一张图，图右侧注方法：这张图的数字怎么来的、对应哪批 run、"
                                   "结论是什么。5 个方向 20 个实验压成 8 张图。", 12.5, "$text")]
                              + footer(1)})
    slugs.append("f01_cover")

    # 2 全景
    rows = [("奖励口径 A", "外层 4 标量、无梯度标定", "地基未动（R1/R2）"),
            ("起点方向 B", "uniform / reg 符号 / 方向库 / 开局库", "sb18 −7.2M、sb4 −23.3M；sb7 无"),
            ("评估侧 C", "次数 15→30、surrogate 触发", "17 次饱和；评估减半质量不降"),
            ("内层信号 D", "surrmix / GAE / PPO 触发 / 内层特征", "只有 surrmix 正向 −4.4M"),
            ("结构后处理 E", "拥挤度 / WNS / 朝向 / 排序 / 紧凑化", "五条全关（<1 sd 或不可能）")]
    els = [txt("h1", [36, 96, 200, 20], "方向", 10.5, "$mid", True),
           txt("h2", [250, 96, 340, 20], "实验", 10.5, "$mid", True),
           txt("h3", [600, 96, 330, 20], "判定", 10.5, "$mid", True)]
    for i, (a, b, c) in enumerate(rows):
        y = 124 + i * 62
        els += [txt("r%da" % i, [36, y, 210, 44], a, 12, "$text", True),
                txt("r%db" % i, [250, y, 340, 44], b, 11.5, "$text"),
                txt("r%dc" % i, [600, y, 330, 44], c, 11.5, "$gray"),
                rect("ln%d" % i, [36, y + 46, 890, 1], "$xlight")]
    pages.append(page("一页看完：5 个方向 · 20 个实验 · 8 张图",
                      "判定一律按 sb18 的 1 sd（9.3M）；sb4 用同周配对比值", els, 2))
    slugs.append("f02_overview")

    pages.append(figpage(
        3, "图 1｜本周所有方向的效应量", "相对 EXPlace 固定权重 272.55M；灰带 = ±1 sd（9.3M）",
        "fig1_effects_vs_noise",
        "每个 run 取 physical_evaluations.csv 里 valid 行的 min gp_hpwl，与固定权重基线 272.55M "
        "作差；误差棒 = 该臂自身的 SE（sd/√n）。灰带是归档 sb18 的 seed sd = 9.3M（n=32），"
        "|Δ| 小于它的一律不称为结论。",
        "20261205_mc_ctrl_sb18（基线）· 20261205_gae095_sb18 · 20261205_cong_{info,ctrl}_sb18 · "
        "20261205–1207_surrmix_b03_sb18 · 20261207_unidir_sb18_ev100",
        "10 个里 8 个小于噪声", "$gray",
        "唯一超过噪声带的是 uniform 起点（−7.24M）；surrmix（−4.43M）方向一致但仍在带内。"))
    slugs.append("f03_effects")

    pages.append(figpage(
        4, "图 2｜uniform 起点在三个电路上的表现",
        "同一周、同一机器、legacy 模式；Δ% 相对各电路自己的固定权重基线",
        "fig7_start_direction",
        "对每个电路做成对两臂：A = fixed + EXPlace 原始 [0.45×4, .05]（15 次评估）；"
        "B = ppa_correlation + uniform [0.2375×4, .05]（30 次）。竖条 = (B − A)/A；"
        "误差棒把 B 的 sd 换算成百分比；柱下标的是 |Δ| / SE。",
        "sb18：20261207_unidir_sb18_ev100　sb4：20261205_unidir_sb4 × "
        "20261207_fixedctrl_sb4　sb7：20261205_unidir_sb7 × 20261204_base_sb7",
        "sb18 −2.7%、sb4 −5.7%；sb7 无", "$green",
        "收益来自去掉 reg-heavy 偏向，在 reg 本身有害的电路上兑现；sb7 的 reg corr 已经为负，所以不成立。"))
    slugs.append("f04_start")

    pages.append(figpage(
        5, "图 3｜方向库：谁是主导专家", "雷达 0 环在半径一半；实线 = 该电路，浅虚线 = 六电路平均",
        "fig2b_radar",
        "读每个 uniform run 的 reward_weights.csv（12 次更新），逐专家算 Spearman(corr) 再对 run "
        "取均值。0 在半径一半：向外为正、向内为负；标题里的字是该电路的主导专家。0 GPU，30 个 run。",
        "20261126_sb1_unif_* · 20261205_unidir_{sb3,sb4,sb7,sb10} · 20261205–1207 sb18 uniform",
        "df 3 个 / hier 2 个 / wire 1 个", "$green",
        "方向必须按电路标定；一套权重通吃不成立。reg 只在 sb7 明显为负（−0.25）。"))
    slugs.append("f05_radar")

    pages.append(figpage(
        6, "图 4｜早期策略几乎等于起点", "三组柱：uniform 起点 / 前 5 次更新均值 / 终点",
        "fig3b_early",
        "对每个 uniform run 取权重轨迹：起点 = 首行；早期 = 前 5 次更新均值；终点 = 最后一次 updated。"
        "为什么要看早期：外层 200 ep 才更新一次、一次 run 只有 12–15 个样本，"
        "所以开局给什么方向比后面学什么更重要。",
        "同图 3 的 30 个 uniform run；开局库实跑：20261209_warmdir_{sb4,sb7}（在跑）",
        "warm 应给「早期向量」", "$green",
        "早期柱几乎贴起点 ⇒ 真正漂移在中后段（sb18 的 L1 = 0.401）。这是把 warm 起点从终点改成早期的依据。"))
    slugs.append("f06_early")

    pages.append(figpage(
        7, "图 5｜reg 符号：承重墙", "corr(reg)≈0 不等于 reg 没用——把它翻过来会怎样？",
        "fig8_reg_sign",
        "只动一个开关：regularity_sign = −1（reg 项成本取负），其余与 uniform run 完全相同"
        "（起点、ev100、3000 ep、3 seed）。蓝柱 = reg +1（对照），红/橙柱 = reg −1；"
        "阴影 = 该电路的 1 sd（sb18 9.3M / sb7 54.5M）。",
        "20261207_regneg_sb18（3 seed）· 20261207_regneg_sb7（3 seed）；"
        "对照 20261207_unidir_sb18_ev100 / 20261205_unidir_sb7",
        "sb18 +22.9M（3/3 全坏）", "$red",
        "sb18 远超噪声 ⇒ 符号是硬约束，学习器只应学幅度；sb7 方向对但只有 0.6 sd，不判。"))
    slugs.append("f07_regsign")

    pages.append(figpage(
        8, "图 6｜评估侧：把评估砍一半", "三条臂的质量与评估次数（右轴橙色虚线）",
        "fig5_eval_side",
        "三臂同配置，只改「何时评估」：fixed（eval=200，15 次）；trig（reward 信号触发，17.2 次）；"
        "surtrig（离线 surrogate 预测 |Δŷ| 小于阈值就跳过，7.7 次）。柱 = best gp_hpwl，"
        "橙线 = 该臂实际评估次数。",
        "20261202_surtrig_sb18（n=6）· 20261202_trig_sb18（n=6）；"
        "搬到 sb4：20261204_surtrig_sb4（7.7 次，381.23M）",
        "评估减半、质量不降", "$green",
        "原「比 trig 好 4.2M」在 n=3→6 后作废；真实结论只有省评估，代价是 sd 4.07 → 7.69。"))
    slugs.append("f08_eval")

    pages.append(figpage(
        9, "图 7｜唯一正向的内层改动：surrogate 混合奖励（β=0.3）",
        "sb18，fixed 外层（隔离内层改动），n=5 seed",
        "fig4_surrmix_seeds",
        "terminal_reward = (1−β)·norm(proxy 成本) + β·norm(−ŷ)，β=0.3；ŷ 是离线拟合的线性 "
        "surrogate（6 系数，run 内冻结）；两项在 episode 间 running min–max 归一化。"
        "点 = 每个 seed 的 best；绿线 = 5 seed 均值；虚线 = 基线 272.55。",
        "20261205_surrmix_b03_sb18_seed_{3,7,11} · 20261207_surrmix_b03_sb18_s{17,23}",
        "−4.43M，5/5 一致（仍在 1 sd 内）", "$green",
        "方向确定、量级小：用 210 个 run 的经验替代 12 次外层更新。按判据不算显著，但值得扩到 sb4/sb1。"))
    slugs.append("f09_surrmix")

    pages.append(figpage(
        10, "图 8｜结构/后处理五个方向：全部关闭",
        "Δ% 相对各自的对照臂；sb4 的紧凑化收益最大，但仍 <1 sd",
        "fig9_gated_directions",
        "除 E1 是真跑三 seed，其余都是 0 GPU 回放：E1 拥挤度只作观测通道、奖励不变；"
        "E3 每宏枚举 4 朝向、贪心最小化宏间 HPWL；E5 逐宏贪心平移到更优合法位置（不重跑 RL）。"
        "柱 = 相对变化% + 电路名。",
        "E1：20261205_cong_{info,ctrl}_sb18；E3/E5：orientation_gate.py、compaction_gate.py"
        "（sb18/sb1/sb4 归档 best）",
        "五条全关（<1 sd 或结构不可能）", "$red",
        "E3 的 proxy 与真值背离（宏间 HPWL −12% 但 gp +0.34%）；E5 收益 ∝ 离局部最优的距离，是质量指标。"))
    slugs.append("f10_gated")

    # 11 收束
    els = [txt("a", [36, 96, 890, 110],
               "<strong>本周真正的收获</strong><br/>"
               "① 起点比学习更重要：uniform 起点 −7.2M（sb18）/ −23.3M（sb4），"
               "而外层再学 12 次只动 ±1M；<br/>"
               "② 项的含义是硬的、幅度是软的：reg 符号翻转 +22.9M（sb18 3/3 全坏）；<br/>"
               "③ 省评估可以、提质不行：surtrig 7.7 次 ≈ trig 17.2 次的质量。", 12),
           txt("b", [36, 232, 890, 100],
               "<strong>省下的卡（7 条 0 GPU 否决）</strong><br/>"
               "E2 WNS mask（最差路径 0–2% 走宏间 net）· E3 朝向（proxy 与真值背离）· "
               "E4 排序（sb4 sd 27M 盖过 22M 效应）· E5 紧凑化（全 <1 sd）· "
               "D3 PPO 信号触发（|ρ|<0.3）· D4 内层特征（CV 0.566→0.523）", 12),
           txt("c", [36, 342, 890, 80],
               "<strong>下周</strong><br/>"
               "surrmix 扩 sb4/sb1 · sb7 的 surtrig（R²=0.721）· "
               "surtrig「同起点只切触发」对照 · 等 warmdir 跑完（sb4 18/30、sb7 7/30）", 12),
           txt("d", [36, 436, 890, 56],
               "<strong>方法学</strong>：先门禁后烧卡 · 默认关闭逐位一致（mc_ctrl ≡ cong_ctrl）· "
               "选电路先看 sd（9.3 / 27.2 / 54.5 / 59.9M）", 12)]
    pages.append(page("收束：这一周该记住三件事", "所有数字可在 run 目录与 research/LEDGER.md R41–R51 复核",
                      els, 11))
    slugs.append("f11_close")

    names = []
    os.makedirs(os.path.join(DECK, "figs"), exist_ok=True)
    for pg, slug in zip(pages, slugs):
        name = "figs/%s.page" % slug
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(pg, fh, allow_unicode=True, sort_keys=False, width=400)
        names.append(name)

    spec = {"version": "figs1210", "title": "一周实验图表版（2026-12-10）", "size": [W, H],
            "theme": {"colors": {"primary": C["deep"], "mid": C["mid"], "light": C["light"],
                                 "xlight": C["band"], "bg": C["page"], "text": C["text"],
                                 "gray": C["gray"], "red": C["red"], "green": C["green"],
                                 "orange": C["orange"]},
                      "textStyles": {"body": {"fontSize": 11.5, "color": "$text",
                                              "lineHeight": 1.4, "fontFamily": MD}}},
            "pages": names}
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=400)
    print("wrote %s with %d pages" % (SPEC, len(names)))


if __name__ == "__main__":
    main()
