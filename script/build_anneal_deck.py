#!/usr/bin/env python
"""方法 4｜系数退火：3 页 deck（2 张图）。

    deck_mine/方法4_系数退火.pptd
    deck_mine/anneal/01_why.page / 02_how.page / 03_result.page
    deck_mine/figures/fig_anneal_schedule.png|svg   页 2  两条线性时间表
    deck_mine/figures/fig_anneal_result.png|svg     页 3  结果

数字来源：research/LEDGER.md R26（先验退火）、R27（温度退火）、R28（静态温度扫描），
代码依据：src/experiments/adaptive_reward.py（prior_strength / temperature 的时间表）。

用法：
    python script/build_anneal_deck.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 方法4_系数退火.pptd --out .local/创新实践/方法4_系数退火.pptx
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECK = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
FIG = os.path.join(DECK, "figures")
SPEC = "方法4_系数退火.pptd"

C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "text": "#262626", "gray": "#595959", "red": "#C00000", "green": "#2E7D32"}

for _f in ("msyh.ttc", "msyhbd.ttc"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "Microsoft YaHei"
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["axes.unicode_minus"] = False


def style_ax(ax, title=None):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C["light"])
    ax.tick_params(colors=C["gray"], labelsize=9)
    ax.grid(True, color="#EAF1F8", lw=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, fontsize=11.5, color=C["deep"], loc="left", pad=8)


def save(fig, name):
    out = os.path.join(FIG, name)
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    fig.savefig(out + ".svg", facecolor=C["page"])
    plt.close(fig)


# ---------------------------------------------------------------- 图 1：时间表
def fig_schedule():
    ep = np.linspace(0, 3500, 400)
    win = 1800.0
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.7), dpi=200, sharex=True)
    fig.patch.set_facecolor(C["page"])

    ax = axes[0]
    style_ax(ax, "先验强度 prior_strength：0.25 → 0（1800 episode）")
    ax.plot(ep, np.full_like(ep, 0.25), lw=2.2, color=C["gray"], ls=":",
            label="默认（不退火，常数 0.25）")
    ax.plot(ep, 0.25 * np.clip(1 - ep / win, 0, 1), lw=2.6, color=C["red"],
            label="退火（D1）")
    ax.set_xlabel("episode", fontsize=9.5, color=C["gray"])
    ax.set_ylabel("有效 prior_strength", fontsize=9.5, color=C["gray"])
    ax.set_ylim(0, 0.30)
    ax.legend(fontsize=9, frameon=False)

    ax = axes[1]
    style_ax(ax, "温度 temperature：0.5 → 0.25（1800 episode）")
    ax.plot(ep, np.full_like(ep, 0.25), lw=2.2, color=C["gray"], ls=":",
            label="默认（不退火，常数 0.25）")
    ax.plot(ep, 0.25 + 0.25 * np.clip(1 - ep / win, 0, 1), lw=2.6, color=C["green"],
            label="退火（D2）")
    ax.set_xlabel("episode", fontsize=9.5, color=C["gray"])
    ax.set_ylabel("有效 temperature", fontsize=9.5, color=C["gray"])
    ax.set_ylim(0, 0.60)
    ax.legend(fontsize=9, frameon=False)
    fig.tight_layout()
    save(fig, "fig_anneal_schedule")


# ---------------------------------------------------------------- 图 2：结果
def fig_result():
    arms = [("B 基线\nuniform@25", 263.44, 279.58, C["gray"]),
            ("D1 先验退火", 271.99, 278.44, C["red"]),
            ("D2 温度退火", 264.29, 273.27, C["green"])]
    stat = [("T=0.10", 258.78), ("T=0.25\n(C 臂)", 261.54),
            ("T=0.50", 258.00), ("T=1.00", 260.12)]

    fig, axes = plt.subplots(1, 2, figsize=(11.4, 3.6), dpi=200,
                             gridspec_kw={"width_ratios": [1.15, 1]})
    fig.patch.set_facecolor(C["page"])

    ax = axes[0]
    style_ax(ax, "退火两臂 vs 基线（uniform@25，3 seed）")
    x = np.arange(len(arms))
    w = 0.36
    ax.bar(x - w / 2, [a[1] for a in arms], w, color=[a[3] for a in arms], alpha=0.9,
           label="mean best")
    ax.bar(x + w / 2, [a[2] for a in arms], w, color=[a[3] for a in arms], alpha=0.45,
           label="mean final")
    for i, (_, b, f, _) in enumerate(arms):
        ax.text(i - w / 2, b + 0.8, f"{b:.1f}", ha="center", fontsize=9.5, weight="bold",
                color=C["text"])
        ax.text(i + w / 2, f + 0.8, f"{f:.1f}", ha="center", fontsize=9.5, color=C["gray"])
    ax.set_xticks(x)
    ax.set_xticklabels([a[0] for a in arms], fontsize=9.5)
    ax.set_ylim(248, 292)
    ax.set_ylabel("GP-HPWL (M)", fontsize=9.5, color=C["gray"])
    ax.text(-0.42, 288.5, "实色 = mean best　　浅色 = mean final", fontsize=8.8,
            color=C["gray"])

    ax = axes[1]
    style_ax(ax, "静态温度扫描：四档都在噪声内（C 臂基线 261.5）")
    xs = np.arange(len(stat))
    ax.bar(xs, [s[1] for s in stat], 0.5, color=C["mid"], alpha=0.85)
    for i, (_, v) in enumerate(stat):
        ax.text(i, v + 0.5, f"{v:.1f}", ha="center", fontsize=9.5, weight="bold",
                color=C["text"])
    ax.axhspan(258.0, 261.5, color=C["light"], alpha=0.22, zorder=0)
    ax.text(-0.42, 265.6, "四档跨度 3.5M < seed sd 2.6–7.5M（噪声内）", fontsize=8.8,
            color=C["gray"])
    ax.set_xticks(xs)
    ax.set_xticklabels([s[0] for s in stat], fontsize=9.5)
    ax.set_ylim(252, 267.5)
    ax.set_ylabel("mean best (M)", fontsize=9.5, color=C["gray"])
    fig.tight_layout()
    save(fig, "fig_anneal_result")


# ---------------------------------------------------------------- 页面
W, H = 960, 540
THEME = {
    "version": "anneal", "title": "方法 4：系数退火", "size": [W, H],
    "theme": {
        "colors": {"primary": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
                   "xlight": "#DEEBF7", "bg": "#F4F9FD", "text": "#262626",
                   "gray": "#595959", "red": "#C00000", "green": "#2E7D32"},
        "textStyles": {"pageTitle": {"fontSize": 24, "bold": True, "color": "$primary",
                                     "fontFamily": "微软雅黑"},
                       "body": {"fontSize": 13, "color": "$text", "lineHeight": 1.5,
                                "fontFamily": "微软雅黑"}},
        "tableStyles": {"default": {
            "cellStyle": {"fontSize": 12, "color": "$text", "align": ["center", "middle"]},
            "firstRowStyle": {"fill": {"type": "solid", "color": "$primary"},
                              "color": "#FFFFFF", "bold": True}}},
    },
}


def txt(eid, b, text, size=12, color=None, bold=False, align=None):
    c = {"text": text, "fontSize": size}
    if color:
        c["color"] = color
    if bold:
        c["bold"] = True
    if align:
        c["align"] = align
    return {"elementId": eid, "elementType": "text", "bounds": b, "content": c}


def rect(eid, b, color):
    return {"elementId": eid, "elementType": "shape", "bounds": b, "shapeName": "rect",
            "fill": {"type": "solid", "color": color}}


def page(title, subtitle, els, no, notes, base=404, band=None):
    out = [rect("band", [0, 0, W, 74], "$xlight"),
           txt("t", [42, 12, 870, 40], title, 29, "$primary", True),
           rect("bar", [42, 62, 140, 5], "$mid"),
           txt("s", [44, 78, 872, 22], subtitle, 13.5, "$gray")] + els
    if band:
        out += [rect("bbg", [40, base - 4, 890, 28], "$xlight"),
                rect("bbar", [40, base - 4, 5, 28], "$mid"),
                txt("bt", [56, base + 2, 870, 20], band, 10.5, "$primary", True)]
        base += 32
    for i, n in enumerate(notes):
        out.append(txt(f"n{i}", [40, base + i * 24, 890, 24], n, 11, "$text"))
    out += [txt("fl", [40, 508, 460, 18], "方法 4｜系数退火", 11.5, "$light"),
            txt("fr", [876, 508, 44, 18], str(no), 11.5, "$light",
                align=["right", "top"])]
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": out}


def img(eid, b, src):
    return {"elementId": eid, "elementType": "image", "bounds": b,
            "src": f"figures/{src}", "fit": {"mode": "contain"}}


def p1():
    rows = [[{"text": "系数"}, {"text": "原设定"}, {"text": "怀疑的缺陷"}, {"text": "退火想验证什么"}],
            [{"text": "prior_strength"}, {"text": "常数 0.25"}, {"text": "D2：坏先验的拉力永不消失"},
             {"text": "放开先验会让学习更快"}],
            [{"text": "temperature"}, {"text": "常数 0.25"}, {"text": "D6：太陡，早期噪声=one-hot"},
             {"text": "从 0.5 慢慢降下来会更稳"}]]
    return page("为什么要退火：两个「常数」看起来都是缺陷",
                "把这两个系数做成时间表，是对 D2 / D6 两条假设的直接检验",
                [{"elementId": "tbl", "elementType": "table", "bounds": [40, 104, 880, 150],
                  "columnWidths": [0.22, 0.18, 0.32, 0.28],
                  "rowHeights": [0.25] * 3, "style": "$default", "rows": rows}],
                1,
                ["<strong>出发点</strong>：权重是学出来的，但「谁在约束这份学习」是两个手写常数——"
                 "先验锚（拉向起点）与 softmax 温度（放大相关差异）。",
                 "<strong>两条假设都可证伪</strong>：先验该不该衰减、温度该不该从陡变缓，"
                 "各自只改一个字段就能测（单变量对照）。",
                 "<strong>为什么值得试</strong>：它们决定「早期几个噪声观测能造成多大偏差」，"
                 "而早期偏差会被 EMA(0.75/0.25) 长期保留。"],
                band="注意：退火不是「再加一个算法」，而是把已有的常数换成随时间线性变化的版本")


def p2():
    return page("策略：两条独立的线性时间表，一个窗口参数",
                "只改 adaptive_reward.py 里系数的取值方式；权重公式本身一步没动",
                [rect("figbg", [30, 96, 900, 288], "#FFFFFF"),
                 img("fig", [34, 100, 892, 280], "fig_anneal_schedule.png")],
                2,
                ["<strong>先验</strong>：ps_eff = ps × max(0, 1 − ep / N_ps)，N_ps = 1800；"
                 "默认 N_ps = 0 ⇒ 完全不生效（等于原版）。",
                 "<strong>温度</strong>：T_eff = T_end + (T_start − T_end) × max(0, 1 − ep / N_T)，"
                 "T_start = 0.5 → T_end = 0.25，N_T = 1800。",
                 "<strong>实现</strong>：在 observe(episode=…) 里先算 effective 值再进原公式；"
                 "两个窗口互相独立，可以单开一个，保证对照干净。"],
                band="默认全关（0 / None）⇒ 不开启时行为与之前逐字节一致")


def p3():
    return page("结果：先验不能拆，温度只影响 final",
                "基线 = B（uniform@25，无退火，3 seed）；两臂各只改一个系数",
                [rect("figbg", [30, 96, 900, 288], "#FFFFFF"),
                 img("fig", [34, 100, 892, 280], "fig_anneal_result.png")],
                3,
                ["<strong>D1 先验退火：有害</strong> —— best 263.4 → 271.99（+8.55M，3/3 seed 更差），"
                 "终点权重漂向 wire(.284) ⇒ 先验不是拖后腿，是<strong>稳定器</strong>。",
                 "<strong>D2 温度退火：best 中性（+0.84M），final 好 6.31M</strong>（279.6 → 273.3），"
                 "终点 df 提到 .427 → 温度是「守 final」的杠杆。",
                 "<strong>静态温度四档（0.10/0.25/0.50/1.00）全在 258.0–261.5</strong>，"
                 "跨度小于 seed sd ⇒ 温度对 best 没有剂量效应。"],
                band="真正的修法是「把先验换成对的方向」（C 臂 261.3），而不是「把先验关掉」")


def main():
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(os.path.join(DECK, "anneal"), exist_ok=True)
    fig_schedule()
    fig_result()
    spec = dict(THEME)
    names = []
    for i, fn in enumerate((p1, p2, p3), start=1):
        name = f"anneal/{i:02d}_" + {1: "why", 2: "how", 3: "result"}[i] + ".page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(fn(), fh, allow_unicode=True, sort_keys=False, width=200)
        names.append(name)
    spec["pages"] = names
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
    print("wrote", SPEC, len(names), "pages")


if __name__ == "__main__":
    main()
