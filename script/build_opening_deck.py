#!/usr/bin/env python
"""方法 3｜开局库：只讲思路的 2 页 deck。

    deck_mine/方法3_开局库.pptd
    deck_mine/opening/01_idea.page / 02_api.page
    deck_mine/figures/fig_opening_alpha.png|svg     ← α 曲线（两条路径，代码真值）

设计取舍：这一部分**不摆实验结果**，只讲「为什么把方向做成一个旋钮」+「怎么用」；
数据现状只在页脚一行小字交代（sb18 有 3 个 α，sb1 待补）。

用法：
    python script/build_opening_deck.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 方法3_开局库.pptd --out .local/创新实践/方法3_开局库.pptx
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
SPEC = "方法3_开局库.pptd"

C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "text": "#262626", "gray": "#595959", "reg": "#1F4E79", "hier": "#2E75B6",
     "df": "#2E7D32", "wire": "#C00000"}
MASK4 = ["reg", "hier", "df", "wire"]

# 与 src/experiments/opening_book.py --sweep 输出一致（df 路径 / uniform 路径端点）
DF_PATH = {0.0: [0.400, 0.200, 0.200, 0.150], 1.0: [0.100, 0.200, 0.500, 0.150]}
UNI_PATH = {0.0: [0.237, 0.237, 0.237, 0.237], 1.0: [0.100, 0.200, 0.500, 0.150]}

for _f in ("msyh.ttc", "msyhbd.ttc"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "Microsoft YaHei"
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["axes.unicode_minus"] = False


def interp(path, alpha):
    a, b = path[0.0], path[1.0]
    return [(1 - alpha) * x + alpha * y for x, y in zip(a, b)]


def fig_alpha(outbase="fig_opening_alpha"):
    alphas = np.linspace(0, 1, 11)
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.9), dpi=200, sharey=True)
    fig.patch.set_facecolor(C["page"])
    for ax, (name, path) in zip(axes, [("df 路径（起点 = E10 基座）", DF_PATH),
                                       ("uniform 路径（起点 = 无偏向）", UNI_PATH)]):
        ax.set_facecolor("white")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(C["light"])
        ax.tick_params(colors=C["gray"], labelsize=9)
        ax.grid(True, color="#EAF1F8", lw=0.8)
        ax.set_axisbelow(True)
        for k, m in enumerate(MASK4):
            ys = [interp(path, a)[k] for a in alphas]
            ax.plot(alphas, ys, lw=2.2, marker="o", ms=3.5, color=C[m],
                    label=f"{m}：{path[0.0][k]:.2f} → {path[1.0][k]:.2f}")
        ax.axvline(0.5, color=C["gray"], ls=(0, (4, 3)), lw=1.1)
        ax.text(0.5, 0.52, " α=0.5（中点，已有数据）", fontsize=8.5, color=C["gray"],
                rotation=90, va="top")
        ax.set_xlabel("α（开局库旋钮：0 = 端点 A，1 = 端点 B）", fontsize=9.5, color=C["gray"])
        ax.set_title(name, fontsize=11.5, color=C["deep"], loc="left", pad=8)
        ax.legend(fontsize=8.5, frameon=False, loc="center left")
    axes[0].set_ylabel("权重", fontsize=9.5, color=C["gray"])
    fig.tight_layout()
    out = os.path.join(FIG, outbase)
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    fig.savefig(out + ".svg", facecolor=C["page"])
    plt.close(fig)


W, H = 960, 540
THEME = {
    "version": "opening", "title": "方法 3：开局库", "size": [W, H],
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


def txt(eid, b, text, size=12, color=None, bold=False, align=None, family=None,
        lh=None):
    c = {"text": text, "fontSize": size}
    if color:
        c["color"] = color
    if bold:
        c["bold"] = True
    if align:
        c["align"] = align
    if family:
        c["fontFamily"] = family
    if lh:
        c["lineHeight"] = lh
    return {"elementId": eid, "elementType": "text", "bounds": b, "content": c}


def rect(eid, b, color):
    return {"elementId": eid, "elementType": "shape", "bounds": b, "shapeName": "rect",
            "fill": {"type": "solid", "color": color}}


def page(title, subtitle, els, no):
    out = [rect("band", [0, 0, W, 74], "$xlight"),
           txt("t", [42, 12, 870, 40], title, 29, "$primary", True),
           rect("bar", [42, 62, 140, 5], "$mid"),
           txt("s", [44, 78, 872, 22], subtitle, 13.5, "$gray")] + els
    out += [txt("fl", [40, 508, 460, 18], "方法 3｜开局库", 11.5, "$light"),
            txt("fr", [876, 508, 44, 18], str(no), 11.5, "$light",
                align=["right", "top"])]
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": out}


def page1():
    els = [rect("figbg", [30, 100, 900, 300], "#FFFFFF"),
           {"elementId": "fig", "elementType": "image", "bounds": [34, 104, 892, 292],
            "src": "figures/fig_opening_alpha.png", "fit": {"mode": "contain"}},
           rect("b0", [40, 406, 890, 26], "$xlight"),
           txt("b0t", [54, 410, 870, 20],
               "当前只支持「两点一线」：α 决定走多远、path 决定路线；"
               "把 hier 也做成第二个旋钮（α_df, α_hier）需要扩展 opening_weights",
               10.5, "$primary", True)]
    notes = [
        "<strong>先说清楚：方向不止一个</strong>。df 单独 −3.06%、hier 单独 −1.15%、"
        "<strong>df+hier 组合 −4.93%</strong>，而完全不分方向的 uniform 也已经 −2.91%"
        "（第一块收益来自「别让 reg 主导」）。",
        "<strong>问题在于学不稳</strong>：同一个掩码的秩相关随 seed / 电路翻号，"
        "长跑漂向 df、短跑漂向 wire ⇒ 不能指望训练自己找到组合。"
        "<strong>所以先简化成一条路径</strong>：α ∈ [0,1] 只回答「用多少」。",
        "<strong>端点怎么来</strong>：α=1 = 历史最好的 df-heavy `[.10,.20,.50,.15]`；"
        "α=0 = 贴基线（df 路径）或无偏向（uniform 路径）；中间 α 由少量实验定，不用重训。",
    ]
    for i, s in enumerate(notes):
        els.append(txt(f"n{i}", [40, 440 + i * 24, 890, 24], s, 11, "$text"))
    return page("开局库：先把一条方向路径做成旋钮",
                "不学权重，只标定端点；一条路径一个 α —— 多方向组合（df+hier）是下一步", els, 1)


CODE = """opening_weights(alpha, path="df"|"uniform")   # → 5 个系数
uniform_coefficients(port=0.05)             # α=0 的无偏端点
apply_reward_opening(config)                # 从 yaml 的 reward_opening 读 α

