#!/usr/bin/env python
"""创新实践 / 学术答辩 PPT 模板（浅蓝主题，16:9，20 页）。

结构按「背景 → 方法 → 实验与结果 → 结论 → 未来发展」，每一页都是**可直接替换内容**的模块：

  P1  封面                 P2  目录
  P3  章节页：背景         P4  研究背景（痛点）      P5  相关工作与定位（表格）
  P6  章节页：方法         P7  方法总览（框架图位）  P8  关键设计 ①
  P9  关键设计 ②           P10 关键设计 ③
  P11 章节页：实验与结果   P12 实验设置（表格）     P13 主结果（表格）
  P14 消融与对比（图位）   P15 细粒度分析（图位）
  P16 章节页：结论         P17 结论（4 条）
  P18 局限与未来工作       P19 致谢 / Q&A          P20 附录：备用图表页

所有文字/数字都在本文件的 CONTENT 里；把 CONTENT 换成你的内容再跑一次即可。
用法（需要有 python-pptx 的解释器）：
    python script/make_innovation_ppt.py --out <目录>/创新实践_答辩模板.pptx
"""

import argparse
import os

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# ---------------------------------------------------------------- 浅蓝主题
BG        = RGBColor(0xF4, 0xF9, 0xFD)   # 页面底色（极浅蓝）
BAND      = RGBColor(0xDE, 0xEB, 0xF7)   # 标题条 / 色带
ACCENT    = RGBColor(0x2E, 0x75, 0xB6)   # 主色（中蓝）
ACCENT_D  = RGBColor(0x1F, 0x4E, 0x79)   # 深蓝（标题文字）
ACCENT_L  = RGBColor(0x9D, 0xC3, 0xE6)   # 浅蓝（次要）
GREY      = RGBColor(0x59, 0x59, 0x59)
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
GOOD      = RGBColor(0x1E, 0x7B, 0x34)
BAD       = RGBColor(0xB3, 0x26, 0x1E)

FONT = "Microsoft YaHei"
W, H = 13.333, 7.5

