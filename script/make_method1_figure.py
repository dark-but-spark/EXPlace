#!/usr/bin/env python
"""方法 1 的数据路径图：在 EXPlace 流程图基础上标出我们的两处改动。

改动只有两处（不含后面才引入的系数退火等）：
  ① 奖励口径 step → global：每一步不再给奖励，episode 结束才给一次 −Σw·c；
  ② 外层自适应：把"评估只用来取 best"改成"评估 → Spearman 秩相关 → 4 个权重 → 回到融合"。
port 仍固定 0.05，不参与学习。

配色沿用 deck：蓝 #2E75B6 = EXPlace 原有；绿 #2E7D32 虚线 = 我们新增/改动。

用法： python script/make_method1_figure.py [--out-dir DIR] [--no-png]
"""

import argparse
import os
import shutil
import subprocess

FONT = "Microsoft YaHei"
PAL = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "band": "#DEEBF7",
       "light": "#9DC3E6", "text": "#262626", "gray": "#595959", "white": "#FFFFFF",
       "red": "#C00000", "green": "#2E7D32"}
W, H = 1420, 480
S = []


def rect(x, y, w, h, fill, stroke=None, sw=1.0, r=0, dash=None):
    s = (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" '
         f'fill="{fill}"')
    if stroke:
        s += f' stroke="{stroke}" stroke-width="{sw}"'
    if dash:
        s += f' stroke-dasharray="{dash}"'
    S.append(s + "/>")


def text(x, y, s, size=13, color=None, bold=False, anchor="start", mono=False):
    fam = "Consolas, monospace" if mono else FONT
    S.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" '
             f'fill="{color or PAL["text"]}" font-weight="{"bold" if bold else "normal"}" '
             f'text-anchor="{anchor}">{s}</text>')


def arrow(pts, color, sw=2.0, dash=None):
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    s = (f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{sw}" '
         f'stroke-linejoin="round" marker-end="url(#ah-{color[1:]})"')
    if dash:
        s += f' stroke-dasharray="{dash}"'
    S.append(s + "/>")


