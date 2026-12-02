#!/usr/bin/env python
"""创新实践答辩（三部分版）：研究背景 / 方法·实验·结果 / 未来发展

为什么合并「方法」与「结果」：本项目是**多个小优化方向**的集合（口径、方向、开局、
评估预算、系数…），每个方向都自带一张小结果表。若把方法论与结论分开放，
方法是"一堆并列的开关"，结果页又对不上号。三部分版改成 **一个方向一页 = 方法 + 结果 + 小结**，
听众每翻一页就闭环一次。

浅蓝主题沿用；所有文字在 CONTENT 里，改完重跑即可。
用法：python script/make_innovation_ppt_3part.py --out <路径>.pptx
"""

import argparse
import os

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

BG       = RGBColor(0xF4, 0xF9, 0xFD)
BAND     = RGBColor(0xDE, 0xEB, 0xF7)
ACCENT   = RGBColor(0x2E, 0x75, 0xB6)
ACCENT_D = RGBColor(0x1F, 0x4E, 0x79)
ACCENT_L = RGBColor(0x9D, 0xC3, 0xE6)
GREY     = RGBColor(0x59, 0x59, 0x59)
WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
GOOD     = RGBColor(0x1E, 0x7B, 0x34)
BAD      = RGBColor(0xB3, 0x26, 0x1E)
FONT = "Microsoft YaHei"
W, H = 13.333, 7.5

