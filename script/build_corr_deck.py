#!/usr/bin/env python
"""第二部分（电路相关性）的 3 页 deck + 3 张图。

数据来源：本地归档的原始权重/相关序列
    .local/archive/group_meetings/group_meeting_2026-11-19/chart_data/raw/rw__*.csv
每行 = 一次评估：episode, ppa_penalty, weight_{5}, corr_{5}

页 1  一次完整运行里，四个系数与四条相关性的轨迹（看"偏向某个参数"）
页 2  短跑：不同 seed 的**前几次**评估里，相关性会出现很大的值（±0.8）且 seed 之间不一致
页 3  把被偏向的参数做成 heavy 开局 → 结果更好（对比 EXPlace 原始权重）

用法：
    python script/build_corr_deck.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 第二部分_电路相关性.pptd --out .local/创新实践/第二部分_电路相关性.pptx
"""

import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, ".local", "archive", "group_meetings",
                   "group_meeting_2026-11-19", "chart_data", "raw")
DECK = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
FIG = os.path.join(DECK, "figures")
SPEC = "第二部分_电路相关性.pptd"

C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "band": "#DEEBF7", "text": "#262626", "gray": "#595959",
     "reg": "#1F4E79", "hier": "#2E75B6", "df": "#2E7D32", "wire": "#C00000",
     "green": "#2E7D32"}
MASKS = ["reg", "hier", "df", "wire"]

for _f in ("msyh.ttc", "msyhbd.ttc"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "Microsoft YaHei"
matplotlib.rcParams["svg.fonttype"] = "none"      # SVG 里保留可编辑的 <text>
matplotlib.rcParams["axes.unicode_minus"] = False


# ---------------------------------------------------------------- 读数据
def load(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for r in csv.DictReader(fh):
            rows.append(r)
    ep = np.array([float(r["episode"]) for r in rows])
    w = {m: np.array([float(r[f"weight_{m}"]) if r[f"weight_{m}"] else np.nan
                      for r in rows]) for m in MASKS + ["port"]}
    c = {m: np.array([float(r[f"corr_{m}"]) if r.get(f"corr_{m}") else np.nan
                      for r in rows]) for m in MASKS}
    return ep, w, c


def pick(pattern):
    hits = sorted(glob.glob(os.path.join(RAW, pattern)))
    return hits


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


# ---------------------------------------------------------------- 图 1
def fig_weights(path, outbase):
    ep, w, c = load(path)
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.1), dpi=200)
    fig.patch.set_facecolor(C["page"])

    ax = axes[0]
    style_ax(ax, "四个系数（weight）随训练变化")
    for m in MASKS:
        ax.plot(ep, w[m], marker="o", ms=3.5, lw=1.8, color=C[m],
                label=f"{m}（终点 {w[m][-1]:.2f}）")
    ax.axhline(0.05, color=C["gray"], lw=1.0, ls=":")
    ax.text(ep[-1], 0.062, "port = 0.05（固定）", ha="right", fontsize=8.5, color=C["gray"])
    ax.set_xlabel("episode", fontsize=10, color=C["gray"])
    ax.set_ylabel("权重", fontsize=10, color=C["gray"])
    ax.set_ylim(0, 0.52)
    ax.legend(fontsize=9, frameon=False, loc="upper right")

    ax = axes[1]
    style_ax(ax, "四条相关性（Spearman，与 PPA penalty）")
    for m in MASKS:
        ax.plot(ep, c[m], marker="s", ms=3.5, lw=1.6, color=C[m], label=m)
    ax.axhline(0, color=C["gray"], lw=1.0)
    ax.set_ylim(-1.05, 1.05)
    ax.set_xlabel("episode", fontsize=10, color=C["gray"])
    ax.set_ylabel("秩相关系数", fontsize=10, color=C["gray"])
    ax.legend(fontsize=9, frameon=False, loc="lower right", ncol=2)

    fig.tight_layout()
    out = os.path.join(FIG, outbase)
    fig.savefig(out + ".svg", facecolor=C["page"])
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    plt.close(fig)
    return w, c, ep


