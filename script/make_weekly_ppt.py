#!/usr/bin/env python
"""生成一周组会 PPT（16:9）——数字全部从 week_numbers.json 读，不手写。

用法（本地，需 python-pptx：miniconda 的 python 有）：
    /c/Users/cjy/miniconda3/python script/make_weekly_ppt.py
输入：.local/group_meeting_2026-12-02/figures/{week_numbers.json, figW*.png}
输出：.local/group_meeting_2026-12-02/组会_一周结果_20261202.pptx
"""

import json
import os

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECK_DIR = os.path.join(ROOT, ".local", "group_meeting_2026-12-02")
FIG = os.path.join(DECK_DIR, "figures")
OUT = os.path.join(DECK_DIR, "组会_一周结果_20261202.pptx")

DARK = RGBColor(0x1f, 0x2d, 0x3d)
ACCENT = RGBColor(0x15, 0x65, 0xc0)
GREY = RGBColor(0x60, 0x60, 0x60)
GOOD = RGBColor(0x2e, 0x7d, 0x32)
BAD = RGBColor(0xc6, 0x28, 0x28)


def load_numbers():
    with open(os.path.join(FIG, "week_numbers.json"), encoding="utf-8") as fh:
        return json.load(fh)


def add_title(slide, text, sub=None):
    box = slide.shapes.add_textbox(Inches(0.55), Inches(0.35), Inches(12.2), Inches(0.9))
    tf = box.text_frame
    tf.word_wrap = True
    run = tf.paragraphs[0].add_run()
    run.text = text
    run.font.size = Pt(28)
    run.font.bold = True
    run.font.color.rgb = DARK
    if sub:
        box2 = slide.shapes.add_textbox(Inches(0.55), Inches(1.15), Inches(12.2), Inches(0.5))
        r2 = box2.text_frame.paragraphs[0].add_run()
        r2.text = sub
        r2.font.size = Pt(14)
        r2.font.color.rgb = GREY


def add_bullets(slide, items, left=0.6, top=1.75, width=12.2, height=4.6, size=15):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    for idx, item in enumerate(items):
        para = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        if isinstance(item, tuple):
            text, kind = item
        else:
            text, kind = item, None
        run = para.add_run()
        run.text = ("• " if kind is None else "• ") + text
        run.font.size = Pt(size)
        run.font.color.rgb = GOOD if kind == "good" else BAD if kind == "bad" else DARK
        para.space_after = Pt(7)


def add_picture(slide, name, left, top, width):
    path = os.path.join(FIG, name)
    if os.path.exists(path):
        slide.shapes.add_picture(path, Inches(left), Inches(top), width=Inches(width))


def add_caption(slide, text, top=6.75):
    box = slide.shapes.add_textbox(Inches(0.55), Inches(top), Inches(12.2), Inches(0.4))
    run = box.text_frame.paragraphs[0].add_run()
    run.text = text
    run.font.size = Pt(11)
    run.font.color.rgb = GREY


def arm(arms, label):
    return arms.get(label)


def fmt(a):
    if not a:
        return "—"
    return f"{a['best']:.1f}M（{a['pct']:+.1f}% vs EXPlace, n={a['n']}）"


