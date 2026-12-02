#!/usr/bin/env python
"""生成「创新实践」答辩 deck 的 **.pptd + pages/*.page**（再由 render_pptd.py 渲染成 pptx）。

为什么这样做：每页 = 一个小的 YAML 文件，改字/改表/换图都只动那一页，避免直接改 pptx。

三部分结构（按最新讨论）：
  01 研究背景     二维宏排布问题 → PPA 与我们的代理 → EXPlace 方法（四掩码 + 混合式）→ 局限
  02 方法·实验·结果 每个优化方向一页：方法 + 结果 + 小结（方向多，合并讲）
  03 未来发展     占位（等你想好再填）

用法：
    python script/build_innovation_deck.py            # 写 .local/创新实践/deck_mine/
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --out .local/创新实践/创新实践.pptx
"""

import argparse
import os
import shutil

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
SRC_MEDIA = os.path.join(ROOT, ".local", "创新实践", "deck", "media")

W, H = 960, 540
TITLE_BOX = [40, 24, 800, 36]
BODY_LEFT = [48, 100, 560, 380]
BODY_RIGHT = [620, 100, 300, 380]

THEME = {
    "version": "v3",
    "title": "创新实践答辩｜EXPlace 自适应奖励权重",
    "size": [W, H],
    "theme": {
        "colors": {"primary": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
                   "xlight": "#DEEBF7", "bg": "#F4F9FD", "text": "#262626",
                   "gray": "#595959", "red": "#C00000", "green": "#2E7D32"},
        "textStyles": {
            "pageTitle": {"fontSize": 24, "bold": True, "color": "$primary", "fontFamily": "微软雅黑"},
            "body": {"fontSize": 13, "color": "$text", "lineHeight": 1.5, "fontFamily": "微软雅黑"},
            "small": {"fontSize": 10, "color": "$gray", "fontFamily": "微软雅黑"},
        },
        "tableStyles": {"default": {
            "cellStyle": {"fontSize": 15, "color": "$text", "align": ["center", "middle"]},
            "firstRowStyle": {"fill": {"type": "solid", "color": "$primary"},
                              "color": "#FFFFFF", "bold": True}}},
    },
}


# ---------------------------------------------------------------- 元素简写
def txt(eid, bounds, text, style="body", **kw):
    content = {"style": f"${style}" if style else None, "text": text}
    content.update({k: v for k, v in kw.items() if v is not None})
    if not content["style"]:
        content.pop("style")
    return {"elementId": eid, "elementType": "text", "bounds": bounds, "content": content}


def rect(eid, bounds, color, shape="rect"):
    return {"elementId": eid, "elementType": "shape", "bounds": bounds,
            "shapeName": shape, "fill": {"type": "solid", "color": color}}


def head(title, subtitle=None):
    """旧版主题：整条浅蓝页眉 + 深蓝粗标题 + 主色下划线（视觉沿用
    创新实践_改动前备份_20261202_1932.pptx，只是坐标换算到 960×540）。"""
    els = [rect("head-band", [0, 0, 960, 74], "$xlight"),
           txt("title", [42, 12, 860, 40], title, None, fontSize=29, bold=True, color="$primary"),
           rect("bar-thick", [42, 62, 140, 5], "$mid")]
    if subtitle:
        els.append(txt("subtitle", [44, 78, 872, 22], subtitle, None, fontSize=13.5, color="$gray"))
    return els


def bullets(eid, bounds, lines, size=13, line_height=1.6):
    body = "".join(f"<p>{line}</p>" for line in lines)
    return txt(eid, bounds, body, "body", fontSize=size, lineHeight=line_height)


def band(eid, bounds, text, color="$xlight", bar="$mid"):
    return [rect(f"{eid}-bg", bounds, color),
            rect(f"{eid}-bar", [bounds[0], bounds[1], 6, bounds[3]], bar),
            txt(f"{eid}-t", [bounds[0] + 18, bounds[1] + 9, bounds[2] - 28, bounds[3] - 16],
                text, None, fontSize=13, bold=True, color="$primary")]