CONTENT = {
    "title": "EXPlace 自适应奖励权重的创新实践",
    "subtitle": "把手工给定的专家掩码权重，变成可学习、可标定、可复用的奖励设计",
    "author": "汇报人：___　　指导教师：___",
    "org": "___ 大学　___ 学院　___ 实验室",
    "date": "2026-12-__",
    "toc": [
        ("01", "研究背景与问题", "权重为什么需要可标定"),
        ("02", "方法 · 实验 · 结果", "每个优化方向一页：方法 + 结果 + 小结"),
        ("03", "未来发展", "还能往哪走、代价多少"),
    ],
    "pains": [
        "奖励 = 4 个专家掩码（reg/hier/df/wire）的加权和，**权重是手工给定的**",
        "默认权重 reg 占 45% ⇒ 偏好「规整」，与「时序/线长」目标并不一致",
        "同一套权重套用到所有电路，缺少「按电路标定」的手段",
        "物理评估昂贵，多少次、放在哪，没有依据",
    ],
    "overview": [
        ["方向", "一句话做法", "结论（sb18，best）", "判定"],
        ["① 奖励口径", "step → global（终局 PPA 作奖励）", "272.5（−1.8%）", "有效·前提"],
        ["② 起点方向", "冻结 / warm / 方向 init 三种形态", "259.0–261.5（−4~−5%）", "最大杠杆"],
        ["③ 开局库", "一维旋钮 alpha + uniform 锚点", "端点已标定，中点待验", "工具"],
        ["④ 评估预算", "次数 / 密度 / 触发式可配置", "坏起点 17→25 次 −1.5%", "燃料"],
        ["⑤ 系数", "先验衰减 / 温度退火", "先验退火 +8.6M（有害）", "否"],
        ["⑥ 探针/位置", "500 轮探针定方向；评估前移", "净效应 ≈0 / ±0.5M", "否"],
    ],
    "directions": [
        {
            "no": "①",
            "title": "奖励口径：step → global",
            "why": "step 奖励与终局 PPA 不同尺度，外层「用 proxy 找相关」会变成循环论证",
            "method": [
                "新增 reward_granularity: global，用终局 HPWL/TNS/WNS 的秩归一化惩罚作奖励",
                "其余不变（同一 PPO、同一评估间隔），做成单变量对照",
                "四臂矩阵：{fixed, adaptive} × {step, global}",
            ],
            "result": [["臂", "best (M)"], ["fixed_step", "277.4"], ["fixed_global", "272.5"],
                       ["adaptive_step", "278.2"], ["adaptive_global", "268.9"]],
            "takeaway": "global 先赢 4.9M；更关键的是「权重可学」只在 global 下有效（step 下 +0.8M）",
        },
        {
            "no": "②",
            "title": "起点方向：冻结 / warm / 方向 init",
            "why": "同一权重向量有三种用法，先确认「方向本身」值多少，再谈自动学",
            "method": [
                "冻结：fixed 模式，权重写死（E10 网格 11 格搜索 df×hier）",
                "warm：把方向同时当开局权重与先验锚点（prior 0.25）",
                "init：方向当起点，但正常学习（17 次评估）",
            ],
            "result": [["形态", "best (M)", "n"], ["E10 冻结 df.50/h.20", "260.3", "3"],
                       ["H2 warm（df+hier）", "259.0", "3"], ["方向 init@17", "261.5", "5"],
                       ["uniform（无方向对照）", "264.6", "3"], ["EXPlace 原始权重", "272.6", "3"]],
            "takeaway": "三种形态互证 −4~−5%；对 uniform 仍有 −1.2%~−2.2%，说明「选对方向」独立成立",
        },
        {
            "no": "③",
            "title": "开局库：一维旋钮 alpha",
            "why": "方向一旦可标定，就需要一个可复用、可检查、跨电路不串味的接口",
            "method": [
                "opening_weights(alpha, path)：单纯形上的仿射插值，sum=1 自动保证",
                "path=df（alpha=0 reg-heavy）与 path=uniform（alpha=0 无偏向对照）",
                "hier_borrowed 显式记录「为满足 reg 下限从 hier 借走多少」，45 项单测",
            ],
            "result": [["alpha", "权重 (reg/hier/df/wire)", "状态"],
                       ["0.0 (uniform)", ".2375/.2375/.2375/.2375", "已测对照"],
                       ["0.5 (uniform)", ".169/.219/.369/.194", "在跑"],
                       ["1.0（两路径同）", ".10/.20/.50/.15", "已测冠军点"]],
            "takeaway": "接口已验收（alpha=1 与写死系数逐字节相同）；曲线只信端点，中点用于查单调",
        },
        {
            "no": "④",
            "title": "评估预算：次数 / 密度 / 触发式",
            "why": "外层学习器只能看到评估点，评估就是它的信息预算",
            "method": [
                "evaluation_interval（固定间隔）/ evaluation_schedule（显式 episode 表）",
                "evaluation_trigger：代理指标变化 >3% 才评，min 200 / max 600",
                "对照：8 / 12 / 14 / 15 / 25 / 30 / 60 次，以及前重后轻、中段密",
            ],
            "result": [["次数", "best (M)"], ["8", "281.8"], ["14（前重后轻）", "274.4"],
                       ["15（控制）", "268.9"], ["25（密集）", "264.8"], ["60", "267.2"]],
            "takeaway": "次数是「逃离坏起点」的燃料：坏起点 17→25 值 −1.5%，好起点已饱和；位置无效",
        },
        {
            "no": "⑤",
            "title": "系数：先验衰减与温度退火",
            "why": "两个系数看上去是缺陷（先验不衰减、softmax 太陡），先验证它们是「缺陷」还是「稳定器」",
            "method": [
                "reward_weight_prior_anneal_episodes：prior 在 N 个 episode 内线性 → 0",
                "reward_weight_temperature_start + anneal：温度 0.5 → 0.25 线性过渡",
                "静态温度扫描 0.10 / 0.25 / 0.50 / 1.00 作剂量对照",
            ],
            "result": [["实验", "best (M)", "判定"], ["先验退火", "272.0", "+8.6M 有害"],
                       ["温度退火", "264.3", "best 中性"], ["T=0.50 静态", "258.0", "噪声内"],
                       ["T=1.00 静态", "260.1", "噪声内"]],
            "takeaway": "先验是稳定器，不能拆；温度对 best 无剂量效应（只对 final 有一点用）",
        },
    ],
    "negatives": [
        ["被证否的方向", "做法", "结果", "为什么"],
        ["探针定方向（P 臂）", "500 轮 ev50 探针 → 迁移权重 → 3000 轮",
         "265.1 vs 同评估次数 264.8（+0.25M）", "10 次观测的秩相关与终态仅 0.40"],
        ["评估位置前移", "前重后轻 14 次 / 中段密 12 次", "274.4 / 272.3（更差）", "位置不是主导因素"],
        ["DAS-MP 宏簇细分", "按宏簇把 dataflow 拆成同簇/跨簇", "与 hier 掩码相关 0.88–1.00",
         "只是把 df 变成 hier，无新信号"],
        ["先验衰减", "prior 0.25 → 0", "272.0（+8.6M）", "失去稳定器后权重漂向 wire"],
    ],
    "summary": [
        "口径先对：global 是「权重可学」生效的前提（−1.8%）",
        "方向最值钱：−4~−5%（vs EXPlace），其中 −2.9% 只是「别让某个掩码主导」",
        "评估次数是燃料不是引擎；位置无效；触发式需要好代理",
        "系数不是自由旋钮：先验不能拆，温度对 best 无剂量效应",
    ],
    "future": [
        ["优先级", "事项", "成本", "判据"],
        ["1", "方向精调：df .55/.60、hier .40、wire 剂量（frozen，3 seed）", "6 格×3 seed ≈30 GPU·h",
         "赢过 258.9M 至少 1 sd"],
        ["2", "surrogate 触发式：用便宜评估换更多反馈", "3 seed", "省评估且不降 best"],
        ["3", "cell 级 dataflow（解析 85MB verilog / 55MB def）", "3–5 天", "与 hier 相关 <0.8"],
        ["4", "三电路一致性（sb18/sb1/sb3，每点 ≥5 seed）", "1 周", "方向收益跨电路同向"],
    ],
    "limits": [
        "主结论集中在 sb18；sb1 的 seed 波动 15–42M，只能配对比较",
        "权重在单纯形上（3 个自由度）⇒「df 值多少」与 reg 不可分离",
        "评测器脆弱：OpenTimer 在坏布局上会段错误",
    ],
}


