#!/usr/bin/env python
"""PPA 三层素材图：PPA 大方框（Power / Performance / Area 三段 + 每段若干维度方块）
   ← OpenROAD 全流程（注明耗时）
   下面是 DREAMPlace / OpenTimer 两个代理方框，箭头指向它们能产出的数据，标注 proxy 与单次耗时。

配色对齐答辩 deck 的浅蓝主题（#F4F9FD 底 / #DEEBF7 色带 / #2E75B6 / #1F4E79），
输出 SVG（PPT 用）+ PNG（预览用）。

用法：
    python script/plot_ppa_figure.py                 # 默认输出到 .local/创新实践/figures/
    python script/plot_ppa_figure.py --out-dir DIR
"""

import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

# 单次耗时（秒/分钟）—— 随设计规模变化，这里给的是我们 sb18/sb1（nangate45）实测量级
T_DREAMPLACE = "≈ 2–5 s / 次"
T_OPENTIMER = "≈ 2–4 s / 次"
T_EVAL = "一次评估 ≈ 5–10 s"
T_OPENROAD = "≈ 20 min – 2 h / 次"

C = {
    "bg": "#F4F9FD", "band": "#DEEBF7", "mid": "#2E75B6", "deep": "#1F4E79",
    "light": "#9DC3E6", "text": "#262626", "gray": "#595959",
    "pwr": "#C0504D", "perf": "#2E75B6", "area": "#4F8A5B",
    "chip": "#F7FBFE",
}
FONT = ["Microsoft YaHei", "DejaVu Sans"]  # 雅黑有粗体；SimHei 没有，会触发 weight 回退

for _f in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf"):
    _p = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", _f)
    if os.path.exists(_p):
        matplotlib.font_manager.fontManager.addfont(_p)
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = FONT
matplotlib.rcParams["axes.unicode_minus"] = False


def rbox(ax, x, y, w, h, fc, ec=None, lw=1.0, r=1.0, ls="-", z=2):
    box = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                         fc=fc, ec=ec if ec else fc, lw=lw, ls=ls, zorder=z)
    ax.add_patch(box)
    return box


def label(ax, x, y, s, size=9, color=None, weight="normal", ha="center", va="center", z=4, **kw):
    ax.text(x, y, s, fontsize=size, color=color or C["text"], fontweight=weight,
            ha=ha, va=va, zorder=z, fontfamily=FONT, linespacing=1.32, **kw)


def arrow(ax, p0, p1, color=None, ls="-", lw=1.6, rad=0.0, z=3):
    a = FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=14,
                        color=color or C["mid"], lw=lw, ls=ls, zorder=z,
                        connectionstyle=f"arc3,rad={rad}",
                        shrinkA=2, shrinkB=2)
    ax.add_patch(a)
    return a


def column(ax, x, w, title, color, items, top=45.0, box_h=3.0, gap=1.0):
    """一列：标题条 + 若干维度方块，返回最下方方块的 (cx, y_bottom)。"""
    rbox(ax, x, top, w, 3.3, color, r=0.8)
    label(ax, x + w / 2, top + 1.65, title, size=11.5, color="#FFFFFF", weight="bold")
    y = top - box_h - gap
    for it in items:
        rbox(ax, x, y, w, box_h, C["chip"], ec=C["light"], lw=0.9, r=0.6)
        label(ax, x + w / 2, y + box_h / 2, it, size=8.2, color=C["text"])
        y -= box_h + gap
    return x + w / 2, y + gap  # 最下方方块的底边 y


