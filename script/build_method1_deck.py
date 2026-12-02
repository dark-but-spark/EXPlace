#!/usr/bin/env python
"""生成"方法 1：奖励口径 + 外层自适应"的 3 页 deck（.pptd + pages）。

不改动 deck_mine 里原有的创新实践 deck，只新增：
  deck_mine/方法1_奖励口径与自适应.pptd
  deck_mine/method1/01_dataflow.page / 02_pseudocode.page / 03_results.page

页 1  在 EXPlace 流程图基础上画我们改动后的数据路径（图 = figures/fig_method1_dataflow.png）
页 2  两段伪代码：奖励口径（step→global）+ 外层自适应（Spearman 秩相关）
页 3  结果与结论（含"需要扩到更多电路/seed"的标注）

用法：
    python script/build_method1_deck.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 方法1_奖励口径与自适应.pptd --out .local/创新实践/方法1_奖励口径与自适应.pptx
"""

import os
import shutil

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECK = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
FIG_SRC = os.path.join(ROOT, ".local", "创新实践", "figures")
FIG_DST = os.path.join(DECK, "figures")
PAGES = os.path.join(DECK, "method1")
SPEC = "方法1_奖励口径与自适应.pptd"

W, H = 960, 540
THEME = {
    "version": "method1",
    "title": "方法 1：奖励口径 + 外层自适应",
    "size": [W, H],
    "theme": {
        "colors": {"primary": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
                   "xlight": "#DEEBF7", "bg": "#F4F9FD", "text": "#262626",
                   "gray": "#595959", "red": "#C00000", "green": "#2E7D32"},
        "textStyles": {
            "pageTitle": {"fontSize": 24, "bold": True, "color": "$primary",
                          "fontFamily": "微软雅黑"},
            "body": {"fontSize": 13, "color": "$text", "lineHeight": 1.5,
                     "fontFamily": "微软雅黑"},
            "small": {"fontSize": 10, "color": "$gray", "fontFamily": "微软雅黑"},
        },
        "tableStyles": {"default": {
            "cellStyle": {"fontSize": 14, "color": "$text", "align": ["center", "middle"]},
            "firstRowStyle": {"fill": {"type": "solid", "color": "$primary"},
                              "color": "#FFFFFF", "bold": True}}},
    },
}


def txt(eid, bounds, text, size=13, color=None, bold=False, align=None, family=None,
        line_height=None):
    c = {"text": text, "fontSize": size}
    if color:
        c["color"] = color
    if bold:
        c["bold"] = True
    if align:
        c["align"] = align
    if family:
        c["fontFamily"] = family
    if line_height:
        c["lineHeight"] = line_height
    return {"elementId": eid, "elementType": "text", "bounds": bounds, "content": c}


def rect(eid, bounds, color, shape="rect"):
    return {"elementId": eid, "elementType": "shape", "bounds": bounds,
            "shapeName": shape, "fill": {"type": "solid", "color": color}}


def head(title, subtitle):
    return [rect("head-band", [0, 0, W, 74], "$xlight"),
            txt("title", [42, 12, 870, 40], title, 29, "$primary", True),
            rect("bar", [42, 62, 140, 5], "$mid"),
            txt("subtitle", [44, 78, 872, 22], subtitle, 14, "$gray")]


def foot(no, els):
    els += [txt("footer-l", [40, 500, 460, 18],
                "方法 1｜奖励口径 + 外层自适应", 12, "$light"),
            txt("footer-r", [876, 500, 44, 18], str(no), 12, "$light",
                align=["right", "top"])]
    return els


def page(els, no, bg="$bg"):
    return {"pageType": "content", "background": {"type": "solid", "color": bg},
            "elements": foot(no, els)}


