#!/usr/bin/env python
"""生成"方法 1：奖励口径 + 外层自适应"的 3 页 deck（.pptd + pages）。

不改动 deck_mine 里原有的创新实践 deck，只新增：
  deck_mine/方法1_奖励口径与自适应.pptd
  deck_mine/method1/01_dataflow.page / 02_pseudocode.page / 03_results.page

页 1  EXPlace 流程图 + 我们改动后的数据路径（figures/fig_method1_dataflow.png）
页 2  两段**可读版**伪代码（中文标识符，不是源码抄录）
页 3  结果与结论：基线用 fixed_step（EXPlace 原口径），并讨论噪声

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
            "cellStyle": {"fontSize": 13.5, "color": "$text", "align": ["center", "middle"]},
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


def page(els, no, bg="$bg"):
    els += [txt("footer-l", [40, 500, 460, 18], "方法 1｜奖励口径 + 外层自适应", 12, "$light"),
            txt("footer-r", [876, 500, 44, 18], str(no), 12, "$light",
                align=["right", "top"])]
    return {"pageType": "content", "background": {"type": "solid", "color": bg},
            "elements": els}


# ------------------------------------------------------------------ 页 1
def page1():
    els = head("方法 1 的数据路径：两处改动",
               "绿色虚线 = 新增回路；左下是奖励口径的对比（step 每步一次 vs global 整局一次）")
    els += [rect("figbg", [30, 100, 900, 348], "#FFFFFF"),
            {"elementId": "fig", "elementType": "image", "bounds": [34, 104, 892, 340],
             "src": "figures/fig_method1_dataflow.png", "fit": {"mode": "contain"}}]
    notes = [
        "<strong>① 口径先对</strong>：step 粒度下奖励本身就是「掩码加权和」，外层再拿掩码去和 PPA "
        "求相关就是循环论证 → 必须先 global。",
        "<strong>② 新增一条回路</strong>：评估 → Spearman 秩相关 → 4 个权重 → 回填融合，"
        "PPA 第一次真正参与训练。",
        "<strong>③ 只学 4 个</strong>：port 固定 0.05；外层用<strong>未加权</strong>的原始掩码代价，"
        "避免和权重互相污染。",
    ]
    for i, s in enumerate(notes):
        els.append(txt(f"n{i}", [40, 456 + i * 19, 890, 21], s, 11, "$text"))
    return page(els, 1)


# ------------------------------------------------------------------ 页 2
CODE1 = """# 改动 1：奖励口径  step → global
for ep in range(n_episodes):
    for macro in macro_order:            # 1 episode = 放完全部宏
        masks = {m: get_mask(m, macro) for m in MASK5}
        cost_norm = normalize(masks[m][x, y])   # EXPlace 原有归一化
        r_t = 0.0                               # << step 不再给奖励
        buffer.append(Transition(s, a, logp, r_t))
    total_cost = {m: sum(history[m]) for m in MASK5}
    buffer[-1].reward = -dot(w, total_cost) # << 整局只给一次
    reset_env()
"""

CODE2 = """# 改动 2：外层自适应（每 200 episode）
def update_weights(evals, w, prior):
    for m in MASK4:                        # reg/hier/df/wire
        hist[m] = cumulative_cost(evals, m)    # 原始单位，未加权
    penalty = rank(hpwl) + rank(-tns) + rank(-wns)
    for m in MASK4:                        # 秩归一化 PPA penalty
        rho[m] = spearman(hist[m], penalty)    # 秩相关替代梯度
        u[m] = max(rho[m], 0.0)                # 负相关置 0
    learned = softmax(u / T)                   # T = 0.25
    target = (1 - ps) * learned + ps * prior   # ps = 0.25
    w_new = min_w + (budget - 4 * min_w) * target   # budget = 0.95
    w = (1 - beta) * w + beta * w_new          # beta = 0.25
    w['port'] = 0.05                           # port 固定
    return w
