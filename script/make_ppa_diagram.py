#!/usr/bin/env python
"""画 PPA / DREAMPlace 因果链示意图（draw.io + 手工 SVG 两份）。

为什么要两份：
  1) `ppa_flow.drawio`  —— 用 draw.io 打开可以随手拖箭头、改措辞；
  2) `fig_ppa_flow.svg`  —— 手工生成，箭头端点按坐标画死（不会"指歪"），
     文字是真 `<text>` 元素（Inkscape 里可直接改字，不是曲线）。

（上一版用 matplotlib 出的 SVG 默认把字转成了字形路径，所以 Inkscape 里改不了字。）

用法：
    python script/make_ppa_diagram.py                  # 写两份图，并尝试用 Inkscape 导 PNG
    python script/make_ppa_diagram.py --no-png
"""

import argparse
import os
import shutil
import subprocess
import xml.sax.saxutils as sx

FONT = "Microsoft YaHei"
C = {
    "bg": "#FFFFFF", "ink": "#1F4E79", "mid": "#2E75B6", "band": "#DEEBF7",
    "light": "#9DC3E6", "gray": "#595959", "text": "#262626",
    "card": "#F4F9FD", "red": "#C0504D", "redbg": "#FDF3F2",
    "pwr": "#C00000", "perf": "#2E75B6", "area": "#2E7D32",
    "page": "#F4F9FD",
    "graybg": "#F1F1F1",
}
W, H = 1040, 870


def esc(s):
    return sx.escape(s)


# --------------------------------------------------------------- 图形定义
# box: dict(id, x, y, w, h, fill, stroke, sw, dash, r, texts=[(x, y, s, size, color, weight, anchor)])
BOXES = []


def box(bid, x, y, w, h, fill="#FFFFFF", stroke=C["mid"], sw=1.6, dash=None, r=10):
    b = dict(id=bid, x=x, y=y, w=w, h=h, fill=fill, stroke=stroke, sw=sw, dash=dash, r=r, texts=[])
    BOXES.append(b)
    return b


def text(b, x, y, s, size=13, color=C["text"], weight="normal", anchor="start"):
    """坐标是相对 box 左上角。"""
    b["texts"].append((x, y, s, size, color, weight, anchor))


EDGES = []


def edge(eid, pts, color=C["mid"], dash=None, sw=2.0, arrow=True, label=None,
         lpos=None, lsize=11.5, lcolor=None, lbg=True, lanchor="start"):
    EDGES.append(dict(id=eid, pts=pts, color=color, dash=dash, sw=sw, arrow=arrow,
                      label=label, lpos=lpos, lsize=lsize, lcolor=lcolor or color,
                      lbg=lbg, lanchor=lanchor))