def blank(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    f = s.background.fill
    f.solid()
    f.fore_color.rgb = BG
    return s


def box(slide, left, top, width, height, text, size=16, bold=False, color=ACCENT_D,
        align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = FONT
    return tb


def rect(slide, left, top, width, height, color, line=None, dashed=False):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top),
                                Inches(width), Inches(height))
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(1.25)
        if dashed:
            from pptx.enum.dml import MSO_LINE_DASH_STYLE
            sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    sh.shadow.inherit = False
    return sh


def title_bar(slide, text, sub=None):
    rect(slide, 0, 0, W, 0.9, BAND)
    box(slide, 0.45, 0.14, W - 1.0, 0.6, text, size=23, bold=True)
    rect(slide, 0.45, 0.84, 1.5, 0.05, ACCENT)
    if sub:
        box(slide, 0.45, 1.0, W - 1.0, 0.4, sub, size=12.5, color=GREY)


def footer(slide, page):
    box(slide, 0.45, H - 0.5, 9.0, 0.32, "创新实践答辩｜EXPlace 自适应奖励权重", size=9.5, color=ACCENT_L)
    box(slide, W - 1.2, H - 0.5, 0.75, 0.32, str(page), size=9.5, color=ACCENT_L,
        align=PP_ALIGN.RIGHT)


def bullets(slide, items, left, top, width, height, size=14.5, space=10):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        text, kind = (item if isinstance(item, tuple) else (item, None))
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space)
        r = p.add_run()
        r.text = "▪ " + text
        r.font.size = Pt(size)
        r.font.name = FONT
        r.font.color.rgb = GOOD if kind == "good" else BAD if kind == "bad" else ACCENT_D


