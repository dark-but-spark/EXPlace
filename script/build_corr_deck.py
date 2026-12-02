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


# ---------------------------------------------------------------- 图 2（按电路，雷达，0 在一半）
BATCH = "global_multidesign_adaptive_fixed_20261012_095649"


def circuit_first_corr(batch=BATCH, n_updates=3):
    """同一批次、同一 seed 集合下，各电路前 n 次更新的相关系数（seed 取平均）。"""
    from collections import defaultdict
    per = defaultdict(lambda: defaultdict(list))
    for f in sorted(glob.glob(os.path.join(RAW, f"rw__{batch}__adaptive_global__*__*.csv"))):
        parts = os.path.basename(f).replace(".csv", "").split("__")
        bench = parts[3]
        with open(f, encoding="utf-8", errors="replace") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("updated") == "1"]
        for m in MASKS:
            vals = [float(r[f"corr_{m}"]) for r in rows[:1]]      # 第一次更新
            if vals:
                per[bench][m].extend(vals)
    out = {b: {m: float(np.mean(v)) for m, v in d.items()} for b, d in per.items()}
    return out


def fig_circuit_seed_radars(batch=BATCH, outbase="fig_corr_shortrun", vmax=1.0):
    """每个电路一张雷达；同一张里每条线 = 一个 seed（第一次更新的相关系数）。"""
    from collections import defaultdict
    per = defaultdict(dict)
    for f in sorted(glob.glob(os.path.join(RAW, f"rw__{batch}__adaptive_global__*__*.csv"))):
        parts = os.path.basename(f).replace(".csv", "").split("__")
        bench, seed = parts[3], parts[4]
        with open(f, encoding="utf-8", errors="replace") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("updated") == "1"]
        if not rows:
            continue
        per[bench][seed] = [float(rows[0][f"corr_{m}"]) for m in MASKS]

    benches = sorted(per)
    seed_colors = [C["mid"], C["df"], C["wire"], C["reg"]]
    angles = np.linspace(0, 2 * np.pi, len(MASKS), endpoint=False).tolist()
    angles_c = angles + angles[:1]

    fig = plt.figure(figsize=(3.15 * len(benches), 3.5), dpi=200)
    fig.patch.set_facecolor(C["page"])
    for i, b in enumerate(benches):
        ax = fig.add_subplot(1, len(benches), i + 1, polar=True)
        ax.set_facecolor("white")
        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)
        ax.set_ylim(-vmax, vmax)                     # ← 0 在半径一半
        ax.set_xticks(angles)
        ax.set_xticklabels(MASKS, fontsize=10.5, color=C["deep"], weight="bold")
        ax.set_yticks([-vmax, 0, vmax])
        ax.set_yticklabels(["-1", "0", "+1"], fontsize=7.5, color=C["gray"])
        ax.grid(color="#E3EEF7", lw=0.7)
        ax.spines["polar"].set_color(C["light"])
        ax.plot(np.linspace(0, 2 * np.pi, 240), np.zeros(240), lw=1.8, ls=(0, (5, 3)),
                color=C["gray"], zorder=3)
        for k, (seed, vals) in enumerate(sorted(per[b].items())):
            ax.plot(angles_c, vals + [vals[0]], lw=1.8, marker="o", ms=4,
                    color=seed_colors[k % len(seed_colors)], label=seed)
        ax.set_title(b, fontsize=12, color=C["deep"], pad=16)
    handles, labels = fig.axes[0].get_legend_handles_labels()
    handles.append(plt.Line2D([], [], color=C["gray"], ls=(0, (5, 3)), lw=1.8))
    labels.append("0 环（半径一半）")
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), frameon=False,
               fontsize=9.5)
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    out = os.path.join(FIG, outbase)
    fig.savefig(out + ".svg", facecolor=C["page"])
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    plt.close(fig)
    return per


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
    per = fig_circuit_seed_radars()
    sb18 = per.get("superblue18", {})
    sb4 = per.get("superblue4", {})
    sb1 = per.get("superblue1", {})
    df18 = "/".join(f"{v[2]:+.1f}" for _, v in sorted(sb18.items()))
    df4 = "/".join(f"{v[2]:+.1f}" for _, v in sorted(sb4.items()))
    reg1 = "/".join(f"{v[0]:+.1f}" for _, v in sorted(sb1.items()))
    pages.append(page([
        rect("figbg", [30, 96, 900, 300], "#FFFFFF"),
        img("fig", [34, 100, 892, 292], "fig_corr_shortrun.png"),
        rect("limbg", [40, 396, 890, 30], "#FDF3F2"),
        rect("limbar", [40, 396, 5, 30], "$red"),
        txt("lim", [56, 402, 870, 22],
            "数据局限：只有 reg-heavy 起点的 3 个 seed；df-heavy / uniform 的原始相关序列尚未归档"
            "（本地 110 份原始 CSV 里 dfheavy 命中 0）；n=4 时 Spearman 只有 ±0.2 档", 10, "$red")],
        2, "换电路：每个电路一张雷达，同一张里是不同 seed",
        "第一次更新的相关系数；0 环 = 半径一半（向外正、向内负）",
        [f"<strong>电路属性</strong>：sb18 的 df 三个 seed 全为负（{df18}），"
         f"sb4 全为正（{df4}）⇒ 方向随电路翻，不是 seed 噪声。",
         f"<strong>seed 也不稳</strong>：同一电路内 sb1 的 reg 从 {reg1} 都有正有负，"
         "单次短跑无法定方向。",
         "<strong>下一步</strong>：换 uniform 起点（去先验偏向）+ eval=50 密集短测，"
         "3 电路 × 1 seed = 3 张卡。"]))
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