def build():
    """左：改动后的流程；右：外层自适应（自下而上，最后横向接回融合）。"""
    S.clear()
    for c in (PAL["mid"], PAL["green"], PAL["gray"]):
        S.append(f'<defs><marker id="ah-{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" '
                 f'markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
                 f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{c}"/></marker></defs>')

    px, pw, ph, gap, y0 = 40, 200, 84, 16, 100

    # ---------- 左：4 步 ----------
    text(40, 40, "改动后的流程", 15.5, PAL["deep"], True)
    steps = [
        ("① 输入 + 预处理", "DEF/Verilog → 224×224 网格", "定宏顺序"),
        ("② 算掩码", "每宏 5 张：reg/hier/df/wire/port", "与 EXPlace 相同"),
        ("③ 融合", "cost = Σ wᵢ·mᵢ", "w 来自外层（改动）"),
        ("④ 采样 + 放置", "PPO 策略选格子 → 下一个宏", "与 EXPlace 相同"),
    ]
    for i, (t1, t2, t3) in enumerate(steps):
        x = px + i * (pw + gap)
        new_box = (i == 2)
        rect(x, y0, pw, ph, PAL["white"], PAL["green"] if new_box else PAL["mid"],
             2.2 if new_box else 1.8, 10, "6 4" if new_box else None)
        rect(x, y0, pw, 5, PAL["green"] if new_box else PAL["mid"], None, 0, 3)
        text(x + 14, y0 + 30, t1, 13.5, PAL["deep"], True)
        text(x + 14, y0 + 52, t2, 10.5, PAL["text"])
        text(x + 14, y0 + 72, t3, 9.5, PAL["green"] if new_box else PAL["gray"])
        if i < 3:
            arrow([(x + pw + 3, y0 + ph / 2), (x + pw + gap - 3, y0 + ph / 2)], PAL["mid"], 1.8)

    # ---------- 右：外层自适应，自下而上（① 评估在最下面）----------
    text(940, 40, "外层自适应（新增）", 15.5, PAL["green"], True)
    ox, ow, oh = 940, 440, 74
    outer = [  # 自下而上
        ("① 每 200 episode 评估", "DREAMPlace + OpenTimer ≈ 5–10 s"),
        ("② PPA 指标", "GP-HPWL / TNS / WNS → 秩归一化 penalty"),
        ("③ Spearman 秩相关", "掩码累计代价 vs penalty（代理梯度）"),
        ("④ softmax(T) → 混先验 → EMA", "输出 4 个 w（port 固定 0.05）"),
    ]
    ys = [375, 285, 195, 105]          # ①..④ 的 y（① 最下）
    for (t1, t2), y in zip(outer, ys):
        rect(ox, y, ow, oh, "#FFFFFF", PAL["green"], 1.8, 10, "6 4")
        text(ox + 14, y + 30, t1, 13, PAL["green"], True)
        text(ox + 14, y + 53, t2, 10.5, PAL["text"])
    for i in range(3):                  # 向上的箭头
        y_from = ys[i]
        y_to = ys[i + 1] + oh
        arrow([(ox + ow / 2, y_from - 2), (ox + ow / 2, y_to + 3)], PAL["green"], 2.0, "6 3")

    # ④ 的输出：横向接回 ③ 融合的右边缘
    arrow([(ox - 2, ys[3] + oh / 2), (px + 3 * (pw + gap) + pw + 3, ys[3] + oh / 2)],
          PAL["green"], 2.4)
    text(ox - 14, ys[3] + oh / 2 - 10, "4 个 w 回填", 10, PAL["green"], True, "end")

    # ---------- 内层：两条独立的回路 ----------
    x1 = px + pw / 2                          # 140：① 中心
    x2 = px + (pw + gap) + pw / 2             # 356：② 中心
    x4 = px + 3 * (pw + gap) + pw / 2         # 788：④ 中心

    # ① 同一 episode 内：④ → ②（下一个宏）
    arrow([(x4, y0 + ph + 2), (x4, 208), (x2, 208), (x2, y0 + ph + 2)], PAL["mid"], 1.9)
    text(x2 + 14, 202, "下一个宏（同一 episode 内）", 10, PAL["mid"], True)

    # ② episode 之间：④ → ①（重置环境，重新定宏顺序）
    arrow([(x4 + 62, y0 + ph + 2), (x4 + 62, 250), (x1, 250), (x1, y0 + ph + 2)],
          PAL["deep"], 1.7)
    text(x1 + 14, 244, "episode 结束 → 下一 episode；多个 episode 攒满 buffer → PPO 更新"
                       "（clip 0.2 · MC 回报）", 9.5, PAL["deep"])

    # ③ episode 边界 → 外层评估（进入自适应区域的入口）
    arrow([(x4 + 62, 250), (900, 250), (900, 412), (938, 412)], PAL["green"], 1.9, "6 3")
    text(660, 240, "每 200 个 episode 抽一次评估 →", 9.5, PAL["green"], True)


    # ---------- ① 奖励口径：step vs global ----------
    text(40, 312, "① 奖励口径：step vs global", 14, PAL["green"], True)

    def lane(y, label, color, filled_flags, note):
        text(40, y + 6, label, 10.5, color, True)
        S.append(f'<line x1="210" y1="{y}" x2="700" y2="{y}" stroke="{PAL["light"]}" '
                 f'stroke-width="1.6"/>')
        for i, x in enumerate((230, 330, 430, 530, 630)):
            S.append(f'<line x1="{x}" y1="{y - 5}" x2="{x}" y2="{y + 5}" '
                     f'stroke="{PAL["gray"]}" stroke-width="1"/>')
            on = filled_flags[i]
            fill = color if on else "#E3E3E3"
            S.append(f'<circle cx="{x}" cy="{y}" r="5.5" fill="{fill}" '
                     f'stroke="{color if on else "#C9C9C9"}" stroke-width="1.2"/>')
            text(x, y + 20, f"宏{i + 1}" if i < 4 else "宏N", 8.5, PAL["gray"], anchor="middle")
        text(716, y + 4, note, 10.5, color)

    lane(342, "step（EXPlace）", PAL["mid"], [True] * 5, "每步一个奖励 = 当前掩码加权和")
    text(230, 330, "r₁", 9, PAL["mid"], True, "middle")
    text(630, 330, "r_N", 9, PAL["mid"], True, "middle")
    lane(410, "global（我们）", PAL["green"], [False, False, False, False, True],
         "整局只给一次，才能与 PPA 对齐")
    text(630, 398, "r = −Σc_total", 9, PAL["green"], True, "middle")

    # ---------- 图例 ----------
    yl = 456
    S.append(f'<line x1="40" y1="{yl}" x2="96" y2="{yl}" stroke="{PAL["mid"]}" '
             f'stroke-width="2.4"/>')
    text(104, yl + 4, "EXPlace 原有", 10.5, PAL["gray"])
    S.append(f'<line x1="230" y1="{yl}" x2="286" y2="{yl}" stroke="{PAL["green"]}" '
             f'stroke-width="2.4" stroke-dasharray="6 4"/>')
    text(294, yl + 4, "我们新增 / 改动（只有两处）", 10.5, PAL["green"], True)
    text(560, yl + 4, "掩码仍按 EXPlace 做 per-mask 归一化；外层用未加权的原始掩码代价。",
         10, PAL["gray"])


def to_svg(path):
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}">\n<rect width="{W}" height="{H}" fill="{PAL["page"]}"/>\n')
    open(path, "w", encoding="utf-8").write(head + "\n".join(S) + "\n</svg>\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(".local", "创新实践", "deck_mine", "figures"))
    ap.add_argument("--no-png", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    build()
    svg = to_svg(os.path.join(a.out_dir, "fig_method1_dataflow.svg"))
    print("wrote", svg, os.path.getsize(svg))
    if a.no_png:
        return
    ink = shutil.which("inkscape") or r"C:/Program Files/Inkscape/bin/inkscape.com"
    png = os.path.abspath(os.path.join(a.out_dir, "fig_method1_dataflow.png"))
    if os.path.exists(png):
        os.remove(png)
    r = subprocess.run([ink, os.path.abspath(svg), "--export-type=png",
                        f"--export-filename={png}", "--export-dpi=200"],
                       capture_output=True, text=True)
    print("png:", os.path.exists(png) and os.path.getsize(png), (r.stderr or "")[-120:])


if __name__ == "__main__":
    main()