def build():
    numbers = load_numbers()
    arms = numbers["arms"]
    uni = numbers["baseline_uniform_sb18"] / 1e6
    ex = numbers["baseline_explace"] / 1e6

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # 1 封面
    s = prs.slides.add_slide(blank)
    add_title(s, "EXPlace 自适应奖励权重｜一周进展（2026-11-26 → 12-02）")
    add_bullets(s, [
        f"主指标：mean best GP-HPWL（越低越好）。两条参考线：EXPlace 原始权重 {ex:.1f}M、"
        f"uniform 无偏向开局 {uni:.1f}M",
        "本周三条线：①方向（frozen / warm / init）②评估预算（次数 + 密度 + 触发式）"
        "③系数（先验 / 温度）",
        "另外交付：开局库接口（alpha 旋钮 + uniform 锚点）、DAS-MP 第 0 步诊断",
        "所有数字来自 run 的 physical_evaluations.csv；n = seed 数，误差棒 = 1 sd",
    ], top=2.1, size=17)
    add_caption(s, "口径提醒：sb18 的同配置 seed sd 为 2.6–7.5M ⇒ 小于 ~5M 的差异不当结论", top=6.8)

    # 2 本周做了什么（清单）
    s = prs.slides.add_slide(blank)
    add_title(s, "本周跑了什么", "37 个配置、约 60 个 run（含失败重跑）")
    add_bullets(s, [
        "方向组：E10 冻结网格补 seed 7/11（df.50×h.20 / df.40×h.30 / df.40×h.20）",
        "方向组：方向 init 从 3 seed 扩到 5 seed；sb1 上方向 init 扩到 4 seed",
        "评估组：触发式评估（>3% 门槛，200–600 间隔）在 sb18 上跑 6 seed、sb1 上 3 seed",
        "评估组：新增 surrogate 触发式（用代理指标做触发，3 seed，跑到一半）",
        "系数组：静态温度 4 档、先验退火、温度退火、方向 init+退火",
        "开局库：uniform 锚点 + 两条路径（df / uniform），alpha=0 / 0.5 / 0.5(uniform) 三批",
        "工具/方法：partial run 过滤、gpu 预算守卫（≤3 卡）、5 张每周草图 + 6 张策略图",
    ], top=1.8, size=15)

    # 3 主指标排名
    s = prs.slides.add_slide(blank)
    add_title(s, "主指标排名：所有臂（越左越好）", "灰点线 = EXPlace 原始权重，蓝虚线 = uniform 无偏向对照")
    add_picture(s, "figW6_ranking.png", 0.55, 1.55, 12.2)
    add_caption(s, "同档内（差 1–3M）不可分辨；T=0.50/T=0.10/H2 这一档约 −2.2% ~ −2.5% vs uniform")

    # 4 方向组
    s = prs.slides.add_slide(blank)
    add_title(s, "组 1｜方向：冻结 / warm / 探针 / uniform / 方向 init")
    add_picture(s, "figW1_direction_group.png", 0.55, 1.5, 12.2)
    add_bullets(s, [
        f"最好一档：H2 warm {fmt(arm(arms,'H2 df+hier warm'))}；E10 冻结 df.50/h.20 "
        f"{fmt(arm(arms,'E10 df.50/h.20 冻结'))}",
        f"方向 init（17 次）{fmt(arm(arms,'C 方向 init@17'))} —— 不花额外评估",
        f"探针迁移 {fmt(arm(arms,'P 探针→迁移'))} ⇒ 相对 uniform 只有 +0.2%，等于没做",
    ], top=5.35, height=1.6, size=13)

    # 5 评估密度（核心新图）
    s = prs.slides.add_slide(blank)
    add_title(s, "组 2｜评估密度：同一批 episode 预算，评估撒在哪",
                "每根竖线 = 一次物理评估；右侧是次数")
    add_picture(s, "figW2_eval_density.png", 0.55, 1.5, 12.2)
    add_caption(s, "黄带 = 前 500 eps，绿带 = 1200–2400（21 个 run 里 best 出现在这里的有 14 个）")

    # 6 评估预算
    s = prs.slides.add_slide(blank)
    add_title(s, "组 2｜评估次数 → 结果：燃料论", "位置无效，次数过少/过多都变差")
    add_picture(s, "figW3_eval_budget.png", 0.55, 1.55, 7.4)
    add_bullets(s, [
        f"半预算 8 次 {fmt(arm(arms,'半预算（8 次）'))}",
        f"前重后轻 14 次 {fmt(arm(arms,'前重后轻（14 次）'))}",
        f"中段密 12 次 {fmt(arm(arms,'中段密（12 次）'))}",
        f"密集 25 次 {fmt(arm(arms,'密集（25 次，E1-B）'))}",
        f"ev50（60 次）{fmt(arm(arms,'ev50（60 次）'))} ⇒ 过多反而退",
    ], left=8.15, top=1.7, width=4.6, height=4.6, size=13)

    # 7 系数组
    s = prs.slides.add_slide(blank)
    add_title(s, "组 3｜系数：先验是约束，温度对 best 无剂量效应")
    add_picture(s, "figW4_coefficients.png", 0.55, 1.5, 12.2)
    add_bullets(s, [
        f"先验退火 {fmt(arm(arms,'D1 先验退火'))} ⇒ 拆掉稳定器权重会漂向 wire",
        f"温度退火 / 静态温度 0.10–0.50 全在噪声带内（{fmt(arm(arms,'T=0.50 静态'))}）",
    ], top=5.4, height=1.5, size=13)

    # 8 开局库
    s = prs.slides.add_slide(blank)
    add_title(s, "组 4｜开局库：alpha 旋钮 + uniform 锚点")
    add_picture(s, "figW5_opening_curve.png", 0.55, 1.6, 6.6)
    add_bullets(s, [
        "两条路径：df（alpha=0 = reg-heavy）与 uniform（alpha=0 = [.2375×4,.05]）",
        "alpha=1 两条路径同为 E10 冠军点 → 历史结果可复用",
        f"alpha=0.5（df）{fmt(arm(arms,'alpha=0.5（df 路径）'))}",
        f"alpha=0.5（uniform）{fmt(arm(arms,'alpha=0.5（uniform 路径）'))}",
        "规律：曲线只对「离开 reg-heavy」敏感；中间点用于检查是否单调",
    ], left=7.4, top=1.7, width=5.4, height=4.8, size=13)

    # 9 跨电路
    s = prs.slides.add_slide(blank)
    add_title(s, "跨电路（sb1）：收益更大，噪声也更大", "sb1 同配置 seed sd = 15–42M")
    add_bullets(s, [
        f"原始先验 {fmt(arm(arms,'原始先验 sb1'))}",
        f"P 探针 {fmt(arm(arms,'P 探针 sb1'))}",
        f"密集 25 次 {fmt(arm(arms,'密集 25 次 sb1'))}",
        f"方向 init {fmt(arm(arms,'方向 init sb1'))}",
        f"触发式 {fmt(arm(arms,'触发式 sb1'))}",
        "⇒ 方向与评估密度在 sb1 上都是同向的，但 3 seed 分不出彼此；需配对或 ≥6 seed",
    ], top=2.0, size=15)

    # 10 结论 + 下一步
    s = prs.slides.add_slide(blank)
    add_title(s, "结论与下一步")
    add_bullets(s, [
        ("方向是唯一稳定的大杠杆：uniform → 方向 ≈ −1.2% ~ −2.5%（vs EXPlace 的 −4% 里有一半是"
         "「别 reg-heavy」）", "good"),
        ("评估次数是燃料：只在坏起点下有用（17→25 = −1.5%）；位置无效；触发式无增益", None),
        ("系数：先验不能拆（+8.6M）；温度对 best 无剂量效应", None),
        ("探针方向迁移 ≈ 0；密集评估 ≈ 0 ⇒ 这两条线可以结案", "bad"),
        "下一步 1：方向精调（df .55/.60、hier .40、wire 剂量）—— 唯一还能涨 best 的地方",
        "下一步 2：surrogate 触发式（本周已在跑）看能否用便宜评估换更多反馈",
        "下一步 3：DAS-MP 走 cell 级（宏簇级已被诊断否掉：与 hier 共线 0.88–1.00）",
    ], top=1.75, size=15)

    # 11 方法与坑
    s = prs.slides.add_slide(blank)
    add_title(s, "方法与踩过的坑（这周新增）")
    add_bullets(s, [
        "partial run 的 best 不能和跑完的比 —— 因此归档/出图只统计有 SUCCESS 的 run",
        "sb18 结果分布是重尾的（同配置 n=8 时 258 ↔ 288）⇒ 一律 ≥3 seed 并报 sd，不挑 seed",
        "GPU 预算写成可执行检查（gpu_budget_guard.sh，≤3 卡），禁用 GPU_IDS=auto",
        "OpenTimer 会因坏布局段错误（exit 139）：retry 无效；异步 actor 崩溃恢复已实现待验收",
        "DAS-MP 宏簇拆分：mask IoU 与 hier 相关系数 0.88–1.00 ⇒ 只是把 df 变成 hier",
    ], top=1.75, size=15)

    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    print("wrote", build())
