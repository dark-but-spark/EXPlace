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
import json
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


# ---------------------------------------------------------------- 图 1（与 11-27 报告同源）
REPORT_JSON = os.path.join(ROOT, ".local", "archive", "reports_2026-11-27", "fig_numbers.json")


EP15000 = os.path.join(ROOT, ".local", "archive", "ep15000")


def load_ep15000_all():
    """从服务器取回的 reward_weights.csv（.local/archive/ep15000/*.csv），按 seed 组织。"""
    out = {}
    for f in sorted(glob.glob(os.path.join(EP15000, "*.csv"))):
        seed = os.path.basename(f).replace(".csv", "").split("__")[-1]
        ep, w, c = [], {m: [] for m in MASKS}, {m: [] for m in MASKS}
        with open(f, encoding="utf-8", errors="replace") as fh:
            for r in csv.DictReader(fh):
                if not r.get("episode"):
                    continue
                ep.append(float(r["episode"]))
                for m in MASKS:
                    w[m].append(float(r[f"weight_{m}"]) if r.get(f"weight_{m}") else np.nan)
                    c[m].append(float(r[f"corr_{m}"]) if r.get(f"corr_{m}") else np.nan)
        out[seed] = (np.array(ep), {m: np.array(v) for m, v in w.items()},
                     {m: np.array(v) for m, v in c.items()})
    return out


def fig_run_anchors(outbase):
    """左：15000 轮长跑里 df / reg 的完整轨迹（3 个 seed）；
    右：各臂终点 df 权重（来自 11-27 报告的 fig_numbers.json）。"""
    j = json.load(open(REPORT_JSON, encoding="utf-8"))
    f2, f5 = j["f2"], j["f5.weights"]
    runs = load_ep15000_all()

    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.0), dpi=200,
                             gridspec_kw={"width_ratios": [1.25, 1]})
    fig.patch.set_facecolor(C["page"])

    ax = axes[0]
    if runs:
        n = max(len(v[0]) for v in runs.values())
        style_ax(ax, f"长跑完整轨迹（{len(runs)} 个 seed，{n} 次评估）")
        shades = {"s3": C["deep"], "s7": C["mid"], "s11": C["light"]}
        for seed, (ep, w, c) in runs.items():
            col = shades.get(seed, C["gray"])
            ax.plot(ep, w["df"], lw=1.9, color=col, marker="o", ms=2.4,
                    label=f"df · {seed}")
            ax.plot(ep, w["reg"], lw=1.5, ls="--", color=col, alpha=0.75,
                    label=f"reg · {seed}")
        ax.axhline(0.15, color=C["gray"], ls=":", lw=1.1)
        ax.text(0, 0.163, "EXPlace 原始 df=0.15 / reg=0.45", fontsize=8.5, color=C["gray"])
        ax.set_xlabel("episode", fontsize=10, color=C["gray"])
        ax.set_ylabel("权重", fontsize=10, color=C["gray"])
        ax.legend(fontsize=8, frameon=False, ncol=2, loc="upper left")
    else:
        style_ax(ax, "长跑（15000 轮 / 76 次评估）：df 权重一路加码（仅 4 个锚点）")
        ep = [0, 2000, 6000, 15000]
        val = [f2["df_start"], f2["df_at_2000"], f2["df_at_6000"], f2["df_end"]]
        ax.plot(ep, val, marker="o", ms=7, lw=2.4, color=C["df"])
        for x, y in zip(ep, val):
            ax.annotate(f"{y:.3f}", (x, y), textcoords="offset points", xytext=(0, 9),
                        ha="center", fontsize=9.5, color=C["text"], weight="bold")
        ax.axhline(0.15, color=C["gray"], ls=":", lw=1.2)
        ax.set_ylim(0.10, 0.70)
        ax.set_xlabel("episode", fontsize=10, color=C["gray"])
        ax.set_ylabel("df 权重", fontsize=10, color=C["gray"])

    ax = axes[1]
    style_ax(ax, "各臂的终点 df 权重（同一份报告）")
    order = ["baseline", "adaptive_orig", "hier_heavy", "uniform",
             "df33_warm", "df40_warm", "df50_warm", "dfhier"]
    order = [a for a in order if a in f5]
    ys = np.arange(len(order))[::-1]
    vals = [f5[a]["df"] for a in order]
    cols = [C["gray"] if a == "baseline" else (C["df"] if a.startswith("df") or a == "uniform"
                                               else C["mid"]) for a in order]
    ax.barh(ys, vals, 0.6, color=cols, alpha=0.9)
    for y, v in zip(ys, vals):
        ax.text(v + 0.008, y, f"{v:.2f}", va="center", fontsize=9, color=C["text"], weight="bold")
    ax.set_yticks(ys)
    ax.set_yticklabels(order, fontsize=9.5)
    ax.set_xlim(0, 0.62)
    ax.set_xlabel("终点 df 权重", fontsize=10, color=C["gray"])

    fig.tight_layout()
    out = os.path.join(FIG, outbase)
    fig.savefig(out + ".svg", facecolor=C["page"])
    fig.savefig(out + ".png", facecolor=C["page"], dpi=200)
    plt.close(fig)
    return f2, f5, runs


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