# ---------------------------------------------------------------- 内容（改这里）
CONTENT = {
    "title": "EXPlace 自适应奖励权重的创新实践",
    "subtitle": "把手工给定的专家掩码权重，变成可学习、可标定、可复用的奖励设计",
    "author": "汇报人：___　　指导教师：___",
    "org": "___ 大学　___ 学院　___ 实验室",
    "date": "2026-12-__",
    "toc": ["研究背景与问题", "方法：三个可标定的杠杆", "实验与结果",
            "结论", "局限与未来工作"],
    "background": [
        "宏单元布局的强化学习奖励 = 4 个专家掩码（reg / hier / df / wire）加权和",
        "权重在现有工作里是**手工给定**的：reg 占 45%，天然偏向「规整」而非「时序」",
        "同一套权重被套用到所有电路，缺少「按电路标定」的手段",
        "评估（DREAMPlace + OpenTimer）昂贵，评估次数与位置缺少依据",
    ],
    "related": [
        ["方向", "现有做法", "本文定位"],
        ["掩码/奖励设计", "手工权重、单一路径", "权重可学 + 开局可标定"],
        ["评估预算", "固定间隔（如每 200 轮）", "次数/密度/触发式统一可配置并实证"],
        ["跨电路迁移", "逐电路重调或直接复用", "用 uniform 对照区分「去掉偏向」与「选对方向」"],
    ],
    "method_overview": [
        "① 奖励口径：step → global（终局 PPA 作为奖励）",
        "② 方向：冻结 / warm / init 三种形态，同一权重向量",
        "③ 开局库：一维旋钮 alpha（df 路径 / uniform 路径）+ 显式 hier_borrowed",
        "④ 评估预算：间隔 / 显式调度 / 触发式三选一",
    ],
    "design1_title": "关键设计 ①：奖励口径从 step 改为 global",
    "design1": [
        "step：每步给 reward（含 proxy 加权），与终局 PPA 尺度不同",
        "global：只在终局用 HPWL/TNS/WNS 的秩归一化惩罚作为奖励",
        "同配置对照：fixed_step 277.4M → fixed_global 272.5M（−4.9M，−1.8%）",
        "且「权重可学」只在 global 下有效（step 下 adaptive 反而 +0.8M）",
    ],
    "design2_title": "关键设计 ②：方向与开局库（alpha 旋钮）",
    "design2": [
        "opening_weights(alpha, path) 把「权重从哪来」变成一维标量",
        "path=df：alpha=0 为 reg-heavy，alpha=1 为网格冠军 df.50/hier.20",
        "path=uniform：alpha=0 为无偏向 uniform（科学对照），alpha=1 同一冠军",
        "单测 45 项；alpha=1 与写死系数逐字节相同；跨 schema 自动拒绝",
    ],
    "design3_title": "关键设计 ③：评估预算（次数 / 密度 / 触发式）",
    "design3": [
        "间隔：evaluation_interval；显式：evaluation_schedule（任意 episode 表）",
        "触发式：代理指标变化 >3% 才评，min 200 / max 600 episode",
        "结论：次数是「逃离坏起点」的燃料；评估位置无效；触发式需配好的代理信号",
    ],
    "setup": [
        ["项目", "设置"],
        ["基准电路", "superblue18（主）；superblue1 / superblue3（辅助）"],
        ["训练", "PPO，3000–3500 episode（legacy 同步评估）"],
        ["评估", "DREAMPlace + OpenTimer，GP-HPWL / TNS / WNS"],
        ["主指标", "mean best GP-HPWL（越低越好），误差棒 = 1 sd"],
        ["对照基线", "EXPlace 原始权重（reg-heavy）/ uniform 无偏向开局"],
        ["重复", "每臂 3–5 seed；配对比较"],
    ],
    "main_results": [
        ["方案", "best (M)", "vs EXPlace", "vs uniform", "n"],
        ["EXPlace 原始权重", "272.6", "—", "+3.0%", "3"],
        ["uniform 开局（对照）", "264.6", "−2.9%", "—", "3"],
        ["H2 df+hier warm", "259.0", "−5.0%", "−2.2%", "3"],
        ["surrogate 触发式", "259.0", "−5.0%", "−2.1%", "3"],
        ["方向 init + 温度退火", "259.9", "−4.7%", "−1.8%", "3"],
        ["方向 init@17（C）", "261.5", "−4.0%", "−1.2%", "5"],
        ["探针方向迁移（P）", "265.1", "−2.8%", "+0.2%", "3"],
    ],
    "ablation": [
        "评估次数：8 次 281.8 / 14 次 274.4 / 15 次 268.9 / 25 次 264.8 / 60 次 267.2",
        "评估位置（前重后轻、中段密）±0.5M ⇒ 无效",
        "系数：先验退火 272.0（有害）；温度对 best 无剂量效应",
        "⇒ 唯一稳定的大杠杆是「起点方向」",
    ],
    "detail": [
        "跨电路：sb1 上方向与评估密度同向（原始 542.2 → 方向 init 481.0）",
        "sb1 的 seed 波动 15–42M ⇒ 只能配对比较，不能单 seed 下结论",
        "评估密度：best 多出现在 ep 1200–2400（21 个 run 里 14 个）",
        "DAS-MP 宏簇细分：与 hier 掩码相关系数 0.88–1.00 ⇒ 判为伪改进",
    ],
    "conclusion": [
        "奖励口径（global）是前提，贡献 −1.8%，且是「权重可学」生效的必要条件",
        "方向是最大杠杆：−4.0% ~ −5.0%（vs EXPlace），其中 −2.9% 只是「别让某个掩码主导」",
        "评估次数是燃料不是引擎：只在坏起点下有用；位置无效；触发式需好代理",
        "系数不是自由旋钮：先验是稳定器（拆掉 +8.6M）；温度对 best 无剂量效应",
    ],
    "limits": [
        "主结论集中在单电路（sb18）；sb1 需 ≥6 seed 或配对设计",
        "权重在单纯形上（3 个自由度）⇒「df 值多少」与 reg 不可分离",
        "评测器脆弱：OpenTimer 在坏布局上会崩溃",
        "未来：方向精调（df .55/.60、hier .40、wire 剂量）、cell 级 dataflow、独立评估进程",
    ],
}


