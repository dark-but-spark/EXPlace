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
W, H = 1420, 800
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
    SVG.clear()
    SVG.append('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" '
               'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
               f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{PAL["mid"]}"/></marker></defs>')

    # 标题
    text(40, 52, "EXPlace 的运行流程：五个掩码，四个可学 + 一个固定", 26, PAL["deep"], True)
    text(40, 76, "每个待放宏在 224×224 网格的每个候选位置上算五张掩码，加权成代价，"
                 "再由策略网络采样位置。", 13, PAL["gray"])

    # ---------- 流程条 ----------
    steps = [
        ("① 输入", "DEF + Verilog", "宏尺寸、网表、dataflow 图、端口位置"),
        ("② 预处理", "定宏顺序 + 网格化", "画布离散成 224×224，宏按序逐个放置"),
        ("③ 算掩码", "5 张 grid×grid", "reg / hier / df / wire / port，每宏重算"),
        ("④ 融合", "cost(x, y) = Σ wᵢ·mᵢ", "五个专家按权重相加成一张代价图"),
        ("⑤ 采样位置", "CNN 双分支策略", "局部 1×1 conv ＋ 全局 ResNet18 + deconv"),
        ("⑥ 放置并循环", "固定该宏，下一个", "放完所有宏 = 一个 episode"),
    ]
    bw, bh, gap, y0 = 200, 96, 24, 104
    for i, (t1, t2, t3) in enumerate(steps):
        x = 40 + i * (bw + gap)
        box(x, y0, bw, bh, PAL["white"], PAL["mid"], 1.8, 10)
        rect(x, y0, bw, 5, PAL["mid"], None, 0, 3)
        text(x + 14, y0 + 30, t1, 14, PAL["deep"], True)
        text(x + 14, y0 + 52, t2, 11.5, PAL["text"])
        text(x + 14, y0 + 74, t3, 10, PAL["gray"])
        if i < len(steps) - 1:
            line([(x + bw + 3, y0 + bh / 2), (x + bw + gap - 4, y0 + bh / 2)],
                 PAL["mid"], 2.0, arrow=True)
    # 循环箭头：⑥ → ③
    line([(40 + 5 * (bw + gap) + bw / 2, y0 + bh + 2),
          (40 + 5 * (bw + gap) + bw / 2, y0 + bh + 16),
          (40 + 2 * (bw + gap) + bw / 2, y0 + bh + 16),
          (40 + 2 * (bw + gap) + bw / 2, y0 + bh + 3)],
         PAL["light"], 1.8, arrow=True)
    text(40 + 2 * (bw + gap) + bw / 2 + 10, y0 + bh + 14,
         "对每个待放宏重复", 10, PAL["gray"])

    # 评估虚线
    y1 = y0 + bh + 34
    box(40, y1, 1340, 44, PAL["band"], PAL["mid"], 1.2, 8, dash="6 4")
    text(56, y1 + 28, "每 200 个 episode 触发一次物理评估：", 12, PAL["deep"], True)
    text(268, y1 + 28, "DREAMPlace（布局，≈2–5 s）＋ OpenTimer（STA，≈2–4 s）"
                       "→ GP-HPWL / WNS / TNS　—— 只用于外层权重标定，不进策略奖励",
         12, PAL["text"])

    # ---------- 掩码行 ----------
    y2 = y1 + 84
    text(40, y2, "五张掩码的语义（示意；weight 取自 config 的 trade_off_coeff）",
         16, PAL["deep"], True)
    text(700, y2, "亮 = 该位置代价更低（更愿意放）；暗 = 代价更高",
         11.5, PAL["gray"])
    masks = [
        ("reg", "规整性", mask_reg(), "0.45", "可学", PAL["mid"], False),
        ("hier", "层次", mask_hier(), "0.20", "可学", PAL["mid"], False),
        ("df", "数据流", mask_df(), "0.15", "可学", PAL["mid"], False),
        ("wire", "线长", mask_wire(), "0.15", "可学", PAL["mid"], False),
        ("port", "端口走廊", mask_port(), "0.05", "固定", PAL["red"], True),
    ]
    ty = y2 + 20
    tsize = 132
    xs = [40, 268, 496, 724, 952]
    for (name, cn, mat, wgt, tag, col, fixed), x in zip(masks, xs):
        tile(x, ty, tsize, mat)
        box(x, ty, tsize, tsize, "none", col if fixed else PAL["light"],
            1.6 if fixed else 0, 3, dash="6 4" if fixed else None)
        text(x, ty + tsize + 24, f"{name} · {cn}", 13.5, PAL["deep"], True)
        text(x, ty + tsize + 43, f"weight = {wgt}", 12, col, True)
        text(x, ty + tsize + 61, "固定，不参与学习" if fixed else "由外层学习器更新",
             10, PAL["gray"])

        # 掩码 → 融合
        if name != "port":
            cx = x + tsize + 22
            text(cx, ty + tsize / 2 + 6, "×", 17, PAL["mid"], True)
            text(cx + 14, ty + tsize / 2 + 6, wgt, 11.5, PAL["mid"], True)
            text(cx + 4, ty + tsize / 2 + 30, "+", 17, PAL["gray"], True)

    # 融合结果
    stacked = (0.45 * mask_reg() + 0.20 * mask_hier() + 0.15 * mask_df()
               + 0.15 * mask_wire() + 0.05 * mask_port())
    stacked = stacked / stacked.max()
    fx = 1180
    text(fx - 46, ty + tsize / 2 - 8, "=", 22, PAL["deep"], True)
    tile(fx, ty, tsize, stacked)
    box(fx, ty, tsize, tsize, "none", PAL["deep"], 2.0, 3)
    text(fx, ty + tsize + 24, "cost 图", 13.5, PAL["deep"], True)
    text(fx, ty + tsize + 43, "0.45·reg + 0.20·hier + 0.15·df", 10, PAL["gray"])
    text(fx, ty + tsize + 57, "+ 0.15·wire + 0.05·port", 10, PAL["gray"])
    text(fx + tsize / 2, ty + tsize + 78, "→ 策略在此图上采样位置", 10.5, PAL["mid"],
         True, "middle")

    # ---------- 公式 + 权重表 ----------
    y3 = ty + tsize + 108
    box(40, y3, 600, 168, PAL["white"], PAL["mid"], 1.6, 10)
    text(58, y3 + 30, "奖励怎么合成", 14.5, PAL["deep"], True)
    text(58, y3 + 56, "cost(x, y) = Σ_mask  w_mask · m_mask(x, y)", 12.5, PAL["text"])
    text(58, y3 + 80, "reward_t = − cost(x_t, y_t)", 12.5, PAL["text"])
    text(58, y3 + 106, "global 粒度：只有 episode 结束时把 −cost 交给 PPO；", 11, PAL["gray"])
    text(58, y3 + 124, "step 粒度：每个宏放完就给（原 EXPlace 的做法）。", 11, PAL["gray"])
    text(58, y3 + 148, "代价用掩码原始单位，不被权重反乘（避免循环论证）。", 11, PAL["gray"])

    # 权重表
    tx, tw = 664, 716
    box(tx, y3, tw, 168, PAL["white"], PAL["mid"], 1.6, 10)
    text(tx + 16, y3 + 28, "config 里的权重（trade_off_coeff，最后一项 port 固定）",
         12.5, PAL["deep"], True)
    cols = ["开局", "reg", "hier", "df", "wire", "port", "合计"]
    rows = [["EXPlace 原文（reg-heavy）", ".45", ".20", ".15", ".15", ".05", "1.00"],
            ["uniform（我们的科学对照）", ".2375", ".2375", ".2375", ".2375", ".05", "1.00"],
            ["warm 起点 df=.50", ".10", ".20", ".50", ".15", ".05", "1.00"]]
    cw = [208, 74, 74, 74, 74, 74, 66]
    x = tx + 16
    ry = y3 + 48
    for c, w in zip(cols, cw):
        text(x + 4, ry, c, 11, PAL["gray"], True)
        x += w
    for k, row in enumerate(rows):
        ry += 30
        x = tx + 16
        for i, (cellv, w) in enumerate(zip(row, cw)):
            hl = (i == 5)   # port 列高亮
            text(x + 4, ry, cellv, 11.5, PAL["red"] if hl else PAL["text"],
                 hl or i == 0)
            x += w
    text(tx + 16, y3 + 152, "port 恒为 0.05：可学预算 = 0.95，四个专家平分/竞争这 0.95。",
         10.5, PAL["gray"])

    # 底部注脚
    text(40, H - 18, "掩码形态按 place_env.py 各 get_*_mask 的语义绘制（非真实实例数值）；"
                     "grid = 224（config），图中为示意用 14×14。", 10, PAL["gray"])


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