def table(slide, rows, left, top, width, size=12, height=None):
    n_r, n_c = len(rows), len(rows[0])
    height = height or min(0.36 * n_r + 0.15, 4.6)
    shape = slide.shapes.add_table(n_r, n_c, Inches(left), Inches(top), Inches(width),
                                   Inches(height))
    tbl = shape.table
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = ""
            p = cell.text_frame.paragraphs[0]
            run = p.add_run()
            run.text = str(value)
            run.font.size = Pt(size)
            run.font.name = FONT
            if r == 0:
                run.font.bold = True
                run.font.color.rgb = WHITE
                cell.fill.solid()
                cell.fill.fore_color.rgb = ACCENT
            else:
                run.font.color.rgb = ACCENT_D
                if c == 0:
                    run.font.bold = True
                cell.fill.solid()
                cell.fill.fore_color.rgb = WHITE if r % 2 else BG
    return shape


def section(prs, code, title, sub, page):
    s = blank(prs)
    rect(s, 0, 2.3, W, 2.5, BAND)
    rect(s, 0, 2.3, 0.32, 2.5, ACCENT)
    box(s, 0.95, 2.5, 2.2, 1.0, code, size=46, bold=True, color=ACCENT_L)
    box(s, 2.65, 2.62, 9.4, 0.9, title, size=30, bold=True)
    box(s, 2.68, 3.6, 9.2, 0.6, sub, size=14.5, color=GREY)
    footer(s, page)


def direction_slide(prs, d, page):
    """一页 = 一个方向：为什么 → 方法 → 结果 → 小结。"""
    s = blank(prs)
    title_bar(s, f"{d['no']} {d['title']}", d["why"])
    box(s, 0.55, 1.5, 3.1, 0.35, "做法", size=12.5, bold=True, color=ACCENT)
    bullets(s, d["method"], left=0.55, top=1.82, width=6.3, height=3.4, size=13.5, space=9)
    box(s, 7.15, 1.5, 3.1, 0.35, "结果", size=12.5, bold=True, color=ACCENT)
    table(s, d["result"], left=7.15, top=1.82, width=5.6, size=12)
    rect(s, 0.55, 5.65, 12.2, 0.95, BAND)
    rect(s, 0.55, 5.65, 0.12, 0.95, ACCENT)
    box(s, 0.85, 5.78, 11.7, 0.7, "小结：" + d["takeaway"], size=14, bold=True)
    footer(s, page)