$ python -m src.experiments.opening_book --alpha 0.4 --path df
$ python -m src.experiments.opening_book --sweep 5 --path uniform --json
"""


def page2():
    els = [rect("c1bg", [30, 100, 470, 214], "#FFFFFF"),
           rect("c1bar", [30, 100, 5, 214], "$mid"),
           txt("c1t", [46, 106, 440, 22], "实现：一个函数 + 一个 CLI", 13.5, "$primary", True),
           txt("c1", [40, 134, 452, 174], CODE, 10.5, "#1F2430",
               family="Consolas", lh=1.5)]
    rows = [[{"text": "α"}, {"text": "reg"}, {"text": "hier"}, {"text": "df"}, {"text": "wire"}],
            [{"text": "0.0（df 路径）"}, {"text": "0.400"}, {"text": "0.200"},
             {"text": "0.200"}, {"text": "0.150"}],
            [{"text": "0.5（df 路径）"}, {"text": "0.250"}, {"text": "0.200"},
             {"text": "0.350"}, {"text": "0.150"}],
            [{"text": "1.0（两条路径共用）"}, {"text": "0.100"}, {"text": "0.200"},
             {"text": "0.500"}, {"text": "0.150"}],
            [{"text": "0.0（uniform 路径）"}, {"text": "0.237"}, {"text": "0.237"},
             {"text": "0.237"}, {"text": "0.237"}]]
    els.append({"elementId": "tbl", "elementType": "table", "bounds": [520, 104, 400, 200],
                "columnWidths": [0.34, 0.165, 0.165, 0.165, 0.165],
                "rowHeights": [0.2] * 5, "style": "$default", "rows": rows})
    els.append(txt("tblc", [520, 308, 400, 20],
                   "port 恒为 0.05（不参与插值，也不参与学习）", 10, "$gray"))
    els.append(rect("b1", [30, 336, 890, 78], "$xlight"))
    els.append(rect("b1bar", [30, 336, 6, 78], "$mid"))
    els.append(txt("b1t", [50, 344, 860, 62],
                   "<strong>和「学权重」的分工</strong>：外层学习器负责<strong>微调</strong>"
                   "（每 200 episode 一次，量级 ±几 M）；开局库负责<strong>方向</strong>"
                   "（一次性标定，量级 −4 ~ −5M）。前者容错，后者定方向。", 12, "$text"))
    els.append(txt("note", [30, 428, 890, 18],
                   "数据现状（不在本页展开）：sb18 上 α 0→0.5 约 −4.5M（n=3），α 0.5→1.0 在噪声内饱和；"
                   "sb1 的 α 曲线待补。", 10, "$gray"))
    return page("实现与分工：旋钮能复现，且不和学习器抢活儿",
                "α 的全部信息就是一行系数；端点写进 config 就能复现", els, 2)


def main():
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(os.path.join(DECK, "opening"), exist_ok=True)
    fig_alpha()
    spec = dict(THEME)
    names = []
    for i, fn in enumerate((page1, page2), start=1):
        name = f"opening/{i:02d}_" + {1: "idea", 2: "api"}[i] + ".page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(fn(), fh, allow_unicode=True, sort_keys=False, width=200)
        names.append(name)
    spec["pages"] = names
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
    print("wrote", SPEC, len(names), "pages")
    for a in (0.0, 0.5, 1.0):
        print(f"  df path α={a}: {[round(v,3) for v in interp(DF_PATH, a)]}")
        print(f"  uni path α={a}: {[round(v,3) for v in interp(UNI_PATH, a)]}")


if __name__ == "__main__":
    main()