def table(eid, bounds, header, rows, widths, size=12):
    data = [[{"text": h} for h in header]]
    for row in rows:
        data.append([{"text": str(c)} if not isinstance(c, dict) else c for c in row])
    return {"elementId": eid, "elementType": "table", "bounds": bounds,
            "columnWidths": widths,
            "rowHeights": [1.0 / len(data)] * len(data),
            "style": "$default", "rows": data}


def image(eid, bounds, src):
    return {"elementId": eid, "elementType": "image", "bounds": bounds,
            "src": f"media/{src}", "fit": {"mode": "contain"}}


def foot(page_no):
    return [txt("footer-l", [40, 500, 460, 18],
                "创新实践答辩｜EXPlace 自适应奖励权重", None, fontSize=12, color="$light"),
            txt("footer-r", [876, 500, 44, 18], str(page_no), None, fontSize=12,
                color="$light", align=["right", "top"])]


_PAGE_NO = [0]


def page(els, page_no=None, bg="$bg"):
    """页码自动递增：插入/删除页面时不需要手工重编号。"""
    _PAGE_NO[0] += 1
    return {"pageType": "content", "background": {"type": "solid", "color": bg},
            "elements": els + foot(_PAGE_NO[0])}


def chapter(code, title, sub, page_no=None):
    """旧版主题的章节页：整条色带 + 左侧主色竖条 + 超大浅蓝序号。"""
    return page([rect("band", [0, 226, W, 240], "$xlight"),
                 rect("bar", [0, 226, 31, 240], "$mid"),
                 txt("num", [92, 250, 200, 100], code, None, fontSize=60, bold=True, color="$light"),
                 txt("t", [254, 262, 640, 70], title, None, fontSize=38, bold=True, color="$primary"),
                 txt("s", [257, 330, 660, 40], sub, None, fontSize=18, color="$gray")])