def build_deck(arms):
    pages = []
    f2, f5, runs = fig_run_anchors("fig_corr_run")
    ao, un = f5["adaptive_orig"], f5["uniform"]
    if runs:
        df_end = " / ".join(f"{v[1]['df'][-1]:.2f}" for _, v in sorted(runs.items()))
        reg_end = " / ".join(f"{v[1]['reg'][-1]:.2f}" for _, v in sorted(runs.items()))
        cdf = " / ".join(f"{v[2]['df'][-1]:+.2f}" for _, v in sorted(runs.items()))
        creg = " / ".join(f"{v[2]['reg'][-1]:+.2f}" for _, v in sorted(runs.items()))
        n_ev = max(len(v[0]) for v in runs.values())
        notes = [
            f"<strong>三个 seed 同向</strong>：df {runs[sorted(runs)[0]][1]['df'][0]:.2f} → "
            f"{df_end}；reg 0.19 → {reg_end}（全部 seed 都往上推 df、往下压 reg）。",
            f"<strong>权重与相关同向</strong>：末次 corr_df = {cdf}（全正），"
            f"corr_reg = {creg}（全负）⇒ 不是某次排序巧合。",
            f"<strong>偏向哪一侧</strong>：终点 df —— adaptive_orig {ao['df']:.2f}、"
            f"uniform 自发漂到 {un['df']:.2f}；对照 EXPlace 原始 reg=0.45 / df=0.15。",
        ]
        band = [rect("srcbg", [40, 396, 890, 30], "$xlight"),
                rect("srcbar", [40, 396, 5, 30], "$mid"),
                txt("src", [56, 402, 870, 22],
                    f"数据：20261123_ep15000 的 reward_weights.csv（3 个 seed，各 {n_ev} 次评估）；"
                    "右图终点权重取自 11-27 报告的 fig_numbers.json", 10, "$primary")]
    else:
        notes = ["（未取回完整序列，仅 4 个锚点）"]
        band = [rect("srcbg", [40, 396, 890, 30], "#FDF3F2"),
                rect("srcbar", [40, 396, 5, 30], "$red"),
                txt("src", [56, 402, 870, 22],
                    "数据局限：本地只有 4 个锚点；逐次序列在服务器的 reward_weights.csv", 10, "$red")]
    pages.append(page([
        rect("figbg", [30, 96, 900, 300], "#FFFFFF"),
        img("fig", [34, 100, 892, 292], "fig_corr_run.png")] + band,
        1, "一次长跑：权重确实往 df 上加码，三个 seed 同向",
        "df-heavy 0.33 起点 / 15000 轮；实线 = df，虚线 = reg，颜色 = seed",
        notes))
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

    first_corr = {}
    for q in p2:
        seed = os.path.basename(q).split("__")[-1].replace(".csv", "")
        with open(q, encoding="utf-8", errors="replace") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("updated") == "1"]
        first_corr[seed] = {m: float(rows[0][f"corr_{m}"]) for m in MASKS}

    spec = dict(THEME)
    spec.update(build_deck(arms))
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


if __name__ == "__main__":
    main()