# --------------------------------------------------------------- 版面
def build():
    """结构：PPA 大方框 → 三个大框（Power / Performance / Area），每个大框圈住它自己的
    若干评价维度小方块；PPA 标题注明 OpenROAD 产出耗时；底部两个 proxy 方框竖直向上
    指向它们真正能产出的那一维（各自放在该列最下方，箭头才落得准）。
    """
    BOXES.clear()
    EDGES.clear()

    FX, FY, FW, FH = 40, 130, 960, 530
    SEC = [("Power", "功耗", C["pwr"], 60),
           ("Performance", "性能", C["mid"], 375),
           ("Area", "面积", C["area"], 690)]
    SW, SY, SH = 290, 265, 375
    ITEMS = {
        "Power": ["动态功耗（开关 / 短路）", "静态漏电（亚阈值 / 栅 / 结）",
                  "峰值功耗 · 平均功耗", "能效（每操作能量）", "电源完整性（IR drop）"],
        "Performance": ["最高工作频率 Fmax", "吞吐 · 带宽 · 延迟（CPI）",
                        "PVT 工艺角裕量", "关键路径延迟",
                        "时序余量（WNS / TNS）"],      # 目标放最底 → 箭头正对
        "Area": ["逻辑面积（标准单元）", "存储面积（SRAM / cache）",
                 "IO · 模拟 · 电源管理面积", "die 面积 · 利用率",
                 "布线资源 · 拥塞（HPWL）"],       # 目标放最底
    }
    PROXY = {"Performance": ("proxy", C["mid"]), "Area": ("proxy", C["area"])}

    frame = box("ppa", FX, FY, FW, FH, fill=C["bg"], stroke=C["ink"], sw=2.6, r=14)
    text(frame, 25, 44, "PPA", 27, C["ink"], "bold")
    text(frame, 90, 40, "芯片设计质量的三维目标", 13.5, C["text"])
    text(frame, 25, 72,
         "OpenROAD 全流程产出（综合 · 布局 · CTS · 布线 · 签核）　≈ 20 min – 2 h / 次",
         13, C["red"], "bold")
    text(frame, 25, 94,
         "产出物：GDSII / DEF + 时序 / 功耗 / 面积报告"
         "（report_wns · report_power · report_design_area）", 11, C["gray"])

    for name, cn, color, x in SEC:
        # 大框：圈住这一段的全部维度
        box(f"sec_{name}", x, SY, SW, SH, fill="#FFFFFF", stroke=color, sw=2.0, r=12)
        head = box(f"h_{name}", x, SY, SW, 40, fill=color, stroke=color, r=12)
        text(head, SW / 2, 26, f"{name}　{cn}", 14.5, "#FFFFFF", "bold", "middle")

        for i, it in enumerate(ITEMS[name]):
            last = (i == len(ITEMS[name]) - 1)
            tag = PROXY.get(name) if last else None
            b = box(f"c_{name}{i}", x + 10, SY + 53 + i * 63, SW - 20, 52,
                    fill=C["band"] if tag else "#FFFFFF",
                    stroke=tag[1] if tag else C["light"], sw=2.2 if tag else 1.1, r=7)
            text(b, 12, 32, it, 11.5, C["text"], "bold" if tag else "normal")
            if tag:
                text(b, b["w"] - 12, 32, tag[0], 10, tag[1], "bold", "end")

    # ---- 底部两个 proxy 方框（正对各自目标列的中线）----
    BY, BH = 700, 100
    o = box("opentimer", 370, BY, 300, BH, fill=C["mid"], stroke=C["mid"], r=12)
    text(o, 16, 30, "OpenTimer  ·  STA", 17, "#FFFFFF", "bold")
    text(o, 16, 54, "在布局 DEF 上直接算时序", 10.5, "#DCE9F5")
    text(o, 16, 78, "一次 ≈ 2–4 s", 12.5, "#FFFFFF", "bold")
    text(o, 300 - 16, 78, "秒级", 10, C["light"], "bold", "end")

    d = box("dreamp", 685, BY, 300, BH, fill=C["ink"], stroke=C["ink"], r=12)
    text(d, 16, 30, "DREAMPlace", 17, "#FFFFFF", "bold")
    text(d, 16, 54, "GPU 全局布局（可微目标）", 10.5, "#DCE9F5")
    text(d, 16, 78, "一次 ≈ 2–5 s", 12.5, "#FFFFFF", "bold")
    text(d, 300 - 16, 78, "秒级", 10, C["light"], "bold", "end")

    PB, PA = 520, 835            # Performance / Area 两条列的中线
    ybot = SY + 53 + 4 * 63 + 52  # 最下方小方块的下沿
    edge("e_ot", [(PB, BY), (PB, ybot)], color=C["mid"], sw=2.6)
    edge("e_dp", [(PA, BY), (PA, ybot)], color=C["area"], sw=2.6)
    edge("e_ot_l", [(PB, 661), (PB, 661)], color=C["mid"], sw=0, arrow=False,
         label="proxy：WNS / TNS　≈ 2–4 s", lpos=(PB + 10, 684), lsize=11)
    edge("e_dp_l", [(PA, 661), (PA, 661)], color=C["area"], sw=0, arrow=False,
         label="proxy：GP-HPWL　≈ 2–5 s", lpos=(PA - 10, 684), lsize=11, lanchor="end")

    # Power 列下方只留一行灰字（不再画方框）
    note = box("pow_note", 60, BY, 290, BH, fill="none", stroke="none")
    text(note, 145, 42, "× Power：无快速代理", 13, C["gray"], "bold", "middle")
    text(note, 145, 68, "只能等 OpenROAD 全流程", 10.5, C["gray"], "normal", "middle")

    # ---- 标题 / 注脚 ----
    tt = box("title", 40, 40, 960, 64, fill="none", stroke="none")
    text(tt, 0, 30, "PPA：三个维度，以及训练里真正拿得到的那两个数", 25, C["ink"], "bold")
    text(tt, 0, 56, "大方框 = PPA；三个大框各自圈住该维度的评价指标；"
                    "底部两个代理方框竖直指向它们能产出的具体数据。", 12.5, C["gray"])

    ft = box("foot", 40, 826, 960, 30, fill="none", stroke="none")
    text(ft, 0, 20, "耗时为 nangate45（superblue18 / superblue1）实测量级，"
                    "随设计规模与工艺变化。", 10.5, C["gray"])