"""


def page2():
    els = head("两段伪代码：改在哪、外层怎么算",
               "可读版伪代码：变量名用英文、中文只留注释；退火 / 触发式评估都不在这两段里")
    els += [rect("c1bg", [26, 100, 448, 296], "#FFFFFF"),
            rect("c1bar", [26, 100, 5, 296], "$mid"),
            txt("c1t", [42, 106, 420, 22], "改动 1｜奖励口径：step → global", 13.5,
                "$primary", True)]
    els.append(txt("c1", [38, 132, 428, 258], CODE1, 9.8,
                   family="Consolas", line_height=1.45))
    els += [rect("c2bg", [484, 100, 450, 296], "#FFFFFF"),
            rect("c2bar", [484, 100, 5, 296], "$green"),
            txt("c2t", [500, 106, 430, 22], "改动 2｜外层自适应（Spearman 秩相关）", 13.5,
                "$green", True)]
    els.append(txt("c2", [496, 132, 434, 258], CODE2, 9.8,
                   family="Consolas", line_height=1.45))
    notes = [
        "<strong>为什么用秩相关</strong>：PPA 不可微、每 200 episode 只有一个样本、方差大 ⇒ "
        "不做梯度，用 Spearman 当代理梯度。",
        "<strong>为什么先秩归一化 PPA</strong>：HPWL(~1e8) 会碾压 WNS(~1e1)，rank 后相加才可比。",
        "<strong>为什么要混先验 + 滑动平均</strong>：观测只有 4 个时 Spearman 只有 ±0.2 的几档，"
        "不锚定起点就会漂。",
    ]
    for i, s in enumerate(notes):
        els.append(txt(f"f{i}", [40, 408 + i * 26, 890, 24], s, 10.5, "$text"))
    return page(els, 2)


# ------------------------------------------------------------------ 页 3
def page3():
    els = head("结果：口径改对之后，自适应才开始起作用",
               "superblue18 × seed 3/7/11，3000 episode，mean best GP-HPWL；"
               "基线 = fixed_step（EXPlace 原口径）")
    rows = [[{"text": "臂"}, {"text": "mean best (M)"}, {"text": "Δ vs fixed_step"},
             {"text": "判定"}],
            [{"text": "fixed_step"}, {"text": "277.44"}, {"text": "—"}, {"text": "基线"}],
            [{"text": "fixed_global"}, {"text": "272.55"}, {"text": "−4.89 (−1.8%)"},
             {"text": "口径有效"}],
            [{"text": "adaptive_step"}, {"text": "278.24"}, {"text": "+0.80 (+0.3%)"},
             {"text": "与基线无法区分"}],
            [{"text": "adaptive_global"}, {"text": "268.86"}, {"text": "−8.58 (−3.1%)"},
             {"text": "唯一超噪声"}]] 
    els.append({"elementId": "tbl", "elementType": "table", "bounds": [40, 102, 880, 168],
                "columnWidths": [0.26, 0.22, 0.28, 0.24],
                "rowHeights": [0.2] * 5, "style": "$default", "rows": rows})
    concl = [
        ("+0.80M 不是「更差」，是噪声",
         "sb18 同配置 seed 摆幅 2.6–7.5M（3 seed 的标准误 ≥1.5M）。"
         "adaptive_step − fixed_step = +0.80M ⇒ <strong>只能说「step 下自适应没带来可测收益」</strong>。"),
        ("−4.89M 在噪声边缘，−8.58M 才算稳",
         "global 单独就 −4.89M；叠上自适应到 −8.58M，超出一个 sd。"
         "所以结论要等更多 seed 才能收紧。"),
        ("下一步：扩充",
         "sb1 + 更多 seed + 不同 evaluation_interval 上重复；"
         "<strong>把 −3.1% 从「描述性」升级成「换电路也成立」的结论</strong>。"),
    ]
    for i, (k, v) in enumerate(concl):
        top = 286 + i * 66
        els += [rect(f"d{i}", [40, top + 4, 6, 48], "$mid"),
                txt(f"k{i}", [58, top, 320, 26], k, 13.5, "$primary", True),
                txt(f"v{i}", [58, top + 24, 860, 42], v, 11, "$text")]
    els += [rect("band", [40, 486, 880, 26], "$xlight"),
            txt("bandt", [54, 490, 860, 20],
                "噪声标尺（写进报告时必须一起给）：sb18 同配置 sd 2.6–7.5M；"
                "sb1 sd 15–42M ⇒ sb18 上 <5M 的差异不能当结论", 10, "$primary", True)]
    return page(els, 3)


def main():
    os.makedirs(os.path.join(DECK, "method1"), exist_ok=True)
    os.makedirs(FIG_DST, exist_ok=True)
    for name in ("fig_explace_flow.svg", "fig_explace_flow.png",
                 "fig_method1_dataflow.svg", "fig_method1_dataflow.png"):
        src = os.path.join(FIG_SRC, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(FIG_DST, name))

    files = []
    for i, fn in enumerate((page1, page2, page3), start=1):
        slug = {1: "dataflow", 2: "pseudocode", 3: "results"}[i]
        name = f"method1/{i:02d}_{slug}.page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(fn(), fh, allow_unicode=True, sort_keys=False, width=200)
        files.append(name)

    d = dict(THEME)
    d["pages"] = files
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(d, fh, allow_unicode=True, sort_keys=False, width=200)
    print("wrote", SPEC, "with", len(files), "pages ->", DECK)


if __name__ == "__main__":
    main()
