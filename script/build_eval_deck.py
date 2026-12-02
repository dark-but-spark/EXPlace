#!/usr/bin/env python
"""方法 3｜评估方面的优化：4 页 deck（3 张图）。

    deck_mine/方法3_评估优化.pptd
    deck_mine/eval/01..04.page
    deck_mine/figures/fig_eval_count.png|svg      页 1  次数扫描
    deck_mine/figures/fig_eval_schedule.png|svg   页 2  评估位置（三种形状）
    deck_mine/figures/fig_eval_trigger.png|svg    页 3  触发式 / surrogate 触发

数字来源：research/LEDGER.md 的 R8/R9（间隔扫描）、R22/R24/R25（调度与归因）、
R30（触发式），以及 .local/archive/reports_2026-11-27/fig_numbers.json 的 f4。

用法：
    python script/build_eval_deck.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 方法3_评估优化.pptd --out .local/创新实践/方法3_评估优化.pptx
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
SPEC = "方法3_评估优化.pptd"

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
        ax.set_title(title, fontsize=12, color=C["deep"], loc="left", pad=8)


def save(fig, name):
    out = os.path.join(FIG, name)
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    fig.savefig(out + ".svg", facecolor=C["page"])
    plt.close(fig)


# ---------------------------------------------------------------- 图 1
def fig_count():
    """评估次数 vs mean best（同一配方，只改 evaluation_interval）。"""
    pts = [(15, 269.0, "eval=200 · 15 次", C["gray"], -22),
           (29, 264.9, "eval=100 · 29 次 ★", C["green"], 14),
           (59, 267.2, "eval=50 · 59 次", C["red"], 14)]
    fig, ax = plt.subplots(figsize=(11.0, 3.9), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style_ax(ax, "评估次数：够用就行，撒多了反而更差（同一配方，只改 evaluation_interval）")

    # 两条参照线：EXPlace 原始权重 / uniform 无偏起点
    ax.axhline(272.55, color=C["gray"], ls=":", lw=1.2)
    ax.text(9, 273.1, "EXPlace 原始权重 272.55M", fontsize=8.5, color=C["gray"])
    ax.axhline(264.63, color=C["mid"], ls=":", lw=1.2)
    ax.text(9, 265.2, "uniform（无偏向起点）264.63M", fontsize=8.5, color=C["mid"])

    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=C["light"], lw=1.6,
            ls="--", zorder=1)
    for x, y, lab, col, dy in pts:
        ax.scatter(x, y, s=110, color=col, zorder=3, edgecolor="white", linewidth=1.2)
        ax.annotate(lab, (x, y), textcoords="offset points", xytext=(0, dy),
                    ha="center", fontsize=10, color=col, weight="bold")
    ax.annotate("", xy=(29, 264.9), xytext=(29, 269.0),
                arrowprops=dict(arrowstyle="->", color=C["green"], lw=1.4))
    ax.text(30.4, 267.1, "−4.1M", fontsize=9.5, color=C["green"], weight="bold")
    ax.set_xlabel("物理评估次数（3000 episode 内）", fontsize=10, color=C["gray"])
    ax.set_ylabel("mean best GP-HPWL (M)", fontsize=10, color=C["gray"])
    ax.set_ylim(262.5, 274.5)
    ax.set_xlim(8, 66)
    save(fig, "fig_eval_count")


# ---------------------------------------------------------------- 图 2
def fig_schedule():
    """把评估放到"该放的地方"：三种形状都比均匀 15 次差。"""
    arms = [("均匀 15 次\n（控制臂）", 0.0, C["gray"]),
            ("前重后轻 14 次", 2.04, C["red"]),
            ("中段密 12 次", 1.28, C["red"]),
            ("半预算 6–8 次", 4.80, C["red"])]
    fig, ax = plt.subplots(figsize=(11.0, 3.5), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style_ax(ax, "换个「放法」都不赚：三种调度形状全部比均匀 15 次差（vs 268.86M）")
    x = np.arange(len(arms))
    ax.bar(x, [a[1] for a in arms], 0.5, color=[a[2] for a in arms], alpha=0.9)
    for i, (lab, v, _) in enumerate(arms):
        ax.text(i, v + 0.15 if v > 0 else 0.15, f"{v:+.2f}%" if v else "基准",
                ha="center", fontsize=10, weight="bold",
                color=C["text"] if v else C["gray"])
    ax.set_xticks(x)
    ax.set_xticklabels([a[0] for a in arms], fontsize=9.5)
    ax.axhline(0, color=C["gray"], lw=1.1)
    ax.set_ylabel("Δ best vs 均匀 15 次 (%)", fontsize=9.5, color=C["gray"])
    ax.set_ylim(-0.4, 5.6)
    save(fig, "fig_eval_schedule")


# ---------------------------------------------------------------- 图 3
def fig_trigger():
    """触发式：评估次数砍半，结果更好。"""
    arms = [("固定 15 次\n268.86M", 15.0, 268.86, C["gray"]),
            ("trigger 17.2 次\n263.23M", 17.2, 263.23, C["mid"]),
            ("surrogate 触发 7.7 次\n258.99M", 7.7, 258.99, C["green"])]
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.6), dpi=200,
                             gridspec_kw={"width_ratios": [1.25, 1]})
    fig.patch.set_facecolor(C["page"])

    ax = axes[0]
    style_ax(ax, "门槛式触发：该评才评")
    x = np.arange(len(arms))
    ax.bar(x, [a[2] for a in arms], 0.5, color=[a[3] for a in arms], alpha=0.9)
    for i, (lab, nev, best, _) in enumerate(arms):
        ax.text(i, best + 0.6, f"{best:.1f}M", ha="center", fontsize=10, weight="bold",
                color=C["text"])
        ax.text(i, 257.4, f"{nev:g} 次评估", ha="center", fontsize=9, color=C["gray"])
    ax.set_xticks(x)
    ax.set_xticklabels([a[0].split("\n")[0] for a in arms], fontsize=9.5)
    ax.set_ylim(256, 271)
    ax.set_ylabel("mean best (M)", fontsize=9.5, color=C["gray"])

    ax = axes[1]
    style_ax(ax, "跨电路：同一配方在 sb1 上更强")
    bars = [("sb1 · B0 参考", 0.0, C["gray"]), ("sb1 · trigger 配方", -8.75, C["green"])]
    ax.bar([0, 1], [b[1] for b in bars], 0.45, color=[b[2] for b in bars], alpha=0.9)
    ax.text(0, 0.3, "基准", ha="center", fontsize=10, color=C["gray"])
    ax.text(1, -8.4, "−8.75%\n457.0M", ha="center", fontsize=10, weight="bold",
            color=C["text"])
    ax.set_xticks([0, 1])
    ax.set_xticklabels([b[0] for b in bars], fontsize=9.5)
    ax.axhline(0, color=C["gray"], lw=1.1)
    ax.set_ylim(-10.6, 2.0)
    ax.set_ylabel("Δ best vs B0 (%)", fontsize=9.5, color=C["gray"])
    fig.tight_layout()
    save(fig, "fig_eval_trigger")


# ---------------------------------------------------------------- 页面
W, H = 960, 540
THEME = {
    "version": "eval", "title": "方法 3：评估方面的优化", "size": [W, H],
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


def page(els, no, title, subtitle, notes, band=None):
    out = [rect("band", [0, 0, W, 74], "$xlight"),
           txt("t", [42, 12, 870, 40], title, 29, "$primary", True),
           rect("bar", [42, 62, 140, 5], "$mid"),
           txt("s", [44, 78, 872, 22], subtitle, 13.5, "$gray")] + els
    if band:
        out += [rect("bandbg", [40, 400, 890, 28], "$xlight"),
                rect("bandbar", [40, 400, 5, 28], "$mid"),
                txt("bandt", [56, 406, 870, 20], band, 10.5, "$primary", True)]
        base = 436
    else:
        base = 404
    for i, n in enumerate(notes):
        out.append(txt(f"n{i}", [40, base + i * 24, 890, 24], n, 11, "$text"))
    out += [txt("fl", [40, 508, 460, 18], "方法 3｜评估方面的优化", 11.5, "$light"),
            txt("fr", [876, 508, 44, 18], str(no), 11.5, "$light",
                align=["right", "top"])]
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": out}


def img(eid, b, src):
    return {"elementId": eid, "elementType": "image", "bounds": b,
            "src": f"figures/{src}", "fit": {"mode": "contain"}}


def p1():
    return page([rect("figbg", [30, 96, 900, 292], "#FFFFFF"),
                 img("fig", [34, 100, 892, 284], "fig_eval_count.png")], 1,
                "先扫一遍：评估多少次最合适",
                "同一配方（原始先验 + ppa_correlation），只改 evaluation_interval",
                ["<strong>甜点在 eval=100（29 次）</strong>：264.9M，比 eval=200（15 次）好 4.1M。",
                 "<strong>加密到 eval=50（59 次）反而更差</strong>：267.2M ⇒ 观测够用之后再撒钱没有回报。",
                 "<strong>间隔是真旋钮</strong>（跨 seed 一致），但收益有限：100 vs 200 约 1.5% 量级。"],
                band="结论：评估次数有一个「够用」的点，先把这个点找对，再谈省钱")


def p2():
    return page([rect("figbg", [30, 96, 900, 292], "#FFFFFF"),
                 img("fig", [34, 100, 892, 284], "fig_eval_schedule.png")], 2,
                "换个放法：三种调度形状全部更差",
                "控制臂 = 均匀 15 次（268.86M）；其余只改「评估点放在哪些 episode」",
                ["<strong>前重后轻 14 次 +2.04%、中段密 12 次 +1.28%、半预算 6–8 次 +4.80%</strong>："
                 "想用同样的钱换更好结果，三种都失败。",
                 "<strong>为什么直觉是错的</strong>：best 确实落在中段（中位数 ep1800，"
                 "1200–2200 占 14/21 个 seed-run），但把点挪过去并不赚 —— "
                 "<strong>次数是主导，位置不是</strong>。",
                 "<strong>但要按效应量说话</strong>：14 次臂的 seed 3 其实与控制臂持平（268.5 vs 268.9），"
                 "均值被另一个 seed 拉坏 ⇒ seed 方差 > 调度效应。"],
                band="结论：别在设计调度上花功夫；要么加次数，要么换触发方式（下一页）")


def p3():
    return page([rect("figbg", [30, 96, 900, 292], "#FFFFFF"),
                 img("fig", [34, 100, 892, 284], "fig_eval_trigger.png")], 3,
                "换触发方式：评估砍半，结果反而更好",
                "trigger = 代理信号变化超过阈值才评；surrogate = 用离线线性模型预测 gp_hpwl 当信号",
                ["<strong>surrogate 触发双赢</strong>：评估 17.2 → <strong>7.7 次（−55%）</strong>，"
                 "mean 反而好 4.2M（263.2 → 259.0）；单点最好 249.7M。",
                 "<strong>机制</strong>：用 reward 当「该不该物评」的信号噪声太大；直接预测目标指标更准。"
                 "省掉的正是<strong>冗余</strong>评估，观测数仍 > min_observations=4。",
                 "<strong>跨电路更强</strong>：同一配方在 sb1 上 457.0M（−8.75% vs B0），"
                 "超过此前所有 sb1 臂。<strong>墙钟几乎没省</strong>（19.5k vs 20.0k s）"
                 "⇒ 价值在数据效率，不在省时间。"],
                band="局限：surrogate 臂 n=3、sd 8.1M 由 249.7 单点撑起 ⇒ 描述性结论，待补 seed")


def p4():
    els = [rect("c0", [40, 100, 430, 120], "#FFFFFF"),
           rect("c0b", [40, 100, 5, 120], "$mid"),
           txt("c0t", [58, 108, 400, 24], "① 异步评估：不阻塞训练", 13.5, "$primary", True),
           txt("c0x", [58, 136, 396, 76],
               "评估在 actor 上跑，提交后训练继续；结果回来再更新权重（每 200 episode 一次）。",
               11, "$text"),
           rect("c1", [490, 100, 430, 120], "#FFFFFF"),
           rect("c1b", [490, 100, 5, 120], "$green"),
           txt("c1t", [508, 108, 400, 24], "② OpenTimer 崩溃隔离", 13.5, "$green", True),
           txt("c1x", [508, 136, 396, 76],
               "部分输入会稳定触发 std::bad_alloc / 段错误；用子进程隔离 + 重试，"
               "不让一次评估炸掉整轮训练。", 11, "$text"),
           rect("c2", [40, 236, 430, 120], "#FFFFFF"),
           rect("c2b", [40, 236, 5, 120], "$red"),
           txt("c2t", [58, 244, 400, 24], "③ 合法性门禁 + 记录", 13.5, "$red", True),
           txt("c2x", [58, 272, 396, 76],
               "每次评估都记 valid / failure_reason；非法布局记 0 分但不制造假结论"
               "（全库基础率 1.9%，是背景噪声）。", 11, "$text"),
           rect("c3", [490, 236, 430, 120], "#FFFFFF"),
           rect("c3b", [490, 236, 5, 120], "$mid"),
           txt("c3t", [508, 244, 400, 24], "④ 全部落盘、可追溯", 13.5, "$primary", True),
           txt("c3x", [508, 272, 396, 76],
               "physical_evaluations.csv（每次 PPA）+ reward_weights.csv（每次权重与相关）"
               "+ 运行摘要，事后能复算任何一张图。", 11, "$text")]
    return page(els, 4, "工程侧：让「评估」不拖训练、不骗自己",
                "上面三页是策略；这一页是把策略变成能长期跑的基础设施",
                ["<strong>为什么值得单列</strong>：本项目的评估是 DREAMPlace + OpenTimer 子进程，"
                 "它既慢又会随机崩溃；不隔离它，任何「评估优化」都无从验证。",
                 "<strong>一条教训</strong>：曾把「评估太稀 → 非法布局」写成因果，"
                 "全库统计后是 1.9% 背景噪声 ⇒ <strong>先有门禁与记录，才谈得上归因</strong>。"])


def main():
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(os.path.join(DECK, "eval"), exist_ok=True)
    fig_count()
    fig_schedule()
    fig_trigger()
    spec = dict(THEME)
    names = []
    for i, fn in enumerate((p1, p2, p3, p4), start=1):
        name = f"eval/{i:02d}_" + {1: "count", 2: "schedule", 3: "trigger", 4: "engineering"}[i] + ".page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(fn(), fh, allow_unicode=True, sort_keys=False, width=200)
        names.append(name)
    spec["pages"] = names
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
    print("wrote", SPEC, len(names), "pages")


if __name__ == "__main__":
    main()