def build(out_dir):
    fig = plt.figure(figsize=(12.4, 6.6), dpi=200)
    fig.patch.set_facecolor(C["bg"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 124)
    ax.set_ylim(0, 66)
    ax.set_axis_off()
    ax.set_aspect("equal")

    # ---------------- PPA 大框 ----------------
    PX, PY, PW, PH = 2.0, 21.0, 76.0, 40.0
    rbox(ax, PX, PY, PW, PH, C["bg"], ec=C["deep"], lw=2.2, r=1.6, z=1)

    label(ax, PX + 3.2, PY + PH - 5.2, "PPA", size=21, color=C["deep"], weight="bold",
          ha="left")
    label(ax, PX + 19.0, PY + PH - 3.4,
          "芯片设计质量的三维目标：由 OpenROAD 全流程（RTL → GDSII）产出",
          size=9.2, color=C["gray"], ha="left")
    label(ax, PX + 19.0, PY + PH - 7.2,
          f"综合 · 布局 · CTS · 布线 · 签核　→　GDSII/DEF + 各类 .rpt（WNS/TNS、功耗、面积）"
          f"　{T_OPENROAD}",
          size=9.2, color=C["pwr"], ha="left", weight="bold")

    cols = [
        ("Power 功耗", C["pwr"], 5.0, 22.5,
         ["动态功耗（开关 / 短路）", "静态漏电（亚阈值 / 栅 / 结）",
          "峰值功耗 · 平均功耗", "能效（每操作 / 每任务能量）", "电源完整性（IR drop）"]),
        ("Performance 性能", C["perf"], 29.0, 22.5,
         ["时序余量（WNS / TNS）", "最高工作频率 Fmax", "吞吐 · 带宽 · 延迟（CPI）",
          "PVT 工艺角裕量", "关键路径延迟"]),
        ("Area 面积", C["area"], 53.0, 22.0,
         ["逻辑面积（标准单元）", "存储面积（SRAM / cache）", "IO · 模拟 · 电源管理面积",
          "布线资源 · 拥塞", "die 面积 · 利用率"]),
    ]
    anchors = {}
    for name, color, x, w, items in cols:
        cx, ybot = column(ax, x, w, name, color, items)
        anchors[name.split()[0]] = (cx, ybot)

    # ---------------- 代理方框 ----------------
    dp_x, dp_w = 6.0, 30.0
    ot_x, ot_w = 42.0, 30.0
    BY, BH = 4.0, 10.5
    for x, w, t1, t2, t3 in [
        (dp_x, dp_w, "DREAMPlace", "GPU 全局布局（GP / 解析式）", T_DREAMPLACE),
        (ot_x, ot_w, "OpenTimer", "静态时序分析（STA）", T_OPENTIMER),
    ]:
        rbox(ax, x, BY, w, BH, C["deep"], r=1.2)
        label(ax, x + w / 2, BY + BH - 2.9, t1, size=13, color="#FFFFFF", weight="bold")
        label(ax, x + w / 2, BY + BH - 6.0, t2, size=9.0, color="#DCE9F5")
        label(ax, x + w / 2, BY + 2.1, t3, size=9.4, color="#FFFFFF", weight="bold")

    # ---------------- 代理箭头 ----------------
    # DREAMPlace → Area（HPWL 代理布线/面积侧）
    arrow(ax, (dp_x + dp_w - 4.0, BY + BH), (anchors["Area"][0] - 4.0, anchors["Area"][1] - 0.2),
          color=C["area"], lw=1.8)
    label(ax, 58.0, 17.6, "proxy：GP-HPWL（线长 ≈ 布线 / 面积侧）", size=8.6,
          color=C["area"], weight="bold", ha="left")

    # OpenTimer → Performance（WNS/TNS）
    arrow(ax, (ot_x + 4.0, BY + BH), (anchors["Performance"][0] + 2.0, anchors["Performance"][1] - 0.2),
          color=C["perf"], lw=1.8)
    label(ax, 34.6, 16.0, "proxy：WNS / TNS", size=8.6, color=C["perf"], weight="bold",
          ha="right")

    # Power：没有快速代理 → 灰色虚线 + ✕
    arrow(ax, (dp_x + 6.0, BY + BH), (anchors["Power"][0], anchors["Power"][1] - 0.2),
          color=C["gray"], ls=(0, (3, 2)), lw=1.4)
    label(ax, 12.6, 18.2, "× 无快速代理 → 功耗未建模", size=8.6, color=C["gray"],
          weight="bold", ha="left")

    label(ax, dp_x, BY - 2.2, "训练内评估全链路：" + T_EVAL, size=9.2, color=C["deep"],
          weight="bold", ha="left")

    # ---------------- 右侧说明 ----------------
    RX, RY, RW, RH = 80.0, 27.5, 42.0, 33.5
    rbox(ax, RX, RY, RW, RH, "#FFFFFF", ec=C["mid"], lw=1.4, r=1.2)
    rbox(ax, RX, RY + RH - 4.6, RW, 4.6, C["band"], r=1.0)
    label(ax, RX + RW / 2, RY + RH - 2.3, "为什么训练里只能用代理", size=11.5,
          color=C["deep"], weight="bold")

    lines = [
        f"OpenROAD 全流程 {T_OPENROAD}",
        "训练每 200 轮就要一次反馈 ⇒ 用不起",
        "",
        T_EVAL + "（DREAMPlace + OpenTimer）",
        "",
        "本文结论实际覆盖：",
    ]
    y = RY + RH - 8.0
    for s in lines:
        if s:
            label(ax, RX + 2.4, y, s, size=9.0, color=C["text"] if s != lines[5] else C["deep"],
                  ha="left", weight="bold" if s.startswith(("一次评估", "本文结论")) else "normal")
        y -= 2.7
    for s, color in [("●  Performance：WNS / TNS（已覆盖）", C["perf"]),
                     ("●  Area：仅布线侧 HPWL（部分）", C["area"]),
                     ("●  Power：未建模（无）", C["pwr"])]:
        label(ax, RX + 2.4, y, s, size=9.0, color=color, ha="left", weight="bold")
        y -= 2.7

    # ---------------- 底部注脚 ----------------
    label(ax, RX + 0.4, 8.5,
          "耗时 = 我们在 nangate45（superblue18 / superblue1）上的实测量级，",
          size=8.0, color=C["gray"], ha="left")
    label(ax, RX + 0.4, 5.4,
          "随设计规模与工艺节点变化。", size=8.0, color=C["gray"], ha="left")

    # ---- 自检：文字重叠 / 出界 ----
    fig.canvas.draw()
    ext = []
    for tx in ax.texts:
        bb = tx.get_window_extent(fig.canvas.get_renderer())
        ext.append((tx.get_text()[:22], bb))
    W, H = fig.canvas.get_width_height()
    problems = []
    for i, (s1, b1) in enumerate(ext):
        if b1.x0 < -2 or b1.y0 < -2 or b1.x1 > W + 2 or b1.y1 > H + 2:
            problems.append(f"OUT  {s1}")
        for s2, b2 in ext[i + 1:]:
            ox = min(b1.x1, b2.x1) - max(b1.x0, b2.x0)
            oy = min(b1.y1, b2.y1) - max(b1.y0, b2.y0)
            if ox > 4 and oy > 4:
                area = ox * oy
                if area > 0.25 * min(b1.width * b1.height, b2.width * b2.height):
                    problems.append(f"OVERLAP {s1} <> {s2}")
    print("layout check:", "clean" if not problems else "")
    for s in problems:
        print("  ", s)

    os.makedirs(out_dir, exist_ok=True)
    outs = []
    for ext in ("png", "svg"):
        path = os.path.join(out_dir, f"fig_ppa_layers.{ext}")
        fig.savefig(path, facecolor=C["bg"], dpi=200 if ext == "png" else None)
        outs.append(path)
    plt.close(fig)
    return outs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(".local", "创新实践", "figures"))
    args = ap.parse_args()
    for p in build(args.out_dir):
        print("wrote", p, os.path.getsize(p), "bytes")


if __name__ == "__main__":
    main()