# --------------------------------------------------------------- SVG
def to_svg(path):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}">',
           f'<rect width="{W}" height="{H}" fill="{C["page"]}"/>',
           '<defs>',
           '<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
           'markerHeight="7" orient="auto-start-reverse">'
           '<path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke"/></marker>',
           '</defs>']
    for b in BOXES:
        if b["fill"] != "none" or b["stroke"] != "none":
            dash = f' stroke-dasharray="{b["dash"]}"' if b["dash"] else ""
            out.append(f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" '
                       f'rx="{b["r"]}" fill="{b["fill"]}" stroke="{b["stroke"]}" '
                       f'stroke-width="{b["sw"]}"{dash}/>')
        for (dx, dy, s, size, color, weight, anchor) in b["texts"]:
            x = b["x"] + dx
            y = b["y"] + dy
            out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" '
                       f'font-size="{size}" fill="{color}" font-weight="{weight}" '
                       f'text-anchor="{anchor}">{esc(s)}</text>')
    for e in EDGES:
        pts = e["pts"]
        if len(pts) > 1:
            d = " ".join(f"{x},{y}" for x, y in pts)
            dash = f' stroke-dasharray="{e["dash"]}"' if e["dash"] else ""
            head = ' marker-end="url(#ah)"' if e["arrow"] else ""
            out.append(f'<polyline points="{d}" fill="none" stroke="{e["color"]}" '
                       f'stroke-width="{e["sw"]}" stroke-linejoin="round"{dash}{head}/>')
        if e["label"]:
            lx, ly = e["lpos"]
            wdt = sum(e["lsize"] * (1.0 if "\u4e00" <= ch <= "\u9fff" else 0.55)
                      for ch in e["label"])
            anchor = e.get("lanchor", "start")
            rx = lx - wdt - 5 if anchor == "end" else lx - 5
            out.append(f'<rect x="{rx:.1f}" y="{ly - e["lsize"] - 1:.1f}" '
                       f'width="{wdt + 10:.1f}" height="{e["lsize"] + 7:.1f}" '
                       f'rx="4" fill="{C["bg"]}" opacity="0.9"/>')
            out.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" font-family="{FONT}" '
                       f'font-size="{e["lsize"]}" fill="{e["lcolor"]}" '
                       f'text-anchor="{anchor}" font-weight="bold">{esc(e["label"])}</text>')
    out.append("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))
    return path


# --------------------------------------------------------------- draw.io
def to_drawio(path):
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for b in BOXES:
        for i, (dx, dy, s, size, color, weight, anchor) in enumerate(b["texts"]):
            align = {"start": "left", "middle": "center", "end": "right"}[anchor]
            w = b["w"] - dx if anchor == "start" else (dx + 8 if anchor == "end" else b["w"])
            x = b["x"] + dx if anchor == "start" else (b["x"] + dx - w if anchor == "end"
                                                       else b["x"])
            cells.append(
                f'<mxCell id="{b["id"]}_t{i}" value="{sx.escape(s)}" '
                f'style="text;html=0;align={align};verticalAlign=middle;resizable=0;'
                f'fontSize={int(round(size * 1.33))};fontFamily={FONT};fontColor={color};'
                f'fontStyle={1 if weight == "bold" else 0};" vertex="1" parent="1">'
                f'<mxGeometry x="{x}" y="{b["y"] + dy - size - 2}" width="{max(w, 40)}" '
                f'height="{int(size * 1.9)}" as="geometry"/></mxCell>')
        if b["fill"] != "none" or b["stroke"] != "none":
            dash = ";dashed=1;dashPattern=8 6" if b["dash"] else ""
            cells.append(
                f'<mxCell id="{b["id"]}" value="" '
                f'style="rounded=1;arcSize=14;whiteSpace=wrap;html=0;fillColor={b["fill"]};'
                f'strokeColor={b["stroke"]};strokeWidth={b["sw"]}{dash};" vertex="1" parent="1">'
                f'<mxGeometry x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" '
                f'as="geometry"/></mxCell>')
    for e in EDGES:
        pts = e["pts"]
        if len(pts) < 2:
            continue
        style = (f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=0;"
                 f"strokeColor={e['color']};strokeWidth={e['sw']};"
                 + ("dashed=1;dashPattern=8 6;" if e["dash"] else "")
                 + ("endArrow=block;endFill=1;" if e["arrow"] else "endArrow=none;"))
        geo = (f'<mxGeometry relative="1" as="geometry">'
               f'<mxPoint x="{pts[0][0]}" y="{pts[0][1]}" as="sourcePoint"/>'
               f'<mxPoint x="{pts[-1][0]}" y="{pts[-1][1]}" as="targetPoint"/>'
               + ("<Array as=\"points\">"
                  + "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts[1:-1])
                  + "</Array>" if len(pts) > 2 else "")
               + "</mxGeometry>")
        cells.append(f'<mxCell id="{e["id"]}" value="{sx.escape(e["label"] or "")}" '
                     f'style="{style}" edge="1" parent="1">{geo}</mxCell>')

    xml = ('<mxfile host="app.diagrams.net" type="device">'
           f'<diagram id="ppa" name="PPA">'
           f'<mxGraphModel dx="{W}" dy="{H}" grid="1" gridSize="10" guides="1" '
           f'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
           f'pageWidth="{W}" pageHeight="{H}" math="0" shadow="0">'
           f'<root>{"".join(cells)}</root></mxGraphModel></diagram></mxfile>')
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(xml)
    return path


def check():
    """自检：箭头端点必须落在某个方框的边上；线段不得穿过无关方框内部。"""
    solid = [b for b in BOXES if b["fill"] != "none" and b["stroke"] != "none"]
    issues = []

    def on_edge(b, x, y, tol=3):
        inside_x = b["x"] - tol <= x <= b["x"] + b["w"] + tol
        inside_y = b["y"] - tol <= y <= b["y"] + b["h"] + tol
        edge = (abs(x - b["x"]) <= tol or abs(x - (b["x"] + b["w"])) <= tol
                or abs(y - b["y"]) <= tol or abs(y - (b["y"] + b["h"])) <= tol)
        return inside_x and inside_y and edge

    for e in EDGES:
        if len(e["pts"]) < 2 or e["pts"][0] == e["pts"][-1]:
            continue
        p0, p1 = e["pts"][0], e["pts"][-1]
        s_hit = [b["id"] for b in solid if on_edge(b, *p0)]
        t_hit = [b["id"] for b in solid if on_edge(b, *p1)]
        if not s_hit:
            issues.append(f"{e['id']}: start {p0} 不在任何方框边上")
        if not t_hit:
            issues.append(f"{e['id']}: end {p1} 不在任何方框边上")
        # 中间线段穿框检查
        for a, b in zip(e["pts"], e["pts"][1:]):
            for bx in solid:
                if bx["id"] in s_hit + t_hit:
                    continue
                x0, x1 = sorted((a[0], b[0])); y0, y1 = sorted((a[1], b[1]))
                if (x0 > bx["x"] + 3 and x1 < bx["x"] + bx["w"] - 3
                        and y0 > bx["y"] + 3 and y1 < bx["y"] + bx["h"] - 3):
                    issues.append(f"{e['id']}: 线段穿过方框 {bx['id']}")
    # 文字是否压到方框外（只查文本框相对自身 box 的横向溢出）
    for b in BOXES:
        for (dx, dy, s, size, color, weight, anchor) in b["texts"]:
            est = sum(size * (1.0 if "\u4e00" <= ch <= "\u9fff" else 0.55) for ch in s)
            if anchor == "end":
                over = dx - est < -4
            elif anchor == "middle":
                over = dx - est / 2 < -4 or dx + est / 2 > b["w"] + 4
            else:
                over = dx + est > b["w"] + 4
            if over:
                issues.append(f"文字可能溢出 {b['id']}: {s[:18]}")
    print("geometry check:", "clean" if not issues else f"{len(issues)} issue(s)")
    for s in issues:
        print("  ", s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=os.path.join(".local", "创新实践", "figures"))
    ap.add_argument("--no-png", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    build()
    check()
    svg = to_svg(os.path.join(args.out_dir, "fig_ppa_flow.svg"))
    drw = to_drawio(os.path.join(args.out_dir, "ppa_flow.drawio"))
    print("wrote", svg, os.path.getsize(svg))
    print("wrote", drw, os.path.getsize(drw))

    if args.no_png:
        return
    ink = shutil.which("inkscape") or r"C:/Program Files/Inkscape/bin/inkscape.com"
    if not os.path.exists(ink) and not shutil.which(ink):
        print("Inkscape not found; open the SVG in a browser to rasterise.")
        return
    png = os.path.abspath(os.path.join(args.out_dir, "fig_ppa_flow.png"))
    if os.path.exists(png):
        os.remove(png)
    r = subprocess.run([ink, os.path.abspath(svg), "--export-type=png",
                        f"--export-filename={png}", "--export-dpi=200"],
                       capture_output=True, text=True)
    print("png:", os.path.exists(png) and os.path.getsize(png), (r.stderr or "")[-200:])


if __name__ == "__main__":
    main()