def build(out_path):
    c = CONTENT
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    page = 0

    # 1 封面
    s = blank(prs); page += 1
    rect(s, 0, 4.3, W, 3.2, BAND)
    rect(s, 0.9, 1.4, 0.16, 2.5, ACCENT)
    box(s, 1.35, 1.5, 11.2, 1.4, c["title"], size=40, bold=True)
    box(s, 1.38, 3.0, 11.0, 0.9, c["subtitle"], size=16.5, color=GREY)
    box(s, 1.38, 4.6, 11.0, 0.45, c["author"], size=15.5)
    box(s, 1.38, 5.1, 11.0, 0.45, c["org"], size=13.5, color=GREY)
    box(s, 1.38, 5.6, 11.0, 0.4, c["date"], size=12.5, color=ACCENT_L)

    # 2 目录（三部分）
    s = blank(prs); page += 1
    title_bar(s, "目录", "三部分：背景 → 方法·实验·结果 → 未来发展")
    for i, (code, title, sub) in enumerate(c["toc"]):
        top = 1.9 + i * 1.5
        rect(s, 0.8, top, 0.85, 0.85, ACCENT_L)
        box(s, 0.8, top + 0.13, 0.85, 0.6, code, size=20, bold=True, color=WHITE,
            align=PP_ALIGN.CENTER)
        box(s, 1.95, top + 0.05, 8.6, 0.5, title, size=21, bold=True)
        box(s, 1.97, top + 0.55, 8.6, 0.4, sub, size=13, color=GREY)
    footer(s, page)

    # 3 章节 01
    page += 1
    section(prs, "01", "研究背景与问题", "权重为什么需要「可标定」而不是「手写」", page)

    # 4 痛点
    s = blank(prs); page += 1
    title_bar(s, "研究背景：四个具体痛点")
    bullets(s, c["pains"], left=0.7, top=1.7, width=11.9, height=4.6, size=17, space=18)
    footer(s, page)

    # 5 总览：探索了哪些方向
    s = blank(prs); page += 1
    title_bar(s, "我们探索了哪些方向（一页看完）",
              "本项目是「多个小优化方向」的集合，所以后面每个方向一页：方法 + 结果 + 小结")
    table(s, c["overview"], left=0.55, top=1.65, width=12.2, size=11.5)
    footer(s, page)

    # 6 章节 02
    page += 1
    section(prs, "02", "方法 · 实验 · 结果",
            "方向多、每个方向只有一张小表 ⇒ 合并讲，每页闭环一次", page)

    # 7-11 五个方向
    for d in c["directions"]:
        page += 1
        direction_slide(prs, d, page)

    # 12 被证否的方向
    s = blank(prs); page += 1
    title_bar(s, "同样重要的：被我们证否的方向",
              "负结果避免后来者重复投入，也是方法学贡献")
    table(s, c["negatives"], left=0.55, top=1.7, width=12.2, size=11.5)
    footer(s, page)

    # 13 阶段小结
    s = blank(prs); page += 1
    title_bar(s, "阶段小结：四条结论 + 两条基线口径")
    for i, item in enumerate(c["summary"], 1):
        top = 1.65 + (i - 1) * 0.95
        rect(s, 0.6, top, 0.45, 0.45, ACCENT)
        box(s, 0.6, top + 0.05, 0.45, 0.35, str(i), size=14, bold=True, color=WHITE,
            align=PP_ALIGN.CENTER)
        box(s, 1.25, top - 0.02, 11.3, 0.8, item, size=15.5)
    rect(s, 0.6, 5.65, 12.1, 1.0, BAND)
    box(s, 0.85, 5.78, 11.6, 0.75,
        "口径：主指标 = mean best GP-HPWL（误差棒 1 sd）。对外报 Δ vs EXPlace，"
        "科学对照报 Δ vs uniform（无偏向开局）。", size=12.5, color=GREY)
    footer(s, page)

    # 14 章节 03
    page += 1
    section(prs, "03", "未来发展", "还能往哪走、代价多少、什么判据算成功", page)

    # 15 未来工作
    s = blank(prs); page += 1
    title_bar(s, "未来工作（按性价比排序）")
    table(s, c["future"], left=0.55, top=1.7, width=12.2, size=11.5)
    footer(s, page)

    # 16 局限
    s = blank(prs); page += 1
    title_bar(s, "局限：主动讲边界", "这些限制决定了上面结论的适用范围")
    bullets(s, c["limits"], left=0.7, top=1.8, width=11.9, height=3.6, size=16, space=20)
    footer(s, page)

    # 17 致谢
    s = blank(prs); page += 1
    rect(s, 0, 2.5, W, 2.4, BAND)
    box(s, 0, 2.75, W, 1.0, "谢谢！欢迎提问", size=40, bold=True, align=PP_ALIGN.CENTER)
    box(s, 0, 3.85, W, 0.6, "Q & A", size=20, color=ACCENT, align=PP_ALIGN.CENTER)
    box(s, 0.9, 5.4, 11.5, 1.0, "备用材料：附录页（全部臂排名 / 逐 seed 表）", size=13,
        color=GREY, align=PP_ALIGN.CENTER)

    # 18 附录
    s = blank(prs); page += 1
    title_bar(s, "附录：备用图表（按需插入）")
    for i, cap in enumerate(["备用 1：全部臂排名（含历史批次）",
                             "备用 2：逐 seed 结果表"]):
        left = 0.55 + i * 6.25
        rect(s, left, 1.7, 5.95, 4.5, WHITE, line=ACCENT_L, dashed=True)
        box(s, left + 0.25, 3.7, 5.45, 0.6, cap, size=14, bold=True, color=ACCENT,
            align=PP_ALIGN.CENTER)
    footer(s, page)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    prs.save(out_path)
    return out_path, page


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".local/创新实践/创新实践.pptx")
    args = ap.parse_args()
    path, pages = build(args.out)
    print(f"wrote {path} ({pages} slides, three-part)")


if __name__ == "__main__":
    main()