# ---------------------------------------------------------------- 基础绘制
def new_deck():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    return prs


def blank(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG
    return slide


def box(slide, left, top, width, height, text, size=16, bold=False,
        color=ACCENT_D, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    para = tf.paragraphs[0]
    para.alignment = align
    run = para.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = FONT
    return tb


def rect(slide, left, top, width, height, color, line=None, dashed=False):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top),
                                   Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(1.25)
        if dashed:
            from pptx.enum.dml import MSO_LINE_DASH_STYLE
            shape.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    shape.shadow.inherit = False
    return shape


def title_bar(slide, text, subtitle=None):
    rect(slide, 0, 0, W, 0.92, BAND)
    box(slide, 0.45, 0.16, W - 1.0, 0.6, text, size=24, bold=True, color=ACCENT_D)
    rect(slide, 0.45, 0.86, 1.5, 0.055, ACCENT)
    if subtitle:
        box(slide, 0.45, 1.02, W - 1.0, 0.4, subtitle, size=13, color=GREY)


def footer(slide, page, note="创新实践答辩｜EXPlace 自适应奖励权重"):
    box(slide, 0.45, H - 0.52, 8.5, 0.35, note, size=10, color=ACCENT_L)
    box(slide, W - 1.2, H - 0.52, 0.75, 0.35, f"{page}", size=10,
        color=ACCENT_L, align=PP_ALIGN.RIGHT)


def bullets(slide, items, left=0.6, top=1.55, width=12.1, height=5.2, size=16,
            space=12, marker="▪ "):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        text, kind = (item if isinstance(item, tuple) else (item, None))
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.space_after = Pt(space)
        run = para.add_run()
        run.text = marker + text
        run.font.size = Pt(size)
        run.font.name = FONT
        run.font.color.rgb = GOOD if kind == "good" else BAD if kind == "bad" else ACCENT_D
    return tb


def table(slide, rows, left=0.6, top=1.7, width=12.1, height=None, size=12,
          header=True, col_first_bold=True):
    n_rows, n_cols = len(rows), len(rows[0])
    height = height or min(0.42 * n_rows, 4.9)
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(left), Inches(top),
                                   Inches(width), Inches(height))
    tbl = shape.table
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = ""
            para = cell.text_frame.paragraphs[0]
            run = para.add_run()
            run.text = str(value)
            run.font.size = Pt(size)
            run.font.name = FONT
            if r == 0 and header:
                run.font.bold = True
                run.font.color.rgb = WHITE
                cell.fill.solid()
                cell.fill.fore_color.rgb = ACCENT
            else:
                run.font.color.rgb = ACCENT_D
                cell.fill.solid()
                cell.fill.fore_color.rgb = WHITE if r % 2 else BG
                if col_first_bold and c == 0:
                    run.font.bold = True
    return shape


def figure_placeholder(slide, caption, left=0.6, top=1.7, width=6.4, height=4.4,
                       hint="把论文/实验图拖到这里"):
    rect(slide, left, top, width, height, WHITE, line=ACCENT_L, dashed=True)
    box(slide, left + 0.25, top + height / 2 - 0.55, width - 0.5, 0.5, caption,
        size=15, bold=True, color=ACCENT, align=PP_ALIGN.CENTER)
    box(slide, left + 0.25, top + height / 2 + 0.02, width - 0.5, 0.5, hint,
        size=11, color=ACCENT_L, align=PP_ALIGN.CENTER)


