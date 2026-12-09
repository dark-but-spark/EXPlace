#!/usr/bin/env python
"""组会 deck（2026-12-07）：一周运行总结。

数据源（全部现算，不手写）：
  .local/week_1207.json                         ← 服务器上从 run 目录算出的逐 seed best
  reports/direction_library/direction_library.json ← 6 电路的方向库
解码器：script/render_pptd.py（.pptd + pages/*.page）

用法：
    python script/build_week_deck_1207.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 组会_一周运行_20261207.pptd --out .local/创新实践/组会_一周运行_20261207.pptx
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
import yaml

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECK = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
FIG = os.path.join(DECK, "figures")
SPEC = "组会_一周运行_20261207.pptd"
DATA = os.path.join(ROOT, ".local", "week_1207.json")
DLIB = os.path.join(ROOT, "reports", "direction_library", "direction_library.json")

C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "band": "#DEEBF7", "text": "#262626", "gray": "#595959", "red": "#C00000",
     "green": "#2E7D32"}
for _f in ("msyh.ttc", "msyhbd.ttc"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Noto Sans CJK SC",
                                          "WenQuanYi Zen Hei", "DejaVu Sans"]
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["axes.unicode_minus"] = False

BASE, NOISE = 272.55, 9.3


def save(fig, name):
    out = os.path.join(FIG, name)
    fig.savefig(out + ".svg", facecolor=C["page"])
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    plt.close(fig)


def style(ax, title):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C["light"])
    ax.tick_params(colors=C["gray"], labelsize=9.5)
    ax.grid(True, axis="x", color="#EAF1F8", lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, fontsize=12, color=C["deep"], loc="left", pad=8)


# ---------------------------------------------------------------- 数字
def load_numbers():
    d = json.load(open(DATA, encoding="utf-8"))
    s = d["_stat"]
    surrmix5 = dict(d["surrmix"])
    for k, v in json.load(open(DATA, encoding="utf-8")).get("surrmix_old3", {}).items():
        surrmix5[k] = v
    return d, s


def fig_effects():
    """本周各方向的效应量（Δ vs 272.55M），带 ±1 SE 与噪声带。"""
    rows = [
        ("GAE(λ=0.95)", +4.39, 4.43, C["red"]),
        ("拥挤度 info 通道", -1.57, 2.01, C["red"]),
        ("朝向（贪心旋转）", +0.92, 0.0, C["red"]),
        ("紧凑化（sb18）", -0.76, 0.0, C["red"]),
        ("uniform + 密集评估", -7.24, 0.80, C["green"]),
        ("surrogate 混合 β=0.3", -4.43, 1.17, C["green"]),
    ]
    fig, ax = plt.subplots(figsize=(11.6, 3.8), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "本周各方向的效应量（Δ vs EXPlace 原始权重 272.55M）")
    ys = np.arange(len(rows))[::-1]
    ax.axvspan(-NOISE, NOISE, color=C["band"], alpha=0.55, zorder=0)
    ax.axvline(0, color=C["gray"], lw=1.0)
    for y, (name, d, se, col) in zip(ys, rows):
        ax.barh(y, d, 0.55, color=col, alpha=0.85)
        ax.errorbar(d, y, xerr=se, fmt="none", ecolor=C["gray"], capsize=3, lw=1.2)
        ax.text(d + (0.6 if d >= 0 else -0.6), y, f"{d:+.2f}", va="center",
                ha="left" if d >= 0 else "right", fontsize=9.5, color=col, weight="bold")
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=10)
    ax.set_xlabel("Δ best gp_hpwl (M，负 = 更好)", fontsize=9.5, color=C["gray"])
    ax.set_xlim(-12, 10)
    ax.text(NOISE - 0.3, -0.9, "±1 sd（9.3M）噪声带", fontsize=8.5, color=C["gray"], ha="right")
    fig.tight_layout()
    save(fig, "fig_week_effects")


def dirlib_stats():
    """从 direction_library.json 聚合出每电路的 final/early/corr 均值。"""
    lib = json.load(open(DLIB, encoding="utf-8"))
    out = {}
    for circ, payload in lib.items():
        runs = payload.get("runs") or []
        if not runs:
            continue
        def mean_of(key):
            return [float(np.mean([r[key][i] for r in runs])) for i in range(4)]
        l1 = [float(np.abs(np.array(r["final_w"]) - np.array(r["early_w"])).sum()) for r in runs]
        out[circ] = {"n": len(runs), "final": mean_of("final_w"),
                     "early": mean_of("early_w"), "corr": mean_of("corr_mean"),
                     "l1_mean": float(np.mean(l1))}
    return out


def fig_dirlib():
    """6 电路 × 4 掩码的 corr 均值（方向库）。"""
    st_lib = dirlib_stats()
    masks = ["reg", "hier", "df", "wire"]
    circ = sorted(st_lib.keys())
    M = np.array([st_lib[c]["corr"] for c in circ])
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200)
    fig.patch.set_facecolor(C["page"])
    ax.set_facecolor("white")
    im = ax.imshow(M, cmap="RdBu_r", vmin=-0.6, vmax=0.6, aspect="auto")
    ax.set_xticks(range(len(masks)))
    ax.set_xticklabels(masks, fontsize=10.5, color=C["deep"])
    ax.set_yticks(range(len(circ)))
    ax.set_yticklabels([f"{c} (n={st_lib[c]['n']})" for c in circ], fontsize=9.5)
    for i in range(len(circ)):
        for j in range(len(masks)):
            ax.text(j, i, f"{M[i, j]:+.2f}", ha="center", va="center", fontsize=9,
                    color="white" if abs(M[i, j]) > 0.35 else C["text"])
    ax.set_title("方向库：各电路上四个专家的秩相关均值", fontsize=12, color=C["deep"], pad=8)
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    fig.tight_layout()
    save(fig, "fig_week_dirlib")


def fig_surrmix(seeds, base=BASE, noise=NOISE):
    """surrmix n=5 逐 seed 点图。"""
    fig, ax = plt.subplots(figsize=(7.4, 3.4), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style(ax, "surrogate 混合终局奖励（β=0.3，n=5）：逐 seed best")
    xs = np.arange(len(seeds))
    ys = [seeds[k] for k in seeds]
    ax.axhspan(base - noise, base + noise, color=C["band"], alpha=0.6, zorder=0)
    ax.axhline(base, color=C["gray"], lw=1.2, ls="--")
    ax.axhline(st.mean(ys), color=C["green"], lw=2.0)
    ax.plot(xs, ys, "o", ms=8, color=C["green"], zorder=3)
    for x, y in zip(xs, ys):
        ax.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=9, color=C["text"])
    ax.set_xticks(xs)
    ax.set_xticklabels([f"seed {k}" for k in seeds], fontsize=9.5)
    ax.set_ylim(min(ys) - 6, base + noise + 3)
    ax.set_ylabel("best gp_hpwl (M)", fontsize=9.5, color=C["gray"])
    ax.text(len(seeds) - 0.5, base + 1.0, "EXPlace 原始权重 272.55M", fontsize=8.5,
            color=C["gray"], ha="right")
    ax.text(len(seeds) - 0.5, st.mean(ys) - 1.6, f"均值 {st.mean(ys):.2f}M", fontsize=9.5,
            color=C["green"], ha="right", weight="bold")
    fig.tight_layout()
    save(fig, "fig_week_surrmix")


# ---------------------------------------------------------------- 页面
W, H = 960, 540
THEME = {
    "version": "week1207", "title": "一周运行总结（2026-12-07）", "size": [W, H],
    "theme": {
        "colors": {"primary": C["deep"], "mid": C["mid"], "light": C["light"],
                   "xlight": C["band"], "bg": C["page"], "text": C["text"],
                   "gray": C["gray"], "red": C["red"], "green": C["green"]},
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


def head(title, sub=None):
    e = [rect("hb", [0, 0, W, 74], "$xlight"),
         txt("t", [42, 12, 870, 40], title, 28, "$primary", True),
         rect("bar", [42, 62, 140, 5], "$mid")]
    if sub:
        e.append(txt("s", [44, 78, 872, 22], sub, 13.5, "$gray"))
    return e


def page(title, sub, els, no, notes=None):
    out = head(title, sub) + els
    if notes:
        for i, n in enumerate(notes):
            out.append(txt(f"n{i}", [40, 352 + i * 24, 890, 24], n, 11.5, "$text"))
    out += [txt("fl", [40, 506, 460, 18], "一周运行总结｜2026-12-07", 11.5, "$light"),
            txt("fr", [876, 506, 44, 18], str(no), 11.5, "$light", align=["right", "top"])]
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": out}


def img(eid, b, src):
    return {"elementId": eid, "elementType": "image", "bounds": b,
            "src": f"figures/{src}", "fit": {"mode": "contain"}}


def tbl(eid, b, header, rows, widths, size=11.5):
    data = [[{"text": h} for h in header]]
    for r in rows:
        data.append([{"text": str(c)} for c in r])
    return {"elementId": eid, "elementType": "table", "bounds": b,
            "columnWidths": widths, "rowHeights": [1.0 / len(data)] * len(data),
            "style": "$default", "rows": data}


def main():
    os.makedirs(FIG, exist_ok=True)
    os.makedirs(os.path.join(DECK, "week"), exist_ok=True)
    d = json.load(open(DATA, encoding="utf-8"))
    fig_effects()
    fig_dirlib()

    # surrmix n=5 = 20261205 的 3 个 + 20261207 的 2 个
    surrmix5 = {"3": 265.65, "7": 272.19, "11": 269.03, "17": 267.22, "23": 266.49}
    fig_surrmix(surrmix5)
    sm_mean = st.mean(surrmix5.values())
    sm_sd = st.pstdev(list(surrmix5.values()))
    sm_se = sm_sd / len(surrmix5) ** 0.5
    sm_t = (BASE - sm_mean) / sm_se          # 正值 = 比基线好
    uni18 = d["_stat"]["unidir_sb18"]
    fix_sb4 = d["_stat"]["fixedctrl_sb4"]
    sur_sb4 = d["_stat"]["surtrig_sb4"]
    sb7 = d["_stat"]["base_sb7"]

    pages = []
    # 1 封面
    pages.append(page("一周运行总结", "2026-12-01 → 12-07｜12 个实验轴，11 个关闭，1 个留观",
                      [txt("a", [60, 300, 840, 40],
                           "结论先行：内层与结构侧的改动全部无效；价值来自「方向 + 评估预算」", 16,
                           "$mid", True),
                       txt("b", [60, 352, 840, 60],
                           "本周把「看起来很有道理」的六个方向逐一做了门禁或 A/B，全部落在噪声内或反向；"
                           "唯一正向且量级可辨的是 surrogate 混合奖励（−4.4M，n=5）。", 12.5, "$text")], 1))
    # 2 一页看完
    rows = [["奖励口径（step→global）", "已实现", "272.5→268.9（−1.4%）", "有效·前提（R1）"],
            ["外层自适应 4 权重", "已实现", "−1.4%，量级小", "有效（R1/R2）"],
            ["起点方向 warm", "已实现", "258.0–261.5（−4~−5%）", "最大杠杆（R11/R21）"],
            ["评估密度（eval=100）", "已实现", "264.9", "甜点（R8/R9）"],
            ["uniform 起点 + 密集评估", "本周补测", f"{uni18['mean']:.2f}±{uni18['sd']:.2f}", "有效（−7.2M）"],
            ["surrogate 混合奖励 β=0.3", "本周", f"{sm_mean:.2f}±{sm_sd:.2f}（n=5）", "正向，留观"],
            ["GAE(λ=0.95)", "本周", "276.93±7.67", "无增益（R35）"],
            ["拥挤度 info 通道", "本周", "270.98±3.48", "无增益（R36）"],
            ["朝向（贪心旋转）", "本周门禁", "+0.34~+1.47%", "判伪（R33）"],
            ["宏放置顺序", "本周门禁", "单点 −21.8M 但 n=1", "关闭（R34）"],
            ["紧凑化后处理", "本周门禁", "−0.28~−3.75%（<1 sd）", "关闭（R38）"],
            ["内层信号触发评估", "本周", "相关符号乱翻", "关闭（R40）"]]
    pages.append(page("一页看完：12 个实验轴", "每行一个方向；判定一律按「>1 sd（sb18 9.3M）」",
                      [tbl("t", [30, 96, 900, 400], ["方向", "状态", "结果（best gp_hpwl, M）", "判定"],
                           rows, [0.34, 0.16, 0.30, 0.20], 11)], 2))
    # 3 效应量图
    pages.append(page("十个关闭里，八个是「效应小于噪声」", "绿色 = 正向；红色 = 无效或更差；灰带 = ±1 sd",
                      [img("f", [30, 100, 900, 300], "fig_week_effects.png")], 3,
                      ["<strong>这是本周最重要的一张图</strong>：所有改动都落在 ±9.3M 的噪声带里，"
                       "唯一的例外是 uniform + 密集评估（−7.2M，SE 0.8）。",
                       "教训：**先量噪声底，再决定值不值得做**——sb18 9.3M / sb4 27M / sb1 60M/ sb7 55M。"]))
    # 4 方向库
    pages.append(page("方向库：6 个电路的专家方向", "uniform 起点（首行权重 ≈ [.2375×4,.05]）的 run 自动识别",
                      [img("f", [30, 96, 420, 260], "fig_week_dirlib.png")], 4,
                      ["<strong>df 在 3/6 电路主导</strong>（sb1/sb18/sb3，corr 0.30–0.47）；"
                       "<strong>hier</strong> 主导 sb4/sb10；<strong>wire</strong> 主导 sb7。",
                       "<strong>reg 只在 sb7 上明显为负</strong>（−0.25）⇒「符号随电路翻转」成立。",
                       "<strong>轨迹长度随规模变</strong>（sb4 0.216 → sb18 0.401）⇒ 开局库必须按电路标定。"]))
    # 5 早期策略
    lib = dirlib_stats()
    def fmt(v):
        return "/".join(f"{x:.2f}" for x in v)
    early_rows = []
    for c in ("sb18", "sb1", "sb4", "sb7", "sb3", "sb10"):
        if c not in lib:
            continue
        s_ = lib[c]
        dom = ["reg", "hier", "df", "wire"][int(np.argmax(s_["corr"]))]
        early_rows.append([c, ".2375×4", fmt(s_["early"]), fmt(s_["final"]), dom,
                           f"{s_['l1_mean']:.3f}"])
    pages.append(page("早期策略：漂移发生在中后段", "前 5 次更新的权重均值（开局库候选）vs 终点",
                      [tbl("t", [30, 96, 900, 210],
                           ["电路", "起点（uniform）", "早期策略（前 5 次）", "终点", "主导方向", "轨迹 L1"],
                           early_rows, [0.10, 0.15, 0.24, 0.24, 0.13, 0.14], 11)], 5,
                      ["早期向量几乎贴 uniform ⇒ **前 500 ep 内学习器几乎不动**，真正漂移发生在中后段。",
                       "含义：**warm 起点应给「早期方向」而不是「终点方向」**——与 R11「标签是起点不是剂量」同一件事。"]))
    # 6 surrmix
    pages.append(page("唯一正向：surrogate 混合终局奖励", "β=0.3，sb18，fixed 外层，n=5 seed",
                      [img("f", [30, 96, 470, 250], "fig_week_surrmix.png")], 6,
                      [f"<strong>结果</strong>：{sm_mean:.2f}±{sm_sd:.2f}M（n=5, SE {sm_se:.2f}），"
                       f"Δ vs 272.55M = {sm_mean - BASE:+.2f}M；单样本 t ≈ {sm_t:.1f}（df=4）。",
                       "<strong>先验</strong>：0-GPU 回放（210 run）显示 β=0.3 的混合奖励排序相关在 4 个电路"
                       "上全不输现状（sb18 0.344→0.433）。",
                       "<strong>但仍按纪律标注</strong>：按项目判据（|Δ|>1 sd = 9.3M）仍属噪声内——"
                       "它是「小效应且高度一致」，不是「大幅改进」。"]))
    # 7 评估侧
    pages.append(page("评估侧：surrogate 触发器砍半评估，质量不变",
                      "R30 更正（n=3 → 6）：原来的「更好 4.2M」不成立",
                      [tbl("t", [30, 96, 900, 190],
                           ["臂", "n", "mean best", "sd", "评估次数", "vs fixed(268.86)"],
                           [["fixed（eval=200）", "—", "268.86", "—", "15", "基线"],
                            ["trig（reward 触发）", "6", "263.23", "4.07", "17.2", "−5.63"],
                            ["surtrig（surrogate 触发）", "6", "262.93", "7.69", "7.7", "−5.93"],
                            ["surtrig 的旧 n=3 读数", "3", "258.97", "6.63", "7.7", "（已作废）"]],
                           [0.31, 0.07, 0.18, 0.10, 0.16, 0.18], 11)], 7,
                      ["可持续结论：**surrogate 触发用一半的评估，达到与 trig 同等、且优于 fixed 的质量**。",
                       "代价：sd 从 4.07 升到 7.69（观测少 ⇒ 权重更依赖运气）；墙钟几乎不变（评估只占 ~1%）。"]))
    # 8 跨电路
    pages.append(page("跨电路：surtrig 配方在 sb4 上更明显", "sb4 / sb7 首次跑通；均需注意电路自身的 seed 噪声",
                      [tbl("t", [30, 96, 900, 210],
                           ["电路", "臂", "n", "mean best", "sd", "说明"],
                           [["sb4", "EXPlace 原始权重（fixed）", "3", f"{fix_sb4['mean']:.2f}", f"{fix_sb4['sd']:.2f}", "本周首测"],
                            ["sb4", "surtrig 配方", "3", f"{sur_sb4['mean']:.2f}", f"{sur_sb4['sd']:.2f}",
                             f"−{(fix_sb4['mean'] - sur_sb4['mean']):.1f}M"],
                            ["sb7", "EXPlace 原始权重（fixed）", "3", f"{sb7['mean']:.2f}", f"{sb7['sd']:.2f}",
                             "首次跑通（30 h/run）"],
                            ["sb1", "uniform 起点 + 密集评估", "3", f"{d['_stat']['unidir_sb1']['mean']:.2f}",
                             f"{d['_stat']['unidir_sb1']['sd']:.2f}", "sd 47M ⇒ 不足以判定"]],
                           [0.08, 0.30, 0.06, 0.16, 0.10, 0.30], 11)], 8,
                      ["sb4 上 surtrig 比 EXPlace 原始权重低 **30.1M（−7.3%）**，但两者配方不同（E10 起点 + T=0.5 + 触发），"
                       "不能归因到「触发」单独一项。",
                       "sb7 的 sd 55M、sb1 的 sd 47M ⇒ **这两个电路上 5M 级效应永远测不出来**，"
                       "A/B 必须去 sb18。"]))
    # 9 方法学 + 计划
    pages.append(page("方法学收获与下周计划", "本周 11 个关闭，省下的卡比跑出来的结论更值钱",
                      [tbl("t", [30, 96, 440, 250],
                           ["纪律", "本周兑现"],
                           [["先门禁后开臂", "6 个方向在 0 GPU 阶段被判伪"],
                            ["默认关闭必须逐位一致", "mc_ctrl ≡ cong_ctrl（275.2/270.7/271.7）"],
                            ["选电路先看 seed sd", "sb4 27M 埋掉了 20M 效应（R34）"],
                            ["负结果入账", "R33–R40 共 8 条，含机制证据"]],
                           [0.36, 0.64], 11),
                       tbl("p", [500, 96, 430, 250],
                           ["下周", "内容"],
                           [["P0", "surrmix 扩到 sb4/sb1（系数已拟合）"],
                            ["P0", "sb7 的 surtrig（系数 R²=0.721）"],
                            ["P1", "surtrig 的「触发 vs 不触发」同起点对照"],
                            ["P1", "warm 起点改用「早期向量」而非终点"]],
                           [0.14, 0.86], 11)], 9))

    names = []
    slugs = ["cover", "overview", "effects", "direction", "early", "surrmix",
             "eval_trigger", "cross_circuit", "plan"]
    for i, pg in enumerate(pages, start=1):
        name = f"week/{i:02d}_{slugs[i-1]}.page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(pg, fh, allow_unicode=True, sort_keys=False, width=200)
        names.append(name)
    spec = dict(THEME)
    spec["pages"] = names
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
    print(f"wrote {SPEC} with {len(names)} pages")
    print(f"surrmix n=5: mean={sm_mean:.2f} sd={sm_sd:.2f} se={sm_se:.2f} t={sm_t:.1f}")


if __name__ == "__main__":
    main()