# ---------------------------------------------------------------- 图 2（雷达，0 在半径一半）
def fig_shortrun_radar(paths, outbase, n_updates=4, vmax=1.0):
    """四条方向（reg/hier/df/wire）为轴；每条序列 = 一个 seed 的相关系数。
    轴范围取 -vmax..+vmax ⇒ 0 点正好落在半径一半处，负相关落在内圈。"""
    import numpy as np

    fig = plt.figure(figsize=(11.4, 4.3), dpi=200)
    fig.patch.set_facecolor(C["page"])
    angles = np.linspace(0, 2 * np.pi, len(MASKS), endpoint=False).tolist()
    angles += angles[:1]

    panels = []
    for p in paths:
        ep, w, c = load(p)
        seed = os.path.basename(p).split("__")[-1].replace(".csv", "")
        with open(p, encoding="utf-8", errors="replace") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("updated") == "1"]
        upd = [np.array([float(r[f"corr_{m}"]) for m in MASKS]) for r in rows[:n_updates]]
        panels.append((seed.split("s")[-1], upd))

    for i, (seed, upd) in enumerate(panels):
        ax = fig.add_subplot(1, len(panels), i + 1, polar=True)
        ax.set_facecolor("white")
        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)
        ax.set_ylim(-vmax, vmax)                 # ← 0 在半径一半
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(MASKS, fontsize=11, color=C["deep"])
        ax.set_yticks([-vmax, -0.5, 0, 0.5, vmax])
        ax.set_yticklabels(["-1", "", "0", "", "+1"], fontsize=7.5, color=C["gray"])
        ax.tick_params(pad=1)
        ax.grid(color="#E3EEF7", lw=0.8)
        ax.spines["polar"].set_color(C["light"])
        # 0 点圆环：加粗虚线，标出「一半位置 = 0」
        ax.plot(np.linspace(0, 2 * np.pi, 200), np.zeros(200),
                lw=1.8, ls=(0, (5, 3)), color=C["gray"], zorder=3)
        for k, (vec, lab) in enumerate(zip(upd, [f"第{j + 1}次" for j in range(len(upd))])):
            vals = vec.tolist() + [vec[0]]
            ax.plot(angles, vals, lw=1.6 if k == 0 else 1.1,
                    marker="o", ms=3.5 if k == 0 else 2.5,
                    color=C["mid"] if k == 0 else C["light"],
                    label=lab if i == 0 else None, zorder=4)
        ax.set_title(f"seed {seed}", fontsize=12, color=C["deep"], pad=14)
    fig.legend(loc="lower center", ncol=4, frameon=False, fontsize=9.5)
    fig.text(0.5, 0.955, "0 点在半径一半处：向外为正相关，向内为负相关（同一轴）",
             ha="center", fontsize=9.5, color=C["gray"])
    fig.tight_layout(rect=(0, 0.06, 1, 0.93))
    out = os.path.join(FIG, outbase)
    fig.savefig(out + ".svg", facecolor=C["page"])
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- 图 3
def fig_heavy(path_base, outbase, arms):
    """arms: [(label, mean_best_M, delta_pct, color_key)]"""
    fig, ax = plt.subplots(figsize=(11.6, 3.6), dpi=200)
    fig.patch.set_facecolor(C["page"])
    style_ax(ax)
    labels = [a[0] for a in arms]
    vals = [a[2] for a in arms]
    colors = [C[a[3]] for a in arms]
    x = np.arange(len(arms))
    ax.bar(x, vals, 0.52, color=colors, alpha=0.9)
    for i, (lab, best, d, _) in enumerate(arms):
        y = d
        off = 0.25 if y >= 0 else -0.55
        ax.text(i, y + off, f"{d:+.2f}%\n{best:.1f}M", ha="center", fontsize=9,
                color=C["text"], weight="bold")
    ax.axhline(0, color=C["gray"], lw=1.2)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5)
    ax.set_ylabel("Δ vs EXPlace 原始权重 272.55M (%)", fontsize=9.5, color=C["gray"])
    ax.set_ylim(-6.4, 1.6)
    fig.tight_layout()
    out = os.path.join(FIG, outbase)
    fig.savefig(out + ".svg", facecolor=C["page"])
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- 页
W, H = 960, 540
THEME = {
    "version": "corr", "title": "第二部分：电路相关性", "size": [W, H],
    "theme": {
        "colors": {"primary": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
                   "xlight": "#DEEBF7", "bg": "#F4F9FD", "text": "#262626",
                   "gray": "#595959", "red": "#C00000", "green": "#2E7D32"},
        "textStyles": {
            "pageTitle": {"fontSize": 24, "bold": True, "color": "$primary",
                          "fontFamily": "微软雅黑"},
            "body": {"fontSize": 13, "color": "$text", "lineHeight": 1.5,
                     "fontFamily": "微软雅黑"}},
        "tableStyles": {"default": {
            "cellStyle": {"fontSize": 13, "color": "$text", "align": ["center", "middle"]},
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
    return {"elementId": eid, "elementType": "shape", "bounds": b,
            "shapeName": "rect", "fill": {"type": "solid", "color": color}}


def page(els, no, subtitle, title, notes):
    els = [rect("band", [0, 0, W, 74], "$xlight"),
           txt("t", [42, 12, 870, 40], title, 29, "$primary", True),
           rect("bar", [42, 62, 140, 5], "$mid"),
           txt("s", [44, 78, 872, 22], subtitle, 13.5, "$gray")] + els
    for i, n in enumerate(notes):
        els.append(txt(f"n{i}", [40, 428 + i * 24, 890, 24], n, 11, "$text"))
    els += [txt("fl", [40, 506, 460, 18], "第二部分｜电路相关性", 11.5, "$light"),
            txt("fr", [876, 506, 44, 18], str(no), 11.5, "$light", align=["right", "top"])]
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": els}


def img(eid, b, src):
    return {"elementId": eid, "elementType": "image", "bounds": b,
            "src": f"figures/{src}", "fit": {"mode": "contain"}}


def build_deck(w_last, c_end, first_corr, arms):
    pages = []
    pages.append(page([
        rect("figbg", [30, 100, 900, 300], "#FFFFFF"),
        img("fig", [34, 104, 892, 292], "fig_corr_run.png")],
        1, "追踪一次完整运行：系数在漂，而且偏向的那一个和我们后来的证据相反",
        "superblue18 / seed 3 / 3000 episode；左图系数，右图与之对应的秩相关",
        [f"<strong>现象</strong>：0.45/0.20/0.15/0.15 → "
         f"reg {w_last['reg']:.2f} / hier {w_last['hier']:.2f} / "
         f"df {w_last['df']:.2f} / wire {w_last['wire']:.2f}；"
         f"reg 的相关性长期为负（末次 {c_end['reg']:+.2f}），份额被 wire 吃掉"
         f"（末次 {c_end['wire']:+.2f}）。",
         f"<strong>关键</strong>：df 的相关性一直贴着 0（末次 {c_end['df']:+.2f}），"
         "可跨电路证据显示 df 才是唯一稳定为正的方向 ⇒ "
         "<strong>靠训练自己漂，选错了参数</strong>。",
         "<strong>原因</strong>：相关性只是输入之一，EMA(0.75/0.25) + 先验(0.25) "
         "决定了谁能持续吃到份额 → 于是改为「直接把方向写成开局」。"]))
    seeds = sorted(first_corr)
    pages.append(page([
        rect("figbg", [30, 100, 900, 300], "#FFFFFF"),
        img("fig", [34, 104, 892, 292], "fig_corr_shortrun.png")],
        2, "短跑：前几次评估的相关性又极端又互相矛盾",
        "极坐标雷达：0 在半径一半处，向外为正、向内为负；每个 seed 三条线 = 前 3 次评估",
        [f"<strong>极端</strong>：第一次更新（ep400）df 就给到 "
         + " / ".join(f"{s} {first_corr[s]['df']:+.1f}" for s in seeds)
         + "，n=4 时 Spearman 能直接给到 ±1.0。",
         f"<strong>矛盾</strong>：同一次评估里 reg 在 "
         + " / ".join(f"{s} {first_corr[s]['reg']:+.1f}" for s in seeds)
         + "，hier 与 wire 的符号也在 seed 间来回翻。",
         "<strong>含义</strong>：单次短跑的 ρ 不能当方向依据；"
         "方向要靠「多次运行 + 跨电路」的一致性（也就是后面 df 拿到 +0.40/+0.37 的证据链）。"]))
    arms_desc = "　".join(f"{a[0].split('（')[0]} {a[1]:.1f}M" for a in arms[1:])
    pages.append(page([
        rect("figbg", [30, 100, 900, 300], "#FFFFFF"),
        img("fig", [34, 104, 892, 292], "fig_corr_heavy.png")],
        3, "验证：把被挑中的方向做成 heavy 开局，确实更好",
        "superblue18，对照 = EXPlace 原始权重 272.55M（reg-heavy）",
        [f"<strong>结果</strong>：{arms_desc}；最好的 df+hier heavy 259.1M（−4.93%）。",
         "<strong>方向可信、强度有限</strong>：heavy 稳定赢过 reg-heavy，"
         "但不同 heavy 之间差 1–2 个 sd（seed 摆幅 2.6–7.5M）。",
         "<strong>本页局限</strong>：这批实验的 PPA penalty 还没做秩归一化"
         "（rank 版本 11-26 才加），当时的 ρ 主要反映 HPWL，不是完整 PPA。"]))
    return {"pages": pages}


def main():
    os.makedirs(FIG, exist_ok=True)
    # 页 1：一次完整运行（16 次评估）
    p1 = pick("*global_multidesign_adaptive_fixed_20261012_095649__adaptive_global__superblue18__s3.csv")
    p1 = p1[0] if p1 else pick("*__adaptive_global__superblue18__s3.csv")[0]
    w, c, ep = fig_weights(p1, "fig_corr_run")
    # 页 2：三个 seed 的前 4 次更新
    p2 = pick("*20260920_140834__adaptive_global__superblue18__s*.csv")
    p2 = [p for s in ("s3", "s7", "s11") for p in p2 if p.endswith(f"{s}.csv")]
    fig_shortrun_radar(p2, "fig_corr_shortrun")
    # 页 3：heavy 开局对比（数字来自 LEDGER R3/R11/R17，基线 272.55M）
    arms = [("EXPlace 原始（reg 0.45）", 272.55, 0.0, "gray"),
            ("hier-heavy 0.45", 269.42, -1.15, "mid"),
            ("df-heavy 冻结 0.33", 264.89, -2.81, "df"),
            ("df-heavy warm 0.33", 264.21, -3.06, "df"),
            ("df+hier heavy 0.45", 259.11, -4.93, "green")]
    fig_heavy(None, "fig_corr_heavy", arms)

    c_end = {m: float(c[m][-1]) for m in MASKS}
    w_last = {m: float(w[m][-1]) for m in MASKS}
    first_corr = {}
    for q in p2:
        seed = os.path.basename(q).split("__")[-1].replace(".csv", "")
        with open(q, encoding="utf-8", errors="replace") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("updated") == "1"]
        first_corr[seed] = {m: float(rows[0][f"corr_{m}"]) for m in MASKS}

    spec = dict(THEME)
    spec.update(build_deck(w_last, c_end, first_corr, arms))
    names = []
    for i, pg in enumerate(spec.pop("pages"), start=1):
        name = f"corr/{i:02d}_" + {1: "run", 2: "shortrun", 3: "heavy"}[i] + ".page"
        os.makedirs(os.path.join(DECK, "corr"), exist_ok=True)
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(pg, fh, allow_unicode=True, sort_keys=False, width=200)
        names.append(name)
    spec["pages"] = names
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
    print("wrote", SPEC, len(names), "pages")
    print("page1 run:", os.path.basename(p1), "evals:", len(ep))
    print("weights last:", {k: round(v, 3) for k, v in w_last.items()})
    print("corr end:", {k: round(v, 2) for k, v in c_end.items()})
    print("first-update corr:", {k: {m: round(x, 2) for m, x in v.items()} for k, v in first_corr.items()})


if __name__ == "__main__":
    main()
