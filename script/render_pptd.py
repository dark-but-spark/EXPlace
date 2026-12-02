#!/usr/bin/env python
"""把 `deck/*.pptd` + `pages/*.page` 渲染成 .pptx（可直接用 PowerPoint 编辑）。

设计目标：**改幻灯片 = 改一个 .page 文件**，重跑本脚本即可，不碰 pptx 二进制。

格式（与 .local/创新实践/deck/ 里的样例一致）
  <name>.pptd   : version / title / size[px] / theme.colors / theme.textStyles /
                  theme.tableStyles / pages[相对路径]
  pages/*.page  : pageType / background / elements[]
    element 支持四种 elementType：
      text   bounds[x,y,w,h]  content{style|fontSize|color|bold|align|lineHeight|text}
      shape  bounds  shapeName(rect|roundRect)  fill{color}  line{color,width}
      image  bounds  src  fit{mode: contain|stretch}
      table  bounds  columnWidths[]  rowHeights[]  rows[[{text,bold,color,fill}]]  style

单位：坐标/尺寸按 .pptd 的 size（默认 960×540 px，即 96 dpi 下的 10×5.625 in），
      字号按 px 存（渲染时 ×0.75 转 pt）。

用法：
    python script/render_pptd.py --deck .local/创新实践/deck --out .local/创新实践/创新实践_deck.pptx
"""

import argparse
import glob
import os
import re
import sys

import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Pt

EMU_PER_PX = 9525          # 96 dpi
PX_TO_PT = 0.75

SHAPES = {
    "rect": MSO_SHAPE.RECTANGLE,
    "roundRect": MSO_SHAPE.ROUNDED_RECTANGLE,
    "ellipse": MSO_SHAPE.OVAL,
    "line": MSO_SHAPE.RECTANGLE,
}
ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
ANCHOR = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}