def section(prs, index, title, sub, page):
    slide = blank(prs)
    rect(slide, 0, 2.35, W, 2.6, BAND)
    rect(slide, 0, 2.35, 0.35, 2.6, ACCENT)
    box(slide, 1.0, 2.62, 2.0, 1.0, f"0{index}", size=44, bold=True, color=ACCENT_L)
    box(slide, 2.55, 2.72, 9.6, 0.9, title, size=32, bold=True, color=ACCENT_D)
    box(slide, 2.58, 3.72, 9.4, 0.6, sub, size=15, color=GREY)
    footer(slide, page)
    return slide


# ---------------------------------------------------------------- 20 页
def build(out_path):
    c = CONTENT
    prs = new_deck()

    # P1 封面
    s = blank(prs)
    rect(s, 0, 0, W, H, BG)
    rect(s, 0, 4.35, W, 3.15, BAND)
    rect(s, 0.9, 1.35, 0.16, 2.5, ACCENT)
    box(s, 1.35, 1.45, 11.2, 1.4, c["title"], size=40, bold=True, color=ACCENT_D)
    box(s, 1.38, 2.95, 11.0, 0.9, c["subtitle"], size=17, color=GREY)
    box(s, 1.38, 4.62, 11.0, 0.45, c["author"], size=16, color=ACCENT_D)
    box(s, 1.38, 5.12, 11.0, 0.45, c["org"], size=14, color=GREY)
    box(s, 1.38, 5.62, 11.0, 0.4, c["date"], size=13, color=ACCENT_L)

    # P2 目录
    s = blank(prs)
    title_bar(s, "目录", "CONTENTS")
    for i, item in enumerate(c["toc"], start=1):
        top = 1.75 + (i - 1) * 0.92
        rect(s, 0.75, top, 0.62, 0.62, ACCENT_L)
        box(s, 0.75, top + 0.09, 0.62, 0.45, str(i), size=18, bold=True,
            color=WHITE, align=PP_ALIGN.CENTER)
        box(s, 1.6, top + 0.06, 9.0, 0.5, item, size=19, bold=True, color=ACCENT_D)
    footer(s, 2)

    # P3 章节：背景
    section(prs, 1, "研究背景与问题", "为什么奖励权重需要「可标定」而不是「手写」", 3)

    # P4 研究背景
    s = blank(prs)
    title_bar(s, "研究背景：三个具体痛点")
    bullets(s, c["background"], size=17, space=16)

    # P5 相关工作与定位
    s = blank(prs)
    title_bar(s, "相关工作与本文定位")
    table(s, c["related"], top=1.75, size=13)

    # P6 章节：方法
    section(prs, 2, "方法：三个可标定的杠杆", "奖励口径 / 方向与开局库 / 评估预算", 6)

    # P7 方法总览
    s = blank(prs)
    title_bar(s, "方法总览", "一张图讲清四个模块，以及它们各自解决什么")
    figure_placeholder(s, "框架图（奖励计算图 / 系统结构）", left=0.6, top=1.6,
                       width=6.6, height=4.9)
    bullets(s, c["method_overview"], left=7.45, top=1.75, width=5.3, height=4.7,
            size=14, space=14)

    # P8 关键设计 ①
    s = blank(prs)
    title_bar(s, c["design1_title"], "为什么「奖励口径」是前提")
    bullets(s, c["design1"], left=0.6, top=1.7, width=6.5, height=4.6, size=15, space=14)
    figure_placeholder(s, "step vs global 四臂对照表/图", left=7.35, top=1.7,
                       width=5.4, height=4.5, hint="可放 2×2 四臂矩阵")

    # P9 关键设计 ②
    s = blank(prs)
    title_bar(s, c["design2_title"], "一维旋钮 + 两条路径（df / uniform）")
    bullets(s, c["design2"], left=0.6, top=1.7, width=6.3, height=4.6, size=15, space=14)
    figure_placeholder(s, "alpha 曲线（0 / 0.5 / 1.0）", left=7.15, top=1.7,
                       width=5.6, height=4.5, hint=".local/.../fig_superblue18_* 可直接用")

    # P10 关键设计 ③
    s = blank(prs)
    title_bar(s, c["design3_title"], "把「评估预算」变成可配置、可实证的变量")
    bullets(s, c["design3"], left=0.6, top=1.7, width=6.3, height=4.6, size=15, space=14)
    figure_placeholder(s, "评估密度图（每根竖线 = 一次评估）", left=7.15, top=1.7,
                       width=5.6, height=4.5)

    # P11 章节：实验
    section(prs, 3, "实验与结果", "对照设计：两条基线（EXPlace / uniform）+ 配对比较", 11)

    # P12 实验设置
    s = blank(prs)
    title_bar(s, "实验设置")
    table(s, c["setup"], top=1.7, size=13)

    # P13 主结果
    s = blank(prs)
    title_bar(s, "主结果：以 best 为主指标（越低越好）",
              "两个基线并列报告：vs EXPlace（对外可比）与 vs uniform（科学诚实）")
    table(s, c["main_results"], top=1.65, size=12)

    # P14 消融与对比
    s = blank(prs)
    title_bar(s, "消融与对比：哪个杠杆真正有用")
    figure_placeholder(s, "消融柱状图 / 计数-性能曲线", left=0.6, top=1.65,
                       width=6.6, height=4.8)
    bullets(s, c["ablation"], left=7.45, top=1.8, width=5.3, height=4.6, size=14, space=14)

    # P15 细粒度分析
    s = blank(prs)
    title_bar(s, "细粒度分析：跨电路与失败模式")
    bullets(s, c["detail"], left=0.6, top=1.75, width=6.0, height=4.6, size=15, space=16)
    figure_placeholder(s, "跨电路对照（相对各自 uniform 的 Δ%）", left=6.85, top=1.7,
                       width=5.9, height=4.5)

    # P16 章节：结论
    section(prs, 4, "结论", "四条可写进论文的结论", 16)

    # P17 结论
    s = blank(prs)
    title_bar(s, "结论")
    for i, item in enumerate(c["conclusion"], start=1):
        top = 1.6 + (i - 1) * 1.28
        rect(s, 0.7, top, 0.5, 0.5, ACCENT)
        box(s, 0.7, top + 0.07, 0.5, 0.4, str(i), size=15, bold=True, color=WHITE,
            align=PP_ALIGN.CENTER)
        box(s, 1.4, top - 0.05, 11.2, 1.1, item, size=16, color=ACCENT_D)
    footer(s, 17)

    # P18 局限与未来
    s = blank(prs)
    title_bar(s, "局限与未来工作", "主动讲清边界，比被问出来好")
    bullets(s, c["limits"], size=16, space=18)

    # P19 致谢 / Q&A
    s = blank(prs)
    rect(s, 0, 2.5, W, 2.4, BAND)
    box(s, 0, 2.75, W, 1.0, "谢谢！欢迎提问", size=40, bold=True, color=ACCENT_D,
        align=PP_ALIGN.CENTER)
    box(s, 0, 3.85, W, 0.6, "Q & A", size=20, color=ACCENT, align=PP_ALIGN.CENTER)
    box(s, 0.9, 5.45, 11.5, 1.2,
        "备用材料见下一页与附录：原始数据、更多消融、跨电路细节", size=13, color=GREY,
        align=PP_ALIGN.CENTER)

    # P20 附录：备用页
    s = blank(prs)
    title_bar(s, "附录：备用图表（按需插入）", "答辩时被追问时翻到这里")
    figure_placeholder(s, "备用 1：全部臂排名（含历史批次）", left=0.55, top=1.6,
                       width=6.1, height=4.6, hint=".local/.../fig_*_appendix_ranking")
    figure_placeholder(s, "备用 2：数据表 / 逐 seed 结果", left=6.85, top=1.6,
                       width=5.9, height=4.6, hint="experiment_records/*/per_seed_metrics.csv")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    prs.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".local/创新实践/ppt/创新实践_答辩模板.pptx")
    args = ap.parse_args()
    print("wrote", build(args.out))


if __name__ == "__main__":
    main()
