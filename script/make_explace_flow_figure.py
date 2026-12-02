#!/usr/bin/env python
"""EXPlace 运行流程 + 五张掩码融合示意图（手写 SVG，文字可直接在 Inkscape 里改）。

配色取自答辩 deck（创新实践_v3新主题.pptx）：页底 #F4F9FD、主色 #2E75B6、
深色 #1F4E79、色带 #DEEBF7、浅色 #9DC3E6、语义红 #C00000、语义绿 #2E7D32。

掩码形状按 place_env.py 里各 mask 的**语义**画（示意，不是某个真实实例的数值）：
  reg  —— 与宏尺寸对齐的规则条纹（get_regularity_mask：按 macro 尺寸/网格比对齐）
  hier —— 同簇宏质心附近的高值（get_hierarchy_mask）
  df   —— dataflow 前驱方向的高值（get_dataflow_mask：源点权重更大）
  wire —— 已放宏与待放宏的线长估计（get_wire_mask）
  port —— 端口内侧 pin blocking 矩形与候选框的重叠（get_port_mask）
权重取 config 里的真值：0.45 / 0.20 / 0.15 / 0.15，port 固定 0.05。

用法：
    python script/make_explace_flow_figure.py [--out-dir DIR] [--no-png]
"""

import argparse
import math
import os
import shutil
import subprocess

import numpy as np

FONT = "Microsoft YaHei"
PAL = {
    "page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "band": "#DEEBF7",
    "light": "#9DC3E6", "text": "#262626", "gray": "#595959", "white": "#FFFFFF",
    "red": "#C00000", "green": "#2E7D32",
}
W, H = 1420, 600
CELLS = 14          # 每张掩码示意用 14×14 画
RAMP = ["#FFFFFF", "#EAF2FA", "#DEEBF7", "#C6DDF1", "#9DC3E6",
        "#6FA8D8", "#2E75B6", "#1F4E79"]   # 由浅到深

SVG = []            # 直接拼 SVG 片段（网格瓦片用）


# ---------------------------------------------------------------- 小工具
def ramp(v):
    v = max(0.0, min(1.0, v))
    return RAMP[min(len(RAMP) - 1, int(v * (len(RAMP) - 1) + 0.5))]


def rect(x, y, w, h, fill, stroke=None, sw=1.0, r=0, dash=None, opacity=1.0):
    s = (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" '
         f'fill="{fill}" fill-opacity="{opacity}"')
    if stroke:
        s += f' stroke="{stroke}" stroke-width="{sw}"'
    if dash:
        s += f' stroke-dasharray="{dash}"'
    SVG.append(s + "/>")


def text(x, y, s, size=13, color=None, bold=False, anchor="start"):
    SVG.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
               f'fill="{color or PAL["text"]}" font-weight="{"bold" if bold else "normal"}" '
               f'text-anchor="{anchor}">{s}</text>')


def line(pts, color, sw=2.0, dash=None, arrow=False):
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    s = (f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{sw}" '
         f'stroke-linejoin="round"')
    if dash:
        s += f' stroke-dasharray="{dash}"'
    if arrow:
        s += ' marker-end="url(#ah)"'
    SVG.append(s + "/>")


def box(x, y, w, h, fill, stroke, sw=1.6, r=10, dash=None):
    rect(x, y, w, h, fill, stroke, sw, r, dash)


# ---------------------------------------------------------------- 掩码示意
def gauss(n, cx, cy, sx, sy, amp=1.0):
    yy, xx = np.mgrid[0:n, 0:n]
    return amp * np.exp(-(((xx - cx) ** 2) / (2 * sx ** 2) + ((yy - cy) ** 2) / (2 * sy ** 2)))


def mask_reg(n=CELLS):
    """"规则性"：与宏尺寸对齐的行/列条纹（get_regularity_mask 的语义）。"""
    yy, xx = np.mgrid[0:n, 0:n]
    period = 4.0
    v = 0.5 + 0.5 * np.cos(2 * math.pi * xx / period)
    v = v * (0.6 + 0.4 * np.cos(2 * math.pi * yy / period))
    return v / v.max()


def mask_hier(n=CELLS):
    """层次：同簇宏质心处高（两簇）。"""
    v = gauss(n, n * 0.30, n * 0.32, n * 0.14, n * 0.14) + \
        gauss(n, n * 0.70, n * 0.66, n * 0.16, n * 0.16, 0.75)
    return v / v.max()