# ---------------------------------------------------------------- 内容
def build_pages():
    pages = []

    # 1 封面
    pages.append(page([
        rect("c1", [700, -120, 420, 420], "#FFFFFF10", "ellipse"),
        rect("c2", [-140, 380, 320, 320], "#FFFFFF0A", "ellipse"),
        txt("t", [70, 130, 800, 90], "EXPlace 自适应奖励权重的创新实践", None,
            fontSize=38, bold=True, color="$primary"),
        txt("s", [72, 226, 800, 70],
            "把手工给定的四个专家掩码权重，变成可学习、可标定、可复用的奖励设计", None,
            fontSize=16, color="$gray", lineHeight=1.4),
        txt("a", [72, 400, 700, 24], "汇报人：___　　指导教师：___", None, fontSize=14, color="$text"),
        txt("o", [72, 430, 700, 22], "___ 大学　___ 学院　___ 实验室", None, fontSize=12, color="$gray"),
        txt("d", [72, 460, 700, 22], "2026-12-__", None, fontSize=12, color="$light")], 1))

    # 2 目录
    toc = [("01", "研究背景", "二维宏排布、PPA 与代理评估、EXPlace 的四掩码方法及其局限"),
           ("02", "方法 · 实验 · 结果", "每个优化方向一页：方法 + 结果 + 小结"),
           ("03", "未来发展", "还能往哪走、代价多少（占位）")]
    els = head("目录")
    for i, (code, title, sub) in enumerate(toc):
        top = 120 + i * 118
        els += [rect(f"n{i}", [70, top, 54, 54], "$light"), rect(f"n{i}b", [70, top, 54, 54], "$light"),
                txt(f"n{i}t", [70, top + 12, 54, 30], code, None, fontSize=18, bold=True,
                    color="#FFFFFF", align=["center", "top"]),
                txt(f"h{i}", [146, top + 2, 700, 26], title, None, fontSize=20, bold=True,
                    color="$primary"),
                txt(f"s{i}", [148, top + 32, 700, 24], sub, None, fontSize=12, color="$gray")]
    pages.append(page(els, 2))

    # 3 章节 01
    pages.append(chapter("01", "研究背景", "为什么「权重」需要可标定，而不是手写", 3))

    # 4 二维宏排布问题
    els = head("二维宏单元排布：问题本身很难",
               "把几百个尺寸各异的宏放到芯片上，约束多、搜索空间巨大、目标昂贵")
    els += [table("tbl", [48, 110, 430, 300],
                  ["要素", "内容"],
                  [["决策", "每个宏的 (x, y)，共 2N 维离散搜索"],
                   ["约束", "不重叠、不越界、端口/布线资源"],
                   ["目标", "HPWL / 时序（TNS、WNS）/ 可布线性"],
                   ["难点", "NP-hard；模拟退火/解析法各有取舍"],
                   ["本工作", "强化学习逐宏放置（EXPlace 路线）"]],
                  [0.28, 0.72], size=12)]
    els += [bullets("b", [500, 110, 420, 380], [
        "<strong>顺序决策</strong>：一次放一个宏，后放的宏要避开已放的宏——天然是 MDP。",
        "<strong>奖励最难设计</strong>：一个宏放得好不好，要到最终 PPA 才知道（延迟回报）。",
        "<strong>专家经验</strong>：人们总结了几类代理指标（规整性、层次、数据流、线长），"
        "但<strong>各自占多少分量</strong>一直靠手调。",
        "<span style='color:$mid'><strong>本文的切入点</strong></span>：不动策略网络，只研究"
        "<strong>「这些代理指标该怎么加权」</strong>。"], size=12.5)]
    pages.append(page(els, 4))

    # 5 PPA 是什么（三分量 + 强耦合）
    els = head("PPA：芯片设计里最核心的一组多维指标",
               "Power / Performance / Area 三者相互制约，不是一个能单独最优的标量")
    cards = [
        ("Power 功耗", "$red", [
            "动态：翻转开关功耗 + 短路功耗",
            "静态：亚阈值/栅/结漏电",
            "峰值 vs 平均：影响电源网络与散热",
            "能效：每操作/每任务能量",
            "电源完整性：IR drop、动态压降"]),
        ("Performance 性能", "$mid", [
            "时序：setup/hold 裕量、关键路径延迟",
            "最高频率 Fmax",
            "吞吐/带宽/延迟（CPI）",
            "不同 PVT 角下的裕量",
            "（处理器/加速器：IPC、QoS、实时性）"]),
        ("Area 面积", "$green", [
            "逻辑面积：标准单元/组合时序逻辑",
            "存储面积：SRAM、寄存器堆、cache",
            "模拟/IO/电源管理面积",
            "布线资源与拥塞",
            "die 面积、利用率、封装成本"]),
    ]
    for i, (title, color, items) in enumerate(cards):
        left = 40 + i * 300
        els += [rect(f"c{i}", [left, 104, 280, 34], "$xlight"),
                rect(f"c{i}b", [left, 104, 6, 34], color),
                txt(f"c{i}t", [left + 16, 112, 250, 22], title, None, fontSize=14,
                    bold=True, color="$primary"),
                bullets(f"c{i}l", [left + 10, 146, 262, 220],
                        [" " + it for it in items], size=11, line_height=1.45)]
    els += band("couple", [40, 386, 880, 76],
                "三者强耦合：提频 ↔ 面积与功耗上升；降功耗 ↔ 性能下降；缩面积 ↔ 布线与时序变差。<br/>"
                "所以工程上只能<strong>按目标加权权衡</strong>——这正是本工作关心的"
                "「奖励该怎么加权」的上游问题。")
    pages.append(page(els))

    # 6 OpenROAD 产出什么 + 为什么训练里只能用代理
    els = head("OpenROAD 产出什么，为什么训练里只能用「代理」",
               "全流程精确但慢；训练每 200 轮就要评一次")
    els += [table("tbl", [40, 104, 470, 268],
                  ["OpenROAD 产物", "内容"],
                  [["GDSII / DEF", "可流片版图；单元/宏坐标、布线、IO"],
                   ["时序报告", "report_wns / report_tns（性能是否达标）"],
                   ["功耗报告", "report_power：内部/开关/漏电分解"],
                   ["面积报告", "report_design_area（层次化面积）"],
                   ["SPEF", "布线后寄生 RC，签核级时序/功耗的前提"],
                   ["ODB", "OpenDB 数据库，可续跑与调试"]],
                  [0.30, 0.70], size=11)]
    els += [txt("why", [530, 104, 390, 24], "为什么训练里不能用它", None, fontSize=13,
                bold=True, color="$primary")]
    els += [bullets("b", [530, 134, 390, 150], [
        "全流程（综合→布局→CTS→布线→签核）是<strong>分钟~小时级</strong>；"
        "而训练每 200 轮就要一次反馈。",
        "因此本工作用 <span style='color:$mid'>DREAMPlace + OpenTimer</span>："
        "秒级给出 GP-HPWL 与 TNS/WNS。"], size=11.5)]
    els += [table("tbl2", [530, 292, 390, 168],
                  ["PPA 分量", "我们的代理是否覆盖"],
                  [["Performance 时序", "✅ TNS / WNS（OpenTimer）"],
                   ["Area — 布线侧", "🔶 GP-HPWL（线长代理，非面积）"],
                   ["Power 功耗", "❌ 未建模"]],
                  [0.42, 0.58], size=11)]
    els += band("caveat", [40, 392, 880, 68],
                "<strong>诚实声明</strong>：本文说的「PPA」只覆盖 <strong>性能（TNS/WNS）"
                "＋线长（HPWL）</strong>，功耗与真实面积未建模；所有结论都应理解为"
                "「时序/线长意义上的布局质量」。")
    pages.append(page(els))

    # 6 EXPlace 方法
    els = head("基线方法：EXPlace（ICLR 2026）四个专家掩码",
               "reward = 四个掩码代价的加权和；权重是手写的常数")
    els += [image("fig", [40, 96, 470, 340], "figB2_explace_method.png")]
    els += [txt("f", [40, 440, 470, 60],
                "EXPlace Figure：dataflow 驱动的宏排布流程（预处理 → 掩码 → PPO 放置 → 评估）",
                None, fontSize=10, color="$gray", lineHeight=1.3)]
    els += [bullets("b", [530, 100, 390, 250], [
        "<strong>四个专家掩码</strong>（每步都在 grid 上有一张场）：",
        "　▪ <span style='color:$green'>reg</span>：规整/对齐偏好",
        "　▪ <span style='color:$mid'>hier</span>：靠近同簇宏（层次结构）",
        "　▪ <span style='color:$red'>df</span>：dataflow 加权距离",
        "　▪ wire：连线的线长估计",
        "（另有 port 固定 0.05，不参与学习）"], size=12)]
    els += band("mix", [530, 358, 390, 74],
                "reward = Σ wᵢ·(−costᵢ)，w = [0.45, 0.20, 0.15, 0.15]<br/>"
                "四个 w 由人工给定，训练全程不变")
    pages.append(page(els, 6))

    # 7 mask 场与取值分布（留图位）
    els = head("四个掩码长什么样、取值范围差多少",
               "同一步骤里四张 mask 的形态与数值分布差异巨大——这正是「加权」难的原因")
    els += [rect("slot1", [48, 106, 420, 200], "$bg"), rect("slot2", [488, 106, 420, 200], "$bg"),
            txt("slot1t", [60, 190, 396, 40], "图位：四张 mask 场（同一宏、同一步）", None,
                fontSize=12, color="$mid", align=["center", "top"]),
            txt("slot2t", [500, 190, 396, 40], "图位：四个 mask 取值的分布（对数轴）", None,
                fontSize=12, color="$mid", align=["center", "top"])]
    els += [bullets("b", [48, 320, 860, 180], [
        "<strong>量纲差异</strong>：reg 是格子对齐单位、df 是加权距离、wire 是 HPWL 量级——"
        "四者<strong>不可直接相加</strong>，必须先归一化/秩化。",
        "<strong>形态差异</strong>：reg 近乎静态（只与宏尺寸有关），df/hier 依赖已放宏，"
        "wire 依赖网络拓扑——同一套系数在不同宏上含义不同。",
        "<span style='color:$gray'>（这两张图由 place_env 导出，脚本见 script/plot_mask_fields.py）</span>"],
        size=12.5)]
    pages.append(page(els, 7))

    # 8 局限
    els = head("EXPlace 的局限：四个权重是「常数」")
    els += [table("tbl", [48, 108, 430, 280],
                  ["局限", "后果"],
                  [["权重手写（reg 占 45%）", "天然偏向规整，可能牺牲时序"],
                   ["同一套权重用于所有电路", "难电路上表现明显更差"],
                   ["评估间隔固定（如 200 轮）", "评估次数/位置没有依据"],
                   ["系数也固定（先验/温度）", "早期噪声会长期影响权重"]],
                  [0.46, 0.54], size=12)]
    els += [bullets("b", [500, 108, 420, 380], [
        "<strong>核心问题</strong>：把一个<strong>超参数</strong>（4 个权重）当成了常数。",
        "而它能决定的东西很多：奖励地形、探索方向、最终 PPA。",
        "<span style='color:$mid'><strong>我们做什么</strong></span>：把权重从「常数」变成"
        "<strong>可标定（开局）+ 可更新（外层）</strong>，并把评估预算/系数也纳入可控范围。"],
        size=12.5)]
    pages.append(page(els, 8))

    # 9 章节 02
    pages.append(chapter("02", "方法 · 实验 · 结果",
                         "方向多、每个方向只有一张小表 ⇒ 合并讲，每页闭环一次", 9))

    # 10 总览
    els = head("我们探索了哪些方向（一页看完）",
               "左边是「改了什么」，右边是结果与判定；后 5 页逐个展开")
    els += [table("tbl", [40, 104, 880, 360],
                  ["方向", "改动", "结果（sb18, best）", "判定"],
                  [["① 奖励口径", "step → global（终局 PPA）", "272.5（−1.8%）", "有效·前提"],
                   ["② 外层自适应", "四权重由秩相关在线更新", "268.9（−3.1% vs 原权重）", "有效"],
                   ["③ 起点方向", "init / warm / 冻结三形态", "259.0–261.5（−4~−5%）", "最大杠杆"],
                   ["④ 开局库", "一维旋钮 α + uniform 锚点", "端点已标定，中点待验", "工具"],
                   ["⑤ 评估预算", "次数/密度/触发式可配置", "坏起点 17→25 次 −1.5%", "燃料"],
                   ["⑥ 系数退火", "先验衰减 / 温度退火", "先验 +8.6M（有害）", "否"]],
                  [0.17, 0.36, 0.31, 0.16], size=11.5)]
    pages.append(page(els, 10))

    # 11 奖励口径
    els = head("① 奖励口径：step → global",
               "先解决「奖励在什么尺度上给」，否则外层的相关性无从谈起")
    els += [bullets("b", [48, 104, 430, 330], [
        "<strong>做法</strong>：新增 <span style='color:$mid'>reward_granularity: global</span>，"
        "每步不再给奖励，只在 episode 结束时给出（含终局 PPA 的秩归一化惩罚）。",
        "<strong>其余不变</strong>（同一 PPO、同一评估间隔）⇒ 单变量对照。",
        "<strong>为什么必须先改</strong>：step 奖励本身就是掩码加权和，外层再用掩码去和它求相关，"
        "等于<strong>循环论证</strong>。",
        "<span style='color:$gray'>注：秩归一化只作为外层学习器的细节算法，不单独作为方法论。</span>"],
        size=12.5)]
    els += [table("tbl", [500, 120, 400, 180],
                  ["臂", "best (M)"],
                  [["fixed_step", "277.4"], ["fixed_global", "272.5"],
                   ["adaptive_step", "278.2"], ["adaptive_global", "268.9"]],
                  [0.55, 0.45], size=12)]
    els += band("sum", [500, 330, 400, 90],
                "global 先赢 4.9M；<br/>更关键：<strong>自适应只在 global 下有效</strong>"
                "（step 下反而 +0.8M）")
    pages.append(page(els, 11))

    # 12 外层自适应（路径对比）
    els = head("② 外层自适应：四权重怎么被更新",
               "不是 RL：没有策略网络、没有奖励；只有 4 个标量被公式推着走")
    els += [table("tbl", [44, 104, 440, 210],
                  ["", "EXPlace 原路径", "我们改后"],
                  [["奖励", "step 加权和", "global（终局）"],
                   ["权重", "常数，人工给定", "每 200 轮更新一次"],
                   ["信号", "无", "Spearman(掩码代价, PPA 惩罚)"],
                   ["实现", "—", "clip→softmax(T)→混先验→EMA(0.25)"]],
                  [0.16, 0.42, 0.42], size=11.5)]
    els += [bullets("b", [44, 330, 440, 170], [
        "<strong>秩归一化</strong>（HPWL/TNS/WNS 各按秩再加权）是这条链的<strong>细节</strong>："
        "否则 HPWL(~1e8) 会碾压 WNS(~1e1)。",
        "实测：这个外层让 272.5 → 268.9（−1.3%），并且是后面所有「方向」结论的载体。"],
        size=12)]
    els += [image("fig", [500, 100, 400, 300], "figW1_direction_group.png")]
    els += [txt("cap", [500, 404, 400, 40],
                "不同「起点方向」的最终 best（误差棒 = 1 sd）", None, fontSize=10, color="$gray",
                align=["center", "top"])]
    pages.append(page(els, 12))

    # 13 方向性（雷达）
    els = head("③ 电路间的方向性：相关性分析", "同一个掩码在不同电路上的符号可以相反")
    els += [{"elementId": "radar", "elementType": "chart", "bounds": [30, 96, 400, 370],
             "data": {"cols": ["方向", "superblue18", "superblue1"],
                      "rows": [["reg", -0.15, -0.26], ["hier", 0.14, 0.31],
                               ["df", 0.70, 0.34], ["wire", 0.33, 0.12]]},
             "series": [{"type": "radar", "encode": {"category": "方向", "y": "superblue18"},
                         "name": "superblue18", "lineColor": "$mid"},
                        {"type": "radar", "encode": {"category": "方向", "y": "superblue1"},
                         "name": "superblue1", "lineColor": "$light"}],
             "spokeAxis": {"min": -1, "max": 1, "label": {"fontSize": 10}},
             "legend": {"position": "bottom", "fontSize": 11}}]
    els += [txt("note", [40, 470, 380, 24],
                "各 mask 代价与 PPA 改善的 Spearman 相关（逐 seed 均值）", None,
                fontSize=9.5, color="$gray", align=["center", "top"])]
    els += [bullets("b", [460, 100, 460, 380], [
        "<strong>df 是唯一跨电路一致为正的方向</strong>：sb18 +0.70、sb1 +0.34 ⇒ 提高 df 总有益。",
        "<strong>reg 符号随电路翻转</strong>：sb18 −0.15、sb1 −0.26 ⇒ 默认 reg-heavy（45%）在两条电路上都是负贡献。",
        "<strong>wire 在 sb1 上不稳定</strong>（逐 seed −0.68 ~ +0.61）⇒ 不能当方向依据。",
        "<span style='color:$mid'><strong>启示</strong></span>：权重需要「开局方向」，且要按电路标定、可复用。"],
        size=12.5)]
    pages.append(page(els, 13))

    # 14 开局库
    els = head("④ 开局库：把「方向」变成一个可标定的旋钮",
               "opening_weights(α, path)：单纯形上的线性插值，端点已标定")
    els += [image("fig", [44, 100, 420, 300], "figW5_opening_curve.png")]
    els += [bullets("b", [490, 100, 430, 250], [
        "<strong>α=0</strong>：贴基线（df 路径 = reg-heavy；uniform 路径 = 无偏向）",
        "<strong>α=1</strong>：网格冠军点 df .50 / hier .20 / reg .10",
        "两条路径在 α=1 重合 ⇒ 历史结果可直接复用",
        "45 项单测；α=1 与写死系数<strong>逐字节相同</strong>"], size=12)]
    els += band("neg", [490, 366, 430, 74],
                "<strong>探针路线被否</strong>：500 轮探针估方向→迁移，净效应 ≈ 0"
                "（265.1 vs 同评估次数 264.8）")
    pages.append(page(els, 14))

    # 15 评估预算
    els = head("⑤ 评估预算：次数是燃料，位置不是",
               "同一批 episode 预算下，评估撒在哪 / 撒几次")
    els += [image("fig", [40, 100, 470, 320], "figW3_eval_budget.png")]
    els += [table("tbl", [530, 108, 390, 200],
                  ["次数", "best (M)"],
                  [["8", "281.8"], ["14（前重后轻）", "274.4"], ["15（控制）", "268.9"],
                   ["25（密集）", "264.8"], ["60", "267.2"]],
                  [0.55, 0.45], size=12)]
    els += [bullets("b", [530, 320, 390, 180], [
        "坏起点下 17→25 次值 −1.5%；<strong>好起点下已饱和</strong>。",
        "位置（前重后轻/中段密）±0.5M ⇒ 无效；60 次反而退化。",
        "触发式（>3% 才评）：需配好代理信号才有意义。"], size=11.5)]
    pages.append(page(els, 15))

    # 16 退火
    els = head("⑥ 系数退火：先验是稳定器，温度不是剂量",
               "两个系数原本是常数，我们把它做成「线性时间表」看是否更优")
    els += [table("tbl", [44, 104, 430, 230],
                  ["实验", "做法", "best (M)", "判定"],
                  [["先验退火", "0.25→0，1800 eps", "272.0", "有害（+8.6M）"],
                   ["温度退火", "0.5→0.25，1800 eps", "264.3", "best 中性"],
                   ["静态 T=0.10", "常数", "258.8", "噪声内"],
                   ["静态 T=0.50", "常数", "258.0", "噪声内"],
                   ["静态 T=1.00", "常数", "260.1", "噪声内"]],
                  [0.28, 0.34, 0.19, 0.19], size=11.5)]
    els += [bullets("b", [500, 104, 420, 260], [
        "<strong>它是什么</strong>：两个系数的时间表，只有一个可调量——"
        "「用多少 episode 走完」（填 0 = 关）。",
        "<strong>为什么想到</strong>：常数看起来像缺陷（先验拉力永不消失；softmax 太陡，"
        "一次噪声就「赢者通吃」）。",
        "<strong>结论</strong>：先验不能拆（它是对抗漂移的稳定器）；温度对 best 没有剂量效应。"],
        size=12)]
    els += band("sum", [500, 386, 420, 70],
                "<strong>系数不是自由旋钮</strong>：先验必须保留，温度对 best 无剂量效应")
    pages.append(page(els, 16))

    # 17 负结果
    els = head("同样重要的：被我们证否的方向", "负结果避免后来者重复投入")
    els += [table("tbl", [44, 104, 880, 300],
                  ["方向", "做法", "结果", "为什么"],
                  [["探针定方向", "500 轮 ev50 探针 → 迁移权重", "265.1 vs 264.8（+0.25M）",
                    "10 次观测的秩相关与终态仅 0.40"],
                   ["评估位置前移", "前重后轻 14 / 中段密 12", "274.4 / 272.3", "位置不是主导因素"],
                   ["先验衰减", "prior 0.25 → 0", "272.0（+8.6M）", "失去稳定器，权重漂向 wire"],
                   ["DAS-MP 宏簇细分", "按宏簇拆 dataflow 为同簇/跨簇", "与 hier 相关 0.88–1.00",
                    "只是把 df 变成 hier，无新信号"]],
                  [0.18, 0.30, 0.24, 0.28], size=11.5)]
    pages.append(page(els, 17))

    # 18 小结
    els = head("阶段小结：四条结论 + 两条基线口径")
    sums = ["口径先对：global 是「权重可学」生效的前提（−1.8%）",
            "方向最值钱：−4~−5%（vs 原权重），其中 −2.9% 只是「别让某个掩码主导」",
            "评估次数是燃料不是引擎；位置无效；触发式需要好代理",
            "系数不是自由旋钮：先验必须保留，温度对 best 无剂量效应"]
    for i, item in enumerate(sums, 1):
        top = 110 + (i - 1) * 84
        els += [rect(f"n{i}", [56, top, 34, 34], "$mid"),
                txt(f"n{i}t", [56, top + 6, 34, 22], str(i), None, fontSize=14, bold=True,
                    color="#FFFFFF", align=["center", "top"]),
                txt(f"s{i}", [104, top - 2, 800, 60], item, None, fontSize=14, color="$text",
                    lineHeight=1.35)]
    els += band("base", [56, 456, 850, 44],
                "基线口径：对外报 Δ vs EXPlace 原始权重；科学对照报 Δ vs uniform（无偏开局）")
    pages.append(page(els, 18))

    # 19 章节 03（占位）
    pages.append(chapter("03", "未来发展", "（占位：待补充实验后再写）", 19))

    # 20 占位页
    els = head("未来发展（占位）", "这一部分留空，等实验结论稳定后再填")
    els += [bullets("b", [60, 120, 840, 340], [
        "方向精调：df .55/.60、hier .40、wire 剂量（frozen，3 seed）",
        "surrogate 触发式：用便宜评估换更多反馈",
        "cell 级 dataflow（解析 verilog / def）",
        "三电路一致性（sb18 / sb1 / sb3，每点 ≥5 seed）"], size=14)]
    pages.append(page(els, 20))

    # 21 致谢
    pages.append(page([rect("band", [0, 190, W, 170], "$xlight"),
                       txt("t", [0, 220, W, 60], "谢谢！欢迎提问", None, fontSize=40, bold=True,
                           color="$primary", align=["center", "top"]),
                       txt("s", [0, 292, W, 40], "Q & A", None, fontSize=18, color="$mid",
                           align=["center", "top"])], 21))
    return pages