# ------------------------------------------------------------------ 页 1
def page1():
    els = head("方法 1 的数据路径：两处改动", "绿色虚线是新增的回路；其余步骤与 EXPlace 一模一样")
    els += [rect("figbg", [30, 100, 900, 352], "#FFFFFF"),
            {"elementId": "fig", "elementType": "image", "bounds": [34, 104, 892, 344],
             "src": "figures/fig_method1_dataflow.png", "fit": {"mode": "contain"}}]
    notes = [
        "<strong>① 口径先对</strong>：step 粒度下，奖励本身就是「掩码加权和」，"
        "外层再拿掩码去和 PPA 求相关就是循环论证 → 必须先 global。",
        "<strong>② 新增一条回路</strong>：评估 → Spearman 秩相关 → 4 个权重 → 回填融合，"
        "PPA 第一次真正参与训练。",
        "<strong>③ 只学 4 个</strong>：port 固定 0.05；外层用<strong>未加权</strong>的原始掩码代价，"
        "避免和权重互相污染。",
    ]
    for i, s in enumerate(notes):
        els.append(txt(f"n{i}", [40, 456 + i * 20, 890, 22], s, 11.5, "$text"))
    return page(els, 1)


# ------------------------------------------------------------------ 页 2
CODE1 = """for ep in 1..N:
  for macro in macro_order:              # 一次 episode = 放完全部宏
    masks  = {m: get_mask(m) for m in MASK5}
    c_norm = (masks[m][x,y] - rmin[m]) / (rmax[m]-rmin[m])   # EXPlace 原有归一化
    r_t = 0.0                            # << 改动 1：step 不再给奖励
    buf.append((s, a, logp, r_t, done))
  # episode 结束时补一次奖励（global 粒度）
  buf[-1].reward = -sum(w[m] * c_total[m] for m in MASK5)
  reset_env(); next_episode()
"""

CODE2 = """def outer_update(evals, w, prior):       # 每 K=200 episode 调一次
    for m in MASK4:                      # reg / hier / df / wire
        hist[m] = cumulative_mask_cost(evals, m)     # 未加权的原始单位
    pen = rank(hpwl) + rank(-tns) + rank(-wns)       # 秩归一化 PPA penalty
    for m in MASK4:
        rho[m] = spearman(hist[m], pen)              # 秩相关 = 代理梯度
        u[m]   = max(rho[m], 0.0)                    # 负相关直接置 0
    learned = softmax(u / T)                         # T = 0.25
    dist    = (1 - ps) * learned + ps * prior        # ps = 0.25，锚定起点
    target  = min_w + (budget - 4*min_w) * dist      # budget = 0.95, min_w = 0.02
    w = 0.75 * w + 0.25 * target                     # EMA（update_rate = 0.25）
    w['port'] = 0.05                                 # port 固定
    return w
"""


def page2():
    els = head("两段伪代码：改在哪、外层怎么算",
               "只有这两处是新代码；后面才引入的退火 / 触发式评估都不在这两段里")
    # 左：奖励口径
    els += [rect("c1bg", [30, 104, 448, 300], "#FFFFFF"),
            rect("c1bar", [30, 104, 5, 300], "$mid"),
            txt("c1t", [46, 110, 420, 22], "改动 1｜奖励口径：step → global", 14, "$primary", True)]
    els.append(txt("c1", [44, 138, 430, 258], CODE1, 9.5, "#1F2430",
                   family="Consolas", line_height=1.45))
    # 右：外层自适应
    els += [rect("c2bg", [488, 104, 442, 300], "#FFFFFF"),
            rect("c2bar", [488, 104, 5, 300], "$green"),
            txt("c2t", [504, 110, 420, 22], "改动 2｜外层自适应（Spearman 秩相关）", 14,
                "$green", True)]
    els.append(txt("c2", [502, 138, 424, 258], CODE2, 9.5, "#1F2430",
                   family="Consolas", line_height=1.45))
    # 底部三条注
    notes = [
        "<strong>为什么用 Spearman</strong>：PPA 不可微、每 200 episode 只有一个样本、方差大 ⇒ "
        "不做梯度，用秩相关当代理梯度，再经温度 softmax 变成分布。",
        "<strong>为什么先秩归一化 PPA</strong>：HPWL(~1e8) 会碾压 WNS(~1e1)，"
        "rank 后再相加才可比。",
        "<strong>为什么要混先验 + EMA</strong>：n=4 时 Spearman 只有 ±0.2 的几档取值，"
        "不锚定起点就会漂。",
    ]
    for i, s in enumerate(notes):
        els.append(txt(f"f{i}", [40, 414 + i * 26, 890, 24], s, 11, "$text"))
    return page(els, 2)