def mask_df(n=CELLS):
    """数据流：源点（左上）权重更大，沿 dataflow 方向衰减。"""
    v = gauss(n, n * 0.22, n * 0.24, n * 0.13, n * 0.13, 1.0) + \
        gauss(n, n * 0.55, n * 0.50, n * 0.15, n * 0.15, 0.7) + \
        gauss(n, n * 0.78, n * 0.76, n * 0.14, n * 0.14, 0.45)
    return v / v.max()


def mask_wire(n=CELLS):
    """线长：靠近已放宏处 HPWL 增量小 → 亮（代价低）。"""
    v = gauss(n, n * 0.35, n * 0.40, n * 0.16, n * 0.16) + \
        gauss(n, n * 0.62, n * 0.28, n * 0.14, n * 0.14, 0.8)
    v = 0.15 + v
    return v / v.max()


def mask_port(n=CELLS):
    """端口：四条边上的 pin blocking 走廊（内侧窄带），中间几乎为 0。"""
    yy, xx = np.mgrid[0:n, 0:n]
    band = np.zeros((n, n))
    for cx, cy in [(0, 0), (0, n - 1), (n - 1, 0), (n - 1, n - 1)]:
        band += gauss(n, cx, cy, n * 0.16, n * 0.16)
    band += gauss(n, n * 0.5, 0, n * 0.22, n * 0.06)          # 顶部端口
    band += gauss(n, 0, n * 0.5, n * 0.06, n * 0.22)          # 左侧端口
    band /= band.max()
    return 1.0 - band            # 亮 = 远离端口走廊（代价低）


def tile(x, y, size, mat, highlight=None):
    """把 n×n 矩阵画成一格一格的示意掩码。"""
    n = mat.shape[0]
    c = size / n
    rect(x - 1, y - 1, size + 2, size + 2, "#FFFFFF", PAL["light"], 1.2, 3)
    for i in range(n):
        for j in range(n):
            rect(x + j * c, y + i * c, c + 0.4, c + 0.4, ramp(mat[i, j]))
    if highlight:
        rect(x + highlight[0] * c, y + highlight[1] * c, c, c, "none", PAL["red"], 2.0, 1)