def scale_body(pages, factor=1.18):
    """旧主题的正文比白底版更饱满：把 <20px 的正文字号统一放大一档。"""
    for spec in pages:
        for el in spec["elements"]:
            content = el.get("content") or {}
            size = content.get("fontSize")
            if isinstance(size, (int, float)) and size < 20:
                content["fontSize"] = round(float(size) * factor, 1)
    return pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DIR)
    args = ap.parse_args()
    out = args.out
    pages_dir = os.path.join(out, "pages")
    media_dir = os.path.join(out, "media")
    os.makedirs(pages_dir, exist_ok=True)
    os.makedirs(media_dir, exist_ok=True)

    # media：复用已生成的背景/结果图
    needed = ["figB1_macro_placement.png", "figB2_explace_method.png", "figB3_ppa_proxy.png",
              "figW1_direction_group.png", "figW3_eval_budget.png", "figW5_opening_curve.png",
              "explace_fig1_dataflow.png"]
    for name in needed:
        src = os.path.join(SRC_MEDIA, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(media_dir, name))

    pages = scale_body(build_pages())
    rel = []
    for i, page_spec in enumerate(pages, start=1):
        slug = {1: "cover", 2: "toc", 3: "chapter1", 4: "macro_problem", 5: "ppa_proxy",
                6: "explace_method", 7: "mask_fields", 8: "limitation", 9: "chapter2",
                10: "overview", 11: "granularity", 12: "outer_adapt", 13: "direction",
                14: "opening", 15: "eval_budget", 16: "anneal", 17: "negative",
                18: "summary", 19: "chapter3", 20: "future", 21: "thanks"}.get(i, f"page{i}")
        name = f"pages/{i:02d}_{slug}.page"
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(page_spec, fh, allow_unicode=True, sort_keys=False, width=200)
        rel.append(name)

    spec = dict(THEME)
    spec["pages"] = rel
    with open(os.path.join(out, "创新实践_v3.pptd"), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=200)
    print(f"wrote {len(rel)} pages -> {out}")
    print("next: python script/render_pptd.py --deck "
          f"{os.path.relpath(out, ROOT)} --out .local/创新实践/创新实践.pptx")


if __name__ == "__main__":
    main()