# ------------------------------------------------------------------ 页 3
def page3():
    els = head("结果：口径改对之后，自适应才开始起作用",
               "superblue18 × seed 3/7/11，3000 episode，mean best GP-HPWL（越低越好）")
    rows = [[{"text": "臂"}, {"text": "mean best (M)"}, {"text": "Δ vs fixed_global"},
             {"text": "结论"}],
            [{"text": "fixed_step"}, {"text": "277.44"}, {"text": "+4.89 (+1.8%)"},
             {"text": "原口径"}],
            [{"text": "fixed_global"}, {"text": "272.55"}, {"text": "—"},
             {"text": "对照"}],
            [{"text": "adaptive_step"}, {"text": "278.24"}, {"text": "+5.69 (+2.1%)"},
             {"text": "自适应失效"}],
            [{"text": "adaptive_global"}, {"text": "268.86"}, {"text": "−3.69 (−1.4%)"},
             {"text": "有效"}]]
    els.append({"elementId": "tbl", "elementType": "table", "bounds": [40, 104, 880, 168],
                "columnWidths": [0.26, 0.22, 0.26, 0.26],
                "rowHeights": [0.2] * 5, "style": "$default", "rows": rows})
    concl = [
        ("口径是前提", "step 下自适应反而 +5.69M；只有 global 下才 −3.69M。"
                       "两个改动必须一起才成立。"),
        ("幅度有限", "−1.4% 明显小于「起点方向」的 −4~−5%（第 14 页），"
                    "说明外层负责微调、方向负责量级。"),
        ("需要扩充验证", "目前只有 superblue18 / 3 seed。要在 sb1、更多 seed、"
                        "不同 evaluation_interval 上重复，"
                        "<strong>才能把 −1.4% 从描述性结果升级为一致结论</strong>。"),
    ]
    for i, (k, v) in enumerate(concl):
        top = 292 + i * 62
        els += [rect(f"d{i}", [40, top + 6, 6, 44], "$mid"),
                txt(f"k{i}", [58, top, 200, 26], k, 14, "$primary", True),
                txt(f"v{i}", [58, top + 24, 860, 40], v, 11.5, "$text")]
    els += [rect("band", [40, 470, 880, 26], "$xlight"),
            txt("bandt", [54, 474, 860, 20],
                "下一步：sb1 补 seed + 多电路重复 + 与 warm 起点组合 —— 目标是把这条回路做成"
                "「换电路也成立」的结论", 10.5, "$primary", True)]
    return page(els, 3)


def main():
    os.makedirs(PAGES, exist_ok=True)
    os.makedirs(FIG_DST, exist_ok=True)
    # 把 EXPlace 流程图与数据路径图都放进 deck_mine/figures
    for name in ("fig_explace_flow.svg", "fig_explace_flow.png",
                 "fig_method1_dataflow.svg", "fig_method1_dataflow.png"):
        src = os.path.join(FIG_SRC, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(FIG_DST, name))

    files = []
    for i, fn in enumerate((page1, page2, page3), start=1):
        spec = fn()
        name = f"method1/{i:02d}_" + {1: "dataflow", 2: "pseudocode", 3: "results"}[i] + ".page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
        files.append(name)

    d = dict(THEME)
    d["pages"] = files
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(d, fh, allow_unicode=True, sort_keys=False, width=200)
    print("wrote", SPEC, "with", len(files), "pages ->", DECK)


if __name__ == "__main__":
    main()