# ---------------------------------------------------------------- 版面
def build():
    """只介绍 EXPlace 本身的运行流程：没有我们加的外层权重学习。"""
    SVG.clear()
    SVG.append('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" '
               'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
               f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{PAL["mid"]}"/></marker></defs>')

    text(40, 32, "一个 episode = 放完全部宏；多个 episode 攒满 buffer 才更新一次网络，"
                 "四个权重全程不变。", 12.5, PAL["gray"])
    text(40, 58, "EXPlace 流程", 15.5, PAL["deep"], True)

    # ---------- 流程 ----------
    steps = [
        ("① 输入", "DEF + Verilog", "宏尺寸 · 网表 · dataflow · 端口"),
        ("② 预处理", "定宏顺序 + 网格化", "画布离散成 224×224，逐宏放置"),
        ("③ 算掩码", "5 张 grid×grid", "reg/hier/df/wire/port，每宏重算"),
        ("④ 融合", "cost = Σ wᵢ·mᵢ", "五个专家按权重相加成一张图"),
        ("⑤ 采样位置", "CNN 双分支（PPO）", "局部 1×1 conv ＋ 全局 ResNet18"),
        ("⑥ 放置并循环", "固定该宏 → 下一个", "放完所有宏 = 1 个 episode"),
    ]
    bw, bh, gap, y0 = 200, 104, 24, 72
    for i, (t1, t2, t3) in enumerate(steps):
        x = 40 + i * (bw + gap)
        box(x, y0, bw, bh, PAL["white"], PAL["mid"], 1.8, 10)
        rect(x, y0, bw, 5, PAL["mid"], None, 0, 3)
        text(x + 16, y0 + 32, t1, 14.5, PAL["deep"], True)
        text(x + 16, y0 + 56, t2, 11.5, PAL["text"])
        text(x + 16, y0 + 80, t3, 10, PAL["gray"])
        if i < len(steps) - 1:
            line([(x + bw + 3, y0 + bh / 2), (x + bw + gap - 4, y0 + bh / 2)],
                 PAL["mid"], 2.0, arrow=True)

    # ---------- 两层循环（episode / 多 episode）----------
    x6 = 40 + 5 * (bw + gap) + bw / 2
    x3 = 40 + 2 * (bw + gap) + bw / 2
    x1 = 40 + bw / 2
    ybot = y0 + bh
    line([(x6, ybot), (x6, ybot + 34)], PAL["light"], 1.8)
    line([(x6, ybot + 16), (x3, ybot + 16)], PAL["mid"], 1.8, arrow=True)
    line([(x3, ybot + 16), (x3, ybot + 2)], PAL["mid"], 1.8, arrow=True)
    text(x6 + 12, ybot + 32, "同一 episode 内：下一个宏", 10.5, PAL["gray"])
    line([(x6, ybot + 34), (x6, ybot + 58), (x1, ybot + 58), (x1, ybot + 2)],
         PAL["mid"], 2.4, arrow=True)
    text(x1 + 12, ybot + 54, "episode 结束 → 下一个 episode（多个 episode 攒满 buffer 后才做一次 PPO 更新）",
         10.5, PAL["deep"], True)

    # ---------- 掩码 ----------
    y2 = ybot + 86
    text(40, y2, "五张掩码 → 一张 cost 图", 15.5, PAL["deep"], True)
    text(300, y2, "示意；亮 = 代价更低（更愿意放）", 11, PAL["gray"])
    masks = [
        ("reg", "规整性", mask_reg(), "0.45", False),
        ("hier", "层次", mask_hier(), "0.20", False),
        ("df", "数据流", mask_df(), "0.15", False),
        ("wire", "线长", mask_wire(), "0.15", False),
        ("port", "端口走廊", mask_port(), "0.05", True),
    ]
    ty = y2 + 16
    tsize = 128
    xs = [40, 266, 492, 718, 944]
    for (name, cn, mat, wgt, fixed), x in zip(masks, xs):
        tile(x, ty, tsize, mat)
        if fixed:
            box(x, ty, tsize, tsize, "none", PAL["red"], 1.8, 3, dash="6 4")
        text(x, ty + tsize + 22, f"{name} · {cn}", 13, PAL["deep"], True)
        text(x, ty + tsize + 40, f"w = {wgt}" + ("（固定）" if fixed else ""), 11.5,
             PAL["red"] if fixed else PAL["mid"], True)
        if not fixed:
            cx = x + tsize + 20
            mid = ty + tsize / 2
            text(cx, mid - 8, "×", 15, PAL["mid"], True)
            text(cx + 13, mid - 8, wgt, 11, PAL["mid"], True)
            text(cx + 3, mid + 20, "+", 16, PAL["gray"], True)

    stacked = (0.45 * mask_reg() + 0.20 * mask_hier() + 0.15 * mask_df()
               + 0.15 * mask_wire() + 0.05 * mask_port())
    stacked /= stacked.max()
    fx = 1172
    text(fx - 34, ty + tsize / 2 + 6, "=", 20, PAL["deep"], True)
    tile(fx, ty, tsize, stacked)
    text(fx, ty + tsize + 22, "cost 图", 13, PAL["deep"], True)
    text(fx, ty + tsize + 40, "→ 策略在此图上采样", 10.5, PAL["mid"], True)

    # ---------- 两条节奏带（都是 EXPlace 自己的做法）----------
    yb = ty + tsize + 62
    box(40, yb, 1340, 38, PAL["band"], PAL["mid"], 1.2, 8)
    text(56, yb + 24, "训练：buffer 攒满 → PPO 更新（clip 0.2 · 蒙特卡洛回报 · 无 GAE · 无 entropy）",
         11.5, PAL["deep"], True)
    box(40, yb + 46, 1340, 38, "#FFFFFF", PAL["mid"], 1.2, 8, dash="6 4")
    text(56, yb + 70, "评估：每 100 个 episode（evaluation_interval）→ DREAMPlace + OpenTimer "
                      "→ 记录最优 GP-HPWL / TNS，保存对应模型与布局", 11.5, PAL["mid"], True)

    text(40, H - 22, "掩码形态按 place_env.py 各 get_*_mask 的语义绘制（示意，非真实实例数值）。",
         10, PAL["gray"])


def to_svg(path):
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}">\n'
            f'<rect width="{W}" height="{H}" fill="{PAL["page"]}"/>\n')
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(head + "\n".join(SVG) + "\n</svg>\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(".local", "创新实践", "figures"))
    ap.add_argument("--no-png", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    build()
    svg = to_svg(os.path.join(args.out_dir, "fig_explace_flow.svg"))
    print("wrote", svg, os.path.getsize(svg))
    if args.no_png:
        return
    ink = shutil.which("inkscape") or r"C:/Program Files/Inkscape/bin/inkscape.com"
    png = os.path.abspath(os.path.join(args.out_dir, "fig_explace_flow.png"))
    if os.path.exists(png):
        os.remove(png)
    r = subprocess.run([ink, os.path.abspath(svg), "--export-type=png",
                        f"--export-filename={png}", "--export-dpi=200"],
                       capture_output=True, text=True)
    print("png:", os.path.exists(png) and os.path.getsize(png),
          (r.stderr or "")[-160:] or "")


if __name__ == "__main__":
    main()