# ---------------------------------------------------------------- 颜色/样式
class Renderer:
    def __init__(self, deck_dir, spec=None):
        self.root = deck_dir
        specs = ([os.path.join(deck_dir, spec)] if spec
                 else sorted(glob.glob(os.path.join(deck_dir, "*.pptd"))))
        if not specs:
            raise SystemExit(f"no *.pptd found under {deck_dir}")
        self.spec = yaml.safe_load(open(specs[0], encoding="utf-8"))
        self.colors = self.spec.get("theme", {}).get("colors", {})
        self.text_styles = self.spec.get("theme", {}).get("textStyles", {})
        self.table_styles = self.spec.get("theme", {}).get("tableStyles", {})
        self.w, self.h = self.spec.get("size", [960, 540])

    def color(self, value, default=None):
        if value is None:
            return None
        value = str(value)
        if value.startswith("$"):
            value = self.colors.get(value[1:], default or "#000000")
        value = value.lstrip("#")
        if len(value) == 3:
            value = "".join(c * 2 for c in value)
        if len(value) == 8:            # #RRGGBBAA -> 丢掉 alpha
            value = value[:6]
        if len(value) != 6 or any(c not in "0123456789abcdefABCDEF" for c in value):
            value = (default or "#000000").lstrip("#")[:6]
        return RGBColor.from_string(value.upper())

    def style(self, name_or_dict):
        if isinstance(name_or_dict, str) and name_or_dict.startswith("$"):
            return dict(self.text_styles.get(name_or_dict[1:], {}))
        return dict(name_or_dict or {})

    # ------------------------------------------------------------ 富文本
    def rich_paragraphs(self, text):
        """把 <p>/<strong>/<span style=color> 的迷你 HTML 拆成 (runs, align) 列表。"""
        if text is None:
            return []
        text = str(text)
        chunks = re.split(r"</?p[^>]*>", text)
        out = []
        for chunk in chunks:
            chunk = chunk.strip()
            if not chunk:
                continue
            runs = []
            # 先按 <strong> 分段，再在每段内按 <span> 分段
            for piece in re.split(r"(<strong>.*?</strong>)", chunk, flags=re.S):
                if not piece:
                    continue
                bold = piece.startswith("<strong>")
                body = re.sub(r"</?strong>", "", piece)
                for sub in re.split(r'(<span[^>]*>.*?</span>)', body, flags=re.S):
                    if not sub:
                        continue
                    color = None
                    m = re.match(r'<span[^>]*color:\s*([^;"\s]+)[^>]*>(.*?)</span>', sub, flags=re.S)
                    if m:
                        color, sub = m.group(1), m.group(2)
                    clean = re.sub(r"<[^>]+>", "", sub)
                    if clean:
                        runs.append({"text": clean, "bold": bold, "color": color})
            if runs:
                out.append(runs)
        return out

    def fill_text_frame(self, tf, content):
        style = self.style(content.get("style"))
        size_px = content.get("fontSize", style.get("fontSize", 13))
        color = content.get("color", style.get("color", "$text"))
        bold = content.get("bold", style.get("bold", False))
        family = content.get("fontFamily", style.get("fontFamily", "微软雅黑"))
        line_height = content.get("lineHeight", style.get("lineHeight", 1.3))
        align = content.get("align") or style.get("align")
        align0 = ALIGN.get(align[0] if isinstance(align, list) else align, PP_ALIGN.LEFT)
        anchor0 = ANCHOR.get(align[1] if isinstance(align, list) and len(align) > 1 else "top",
                            MSO_ANCHOR.TOP)
        tf.word_wrap = True
        tf.vertical_anchor = anchor0

        paragraphs = self.rich_paragraphs(content.get("text", ""))
        if not paragraphs:
            paragraphs = [[{"text": "", "bold": bold, "color": color}]]
        for i, runs in enumerate(paragraphs):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.alignment = align0
            para.line_spacing = line_height
            for run_spec in runs:
                run = para.add_run()
                run.text = run_spec["text"]
                run.font.size = Pt(float(size_px) * PX_TO_PT)
                run.font.name = family
                run.font.bold = bool(run_spec.get("bold") or bold)
                run.font.color.rgb = self.color(run_spec.get("color") or color, "#262626")

    # ------------------------------------------------------------ 元素
    def add_text(self, slide, el):
        box = slide.shapes.add_textbox(*(Emu(v * EMU_PER_PX) for v in el["bounds"]))
        self.fill_text_frame(box.text_frame, el.get("content") or {})

    def add_shape(self, slide, el):
        shape = slide.shapes.add_shape(
            SHAPES.get(el.get("shapeName", "rect"), MSO_SHAPE.RECTANGLE),
            *(Emu(v * EMU_PER_PX) for v in el["bounds"]))
        fill = el.get("fill") or {}
        if fill.get("color"):
            shape.fill.solid()
            shape.fill.fore_color.rgb = self.color(fill["color"], "#FFFFFF")
        else:
            shape.fill.background()
        line = el.get("line") or {}
        if line.get("color"):
            shape.line.color.rgb = self.color(line["color"], "#D6E4F0")
            shape.line.width = Pt(float(line.get("width", 1)) * PX_TO_PT)
        else:
            shape.line.fill.background()
        shape.shadow.inherit = False

    def add_image(self, slide, el):
        path = os.path.join(self.root, el["src"])
        if not os.path.exists(path):
            print(f"  ! missing image {el['src']}", file=sys.stderr)
            return
        x, y, w, h = el["bounds"]
        mode = (el.get("fit") or {}).get("mode", "stretch")
        pic = slide.shapes.add_picture(path, Emu(x * EMU_PER_PX), Emu(y * EMU_PER_PX),
                                       width=Emu(w * EMU_PER_PX),
                                       height=Emu(h * EMU_PER_PX))
        if mode == "contain":       # 等比缩放并居中
            from PIL import Image
            try:
                iw, ih = Image.open(path).size
            except Exception:
                return
            scale = min(w / iw, h / ih)
            nw, nh = iw * scale, ih * scale
            pic.left = Emu(int((x + (w - nw) / 2) * EMU_PER_PX))
            pic.top = Emu(int((y + (h - nh) / 2) * EMU_PER_PX))
            pic.width = Emu(int(nw * EMU_PER_PX))
            pic.height = Emu(int(nh * EMU_PER_PX))

    def add_table(self, slide, el):
        rows = el.get("rows") or []
        if not rows:
            return
        n_r, n_c = len(rows), max(len(r) for r in rows)
        x, y, w, h = el["bounds"]
        shape = slide.shapes.add_table(n_r, n_c, Emu(x * EMU_PER_PX), Emu(y * EMU_PER_PX),
                                       Emu(w * EMU_PER_PX), Emu(h * EMU_PER_PX))
        table = shape.table
        cw = el.get("columnWidths") or [1.0 / n_c] * n_c
        rh = el.get("rowHeights") or [1.0 / n_r] * n_r
        for i, frac in enumerate(cw):
            table.columns[i].width = Emu(int(w * frac * EMU_PER_PX))
        for i, frac in enumerate(rh):
            table.rows[i].height = Emu(int(h * frac * EMU_PER_PX))
        style = self.table_styles.get(str(el.get("style", "$default")).lstrip("$"), {})
        header = (style.get("firstRowStyle") or {})
        cell_style = ((style.get("default") or {}).get("cellStyle") or {})
        for r, row in enumerate(rows):
            for c in range(n_c):
                cell_spec = row[c] if c < len(row) else {}
                cell_spec = cell_spec or {}
                cell = table.cell(r, c)
                cell.text = ""
                tf = cell.text_frame
                tf.word_wrap = True
                para = tf.paragraphs[0]
                run = para.add_run()
                run.text = str(cell_spec.get("text", ""))
                run.font.name = "微软雅黑"
                run.font.size = Pt(float(cell_style.get("fontSize", 12)) * PX_TO_PT)
                if r == 0:
                    run.font.bold = True
                    run.font.color.rgb = self.color(header.get("color", "#FFFFFF"), "#FFFFFF")
                    fill_color = (header.get("fill") or {}).get("color", "$primary")
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = self.color(fill_color, "#1F4E79")
                else:
                    run.font.bold = bool(cell_spec.get("bold", False))
                    run.font.color.rgb = self.color(cell_spec.get("color", "$text"), "#262626")
                    fill_color = cell_spec.get("fill")
                    if fill_color:
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = self.color(fill_color, "#FFFFFF")
                    else:
                        cell.fill.background()
                align = cell_style.get("align") or ["center", "middle"]
                para.alignment = ALIGN.get(align[0] if isinstance(align, list) else align,
                                           PP_ALIGN.CENTER)
                tf.vertical_anchor = ANCHOR.get(
                    align[1] if isinstance(align, list) and len(align) > 1 else "middle",
                    MSO_ANCHOR.MIDDLE)

    def add_chart(self, slide, el, page_rel):
        """目前只支持 radar；用 matplotlib 画成 PNG 再当作图片插入。"""
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np

        chart = el.get("chart") or {}
        series_specs = el.get("series") or []
        if not any((s.get("type") == "radar") for s in series_specs):
            print(f"  ! unsupported chart type in {page_rel}", file=sys.stderr)
            return
        data = el.get("data") or {}
        cols = data.get("cols") or []
        rows = data.get("rows") or []
        if not cols or not rows:
            return
        cats = [str(r[0]) for r in rows]
        angles = np.linspace(0, 2 * np.pi, len(cats), endpoint=False).tolist()
        angles += angles[:1]

        plt.rcParams.update({"font.family": ["Microsoft YaHei", "DejaVu Sans"]})
        fig = plt.figure(figsize=(el["bounds"][2] / 100.0, el["bounds"][3] / 100.0), dpi=200)
        ax = fig.add_subplot(111, polar=True)
        for idx, spec in enumerate(series_specs):
            column = (spec.get("encode") or {}).get("y") or (cols[idx + 1] if idx + 1 < len(cols) else None)
            if column not in cols:
                continue
            j = cols.index(column)
            vals = [float(r[j]) for r in rows] + [float(rows[0][j])]
            rgb = self.color(spec.get("lineColor"), "#2E75B6")
            color = "#%02X%02X%02X" % (rgb[0], rgb[1], rgb[2])
            ax.plot(angles, vals, color=color, lw=2, label=spec.get("name", str(column)))
            ax.fill(angles, vals, color=color, alpha=0.12)
        axis = el.get("spokeAxis") or {}
        lo, hi = axis.get("min", -1), axis.get("max", 1)
        ax.set_ylim(lo, hi)
        ax.set_xticks(angles[:-1])
        label_size = ((axis.get("label") or {}).get("fontSize", 10)) * 0.9
        ax.set_xticklabels(cats, fontsize=label_size)
        ax.tick_params(axis="y", labelsize=label_size * 0.85)
        ax.set_rlabel_position(90)
        legend = el.get("legend") or {}
        if legend.get("position", "bottom") == "bottom":
            ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.06),
                      ncol=len(series_specs), fontsize=(legend.get("fontSize", 11) * 0.8),
                      frameon=False)
        fig.tight_layout()
        cache = os.path.join(self.root, "_render")
        os.makedirs(cache, exist_ok=True)
        png = os.path.join(cache, f"{os.path.basename(page_rel)}__{el.get('elementId')}.png")
        fig.savefig(png, transparent=True)
        plt.close(fig)
        self.add_image(slide, {"bounds": el["bounds"], "src": os.path.relpath(png, self.root),
                               "fit": {"mode": "stretch"}})

    # ------------------------------------------------------------ 主页
    def render(self, out_path):
        prs = Presentation()
        prs.slide_width = Emu(self.w * EMU_PER_PX)
        prs.slide_height = Emu(self.h * EMU_PER_PX)
        blank = prs.slide_layouts[6]
        pages = self.spec.get("pages", [])
        for rel in pages:
            path = os.path.join(self.root, rel)
            if not os.path.exists(path):
                print(f"  ! missing page {rel}", file=sys.stderr)
                continue
            page = yaml.safe_load(open(path, encoding="utf-8")) or {}
            slide = prs.slides.add_slide(blank)
            bg = (page.get("background") or {})
            if bg.get("color"):
                fill = slide.background.fill
                fill.solid()
                fill.fore_color.rgb = self.color(bg["color"], "#FFFFFF")
            for el in page.get("elements") or []:
                kind = el.get("elementType")
                try:
                    if kind == "text":
                        self.add_text(slide, el)
                    elif kind == "shape":
                        self.add_shape(slide, el)
                    elif kind == "image":
                        self.add_image(slide, el)
                    elif kind == "table":
                        self.add_table(slide, el)
                    elif kind == "chart":
                        self.add_chart(slide, el, rel)
                    else:
                        print(f"  ! unknown elementType {kind} in {rel}", file=sys.stderr)
                except Exception as error:            # 单页失败不要中断整个 deck
                    print(f"  ! {rel} / {el.get('elementId')}: {type(error).__name__}: {error}",
                          file=sys.stderr)
        prs.save(out_path)
        return out_path, len(prs.slides)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", default=".local/创新实践/deck")
    ap.add_argument("--spec", default=None)
    ap.add_argument("--out", default=".local/创新实践/创新实践_deck.pptx")
    args = ap.parse_args()
    renderer = Renderer(args.deck, args.spec)
    path, n = renderer.render(args.out)
    print(f"wrote {path} ({n} slides)")


if __name__ == "__main__":
    main()
