#!/usr/bin/env python
"""组会 deck（2026-12-10）：按实验逐个讲——思路 / 算法 / 实验组 / 结果 / 判定。

注意：所有中文引号一律用 「」，源码内不出现 ASCII 双引号以外的引号，
      避免字符串提前闭合（2026-12-10 踩过一次）。

生成：
    python script/build_week_experiments_deck.py
    python script/render_pptd.py --deck .local/创新实践/deck_mine \
        --spec 组会_实验详解_20261210.pptd --out .local/创新实践/组会_实验详解_20261210.pptx
"""

import io
import os
import sys

import yaml

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECK = os.path.join(ROOT, ".local", "创新实践", "deck_mine")
SPEC = "组会_实验详解_20261210.pptd"

W, H = 960, 540
C = {"page": "#F4F9FD", "deep": "#1F4E79", "mid": "#2E75B6", "light": "#9DC3E6",
     "band": "#DEEBF7", "text": "#262626", "gray": "#595959", "red": "#C00000",
     "green": "#2E7D32", "orange": "#C55A11"}
MD = "微软雅黑"

THEME = {
    "version": "exp1210", "title": "一周实验详解（2026-12-10）", "size": [W, H],
    "theme": {
        "colors": {"primary": C["deep"], "mid": C["mid"], "light": C["light"],
                   "xlight": C["band"], "bg": C["page"], "text": C["text"],
                   "gray": C["gray"], "red": C["red"], "green": C["green"],
                   "orange": C["orange"]},
        "textStyles": {"body": {"fontSize": 11.5, "color": "$text", "lineHeight": 1.35,
                                "fontFamily": MD}},
        "tableStyles": {"default": {
            "cellStyle": {"fontSize": 10.5, "color": "$text", "align": ["center", "middle"]},
            "firstRowStyle": {"fill": {"type": "solid", "color": "$mid"},
                              "color": "#FFFFFF", "bold": True}}},
    },
}


# ---------------------------------------------------------------- 元素
def txt(eid, b, text, size=11.5, color="$text", bold=False, align=None, lh=1.35):
    # 渲染器只认 <p> 分段（不支持 <br/>）：统一转成分段
    t = str(text).replace("<br/>", "</p><p>")
    if "<p>" in t and not t.lstrip().startswith("<p>"):
        t = "<p>" + t + "</p>"
    c = {"text": t, "fontSize": size, "lineHeight": lh}
    if color:
        c["color"] = color
    if bold:
        c["bold"] = True
    if align:
        c["align"] = align
    return {"elementId": eid, "elementType": "text", "bounds": b, "content": c}


def rect(eid, b, color, name="rect"):
    return {"elementId": eid, "elementType": "shape", "bounds": b, "shapeName": name,
            "fill": {"type": "solid", "color": color}}


def tbl(eid, b, header, rows, widths, size=9.8):
    data = [[{"text": str(h)} for h in header]]
    for r in rows:
        data.append([{"text": str(c)} for c in r])
    return {"elementId": eid, "elementType": "table", "bounds": b,
            "columnWidths": widths, "rowHeights": [1.0 / len(data)] * len(data),
            "style": "$default", "rows": data}


def img(eid, b, src):
    return {"elementId": eid, "elementType": "image", "bounds": b,
            "src": src, "fit": {"mode": "contain"}}


def header(title, sub=None):
    e = [rect("hb", [0, 0, W, 70], "$xlight"),
         txt("t", [36, 10, 880, 38], title, 25, "$primary", True),
         rect("bar", [36, 58, 120, 4], "$mid")]
    if sub:
        e.append(txt("s", [38, 74, 884, 20], sub, 12.5, "$gray"))
    return e


def footer(no, left="一周实验详解｜2026-12-10"):
    return [txt("fl", [36, 508, 520, 18], left, 10.5, "$light"),
            txt("fr", [884, 508, 40, 18], str(no), 10.5, "$light", align=["right", "top"])]


def page(title, sub, els, no):
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": header(title, sub) + els + footer(no)}


def sec(label, x, y, w, body, h=120, tone="$mid"):
    return [rect(f"sr{x}{y}", [x, y, w, 20], tone),
            txt(f"sl{x}{y}", [x + 6, y + 2, w - 10, 16], label, 11, "#FFFFFF", True),
            txt(f"sb{x}{y}", [x, y + 24, w, h], body, 11.3, "$text")]


def badge(eid, b, text, color, size=12):
    return [rect(eid + "r", b, color, name="roundRect"),
            txt(eid + "t", [b[0] + 8, b[1] + 7, b[2] - 16, b[3] - 14], text, size,
                "#FFFFFF", True, align=["center", "top"])]


# ---------------------------------------------------------------- 实验数据
EXPS = [
    dict(code="A0", name="地基：外层标定（无新 run）",
         tag="所有实验都建立在这套机制上：4 个标量、无梯度、秩相关当代理梯度",
         idea="PPA 不可微、采样率低（每 200 ep 一次）、一次 run 只有 12–15 个样本。"
              "因此外层不用 RL，而用秩相关做代理梯度，配温度 softmax + 先验混合 + EMA 阻尼。",
         algo="每 200 ep：<strong>corr = Spearman(权重变化, PPA 变化)</strong> → "
              "<strong>useful = clip(corr, 0)</strong> → <strong>softmax(useful / 0.25)</strong> → "
              "<strong>target = (1−ps)·learned + ps·prior</strong>（ps=0.25）→ "
              "<strong>EMA 0.75/0.25</strong> → 预算投影（Σ=0.95, min_weight=0.02）。<br/>"
              "两个旋钮：<strong>ps 只改幅度（阻尼）</strong>、<strong>T 改陡峭度（步长）</strong>；ps→1 时 T 失效。",
         group="本周不动这一层（无新 run）。相关证据：R1/R2（global 粒度是前提）、"
               "R26（先验衰减坏）、R28（T 0.1–0.5 是平台、1.0 崩）。",
         res=(["已知缺陷", "含义"],
              [["D4 n=4 次观测", "Spearman 只有几个离散值"],
               ["D5 累计全历史", "早期噪声永不衰减"],
               ["D6 T=0.25 极陡", "一个 proxy 易赢者通吃"]],
              [0.36, 0.64]),
         verdict="前提已定，本周只做下游", vcolor="$mid",
         concl="这正是 D1（surrmix）的动机：<strong>外层学得太慢</strong>，用离线 surrogate 把 210 个 run 的"
               "经验提前注入内层，而不是等 12 次更新。"),

    dict(code="B1", name="uniform 起点（sb18）",
         tag="把专家方向从起点里拿掉，只留预算与标定机制",
         idea="EXPlace 默认 <strong>trade_off_coeff = [0.45×4, .05]</strong> 是手调的 reg-heavy 假设（reg 占 45%）。"
              "R20 发现无偏向起点已能 −2.91%。所以先问最干净的问题：<strong>完全不给方向，让外层自己学，能到哪？</strong>"
              " 这也是后面所有「方向值多少」的科学对照基线。",
         algo="① 起点设 <strong>[0.2375×4, .05]</strong>（4 专家等分 0.95 预算）；<br/>"
              "② 每 200 ep 评估一次，<strong>corr = Spearman(Δ权重, ΔPPA)</strong>；<br/>"
              "③ <strong>useful = clip(corr, 0)</strong> → <strong>softmax(useful / 0.25)</strong>；<br/>"
              "④ <strong>target = (1−0.25)·learned + 0.25·prior</strong> → <strong>EMA 0.75/0.25</strong>；<br/>"
              "⑤ 预算投影：<strong>w = 0.02 + 0.91·dist</strong>（4 项 Σ=0.95）。",
         group="<strong>long_runs/20261207_unidir_sb18_ev100/</strong>adaptive_global/superblue18/seed_{3,7,11}<br/>"
               "config：<strong>adaptive_global_uniform_ev100.yaml</strong>（3000 ep，eval=100 → 30 次评估，legacy）",
         res=(["seed 3", "seed 7", "seed 11", "mean ± sd", "Δ vs 272.55"],
              [["266.62", "263.40", "265.90", "265.31 ± 1.38", "−7.24M"]],
              [0.19, 0.19, 0.19, 0.24, 0.19]),
         verdict="有效：起点值 −7.24M（sd 仅 1.38M）", vcolor="$green",
         concl="<strong>① −7.24M 全部来自起点</strong>（同起点 17 次评估 = 264.63，差 +0.68M）；"
               "<strong>② sd 1.38M 是归档 sd 9.31M 的 1/7</strong> ⇒ 本周信噪比最高的实验。"),

    dict(code="B2", name="uniform 起点（sb4）", tag="迁移检验：sb18 的效应是电路特异还是机制？",
         idea="sb4 有 143 个宏、层次更强，EXPlace 原始 reg-heavy 基线 <strong>411.34M</strong> 远差于 sb18 的 272.55M。"
              "若「reg-heavy 有害」是机制，「偏向越重、层次越多，uniform 的收益应越大」。",
         algo="与 B1 同一套算法（同周、同机、legacy 模式），两臂配对：<br/>"
              "A：<strong>fixed</strong> + EXPlace 原始 <strong>[0.45×4, .05]</strong>，eval=200（15 次评估）；<br/>"
              "B：<strong>ppa_correlation</strong> + uniform <strong>[0.2375×4, .05]</strong>，eval=100（30 次）。",
         group="A：<strong>long_runs/20261207_fixedctrl_sb4/</strong>fixed_global/superblue4/seed_{3,7,11}<br/>"
               "B：<strong>long_runs/20261205_unidir_sb4/</strong>adaptive_global/superblue4/seed_{3,7,11}",
         res=(["臂", "seed 3", "seed 7", "seed 11", "mean ± sd"],
              [["A fixed reg-heavy", "417.59", "413.60", "402.84", "411.34 ± 6.23"],
               ["B uniform 起点", "392.55", "396.50", "375.11", "388.05 ± 9.40"]],
              [0.28, 0.18, 0.18, 0.18, 0.18]),
         verdict="有效且更强：−23.29M（−5.7%），2.5 sd", vcolor="$green",
         concl="逐 seed 全负（−25.04 / −17.10 / −27.73）；<strong>配对测量消除了 run 间漂移</strong>，"
               "所以尽管 sb4 的 sd 9.4M，这个差值仍可信。"),

    dict(code="B3", name="uniform 起点（sb7）",
         tag="反证：如果 uniform 在 sb7 也赢，说明机制；否则说明只是去掉了有害偏向",
         idea="sb7（246 宏）的 <strong>corr(reg) = −0.247</strong>，是唯一 reg 明显为负的电路（R42）。"
              "若收益机制是「去掉有害偏向」，uniform 在这里也该赢；若是「uniform 本身更好」，就与 reg 符号无关。",
         algo="同 B1 算法；对照臂为 <strong>fixed + EXPlace 原始权重</strong>（15 次评估）。sb7 单 run ≈ 30 h。",
         group="A：<strong>long_runs/20261204_base_sb7/</strong>fixed_global/superblue7/seed_{3,7,11}<br/>"
               "B：<strong>long_runs/20261205_unidir_sb7/</strong>adaptive_global/superblue7/seed_{3,7,11}",
         res=(["臂", "seed 3", "seed 7", "seed 11", "mean ± sd"],
              [["A fixed reg-heavy", "830.77", "948.18", "944.58", "907.84 ± 54.52"],
               ["B uniform 起点", "897.83", "870.06", "963.92", "910.60 ± 38.83"]],
              [0.28, 0.18, 0.18, 0.18, 0.18]),
         verdict="无优势：+2.76M，两臂不可分", vcolor="$red",
         concl="<strong>uniform 更好不是普适规律</strong>，只在 reg 偏向有害的电路成立；"
               "sb7 上 reg-heavy 反而歪打正着。sd 54.5M 也使它成为最不适合做 A/B 的电路。"),

    dict(code="B4", name="reg 符号翻转", tag="corr≈0 不等于这一项没用——符号本身是不是承重墙？",
         idea="R42 显示 sb18 的 corr(reg) ≈ +0.03（近似零）。若 reg 真是无用项，把它的奖励符号翻过来"
              "（奖励不规整）应当无害甚至有益。这是本周<strong>唯一只动一个符号</strong>的干净 A/B。",
         algo="在 B1 的配置上加一个开关：<strong>regularity_sign = −1.0</strong>（reg 项成本取负）；"
              "其余（uniform 起点、ev100、3000 ep、3 seed）完全不变。",
         group="<strong>long_runs/20261207_regneg_sb18/</strong>（3 seed，30 次评估）<br/>"
               "<strong>long_runs/20261207_regneg_sb7/</strong>（3 seed，30 次评估）",
         res=(["电路", "对照（reg 正号）", "reg 反号", "Δ"],
              [["sb18", "265.31 ± 1.38", "288.20 ± 1.70", "+22.89M（3/3 全坏）"],
               ["sb7", "910.60 ± 38.83", "882.35 ± 44.3", "−28.25M（0.6 sd）"]],
              [0.12, 0.28, 0.26, 0.34]),
         verdict="sb18 决定性有害；sb7 不判", vcolor="$red",
         concl="<strong>corr 小 ≠ 可以随便改</strong>：reg 的正号塑造全局放置模式，是承重墙。"
               "设计含义 → <strong>符号当硬约束，学习器只学幅度</strong>。"),

    dict(code="B5", name="方向库（0 GPU 提取）",
         tag="warm 起点需要方向，但探针太贵——能否从已有 run 里免费读出来？",
         idea="每个 uniform run 的 <strong>reward_weights.csv</strong> 都记录了 12 次权重更新。"
              "只要识别出起点≈uniform 的 run，就能免费读出：<strong>终点方向、早期策略、谁主导、漂移多远</strong>，"
              "不必再为每个电路烧探针。",
         algo="<strong>① 首行权重 ≈ [0.2375×4, .05]（容差 1e-3）</strong> → 判为 uniform run；"
              "<strong>② 终点</strong> = 最后一次更新的权重；<strong>③ 早期策略</strong> = 前 5 次更新均值；"
              "<strong>④ corr 均值</strong> = 各专家相关系数（主导方向）；<strong>⑤ L1 轨迹</strong> = 终点 vs 起点的 L1 距离。",
         group="<strong>script/extract_direction_library.py</strong>（0 GPU，30 个 run）<br/>"
               "来源：<strong>20261126_sb1_unif_*</strong>、<strong>20261205_unidir_{sb3,sb4,sb7,sb10}</strong>、"
               "<strong>20261205–1207 的 sb18 uniform</strong>",
         res=(["电路", "n", "主导专家", "corr(主导)", "轨迹 L1"],
              [["sb18", "15", "df", "+0.415", "0.401"],
               ["sb1", "4", "df", "+0.470", "0.259"],
               ["sb4", "3", "hier", "+0.520", "0.216"],
               ["sb7", "3", "wire", "+0.496", "0.393"]],
              [0.22, 0.14, 0.24, 0.22, 0.18]),
         verdict="按电路标定；早期≈起点", vcolor="$green",
         concl="<strong>一套权重通吃不成立</strong>（df 主导 3 个、hier 2 个、wire 1 个）；"
               "前 5 次更新几乎不动 ⇒ <strong>warm 应给早期向量，不是终点向量</strong>。"),

    dict(code="B6", name="warm 开局库（在跑）",
         tag="用 B5 的早期向量当 warm 起点，替代昂贵的探针",
         idea="探针要专门跑一次短 run（数小时/电路）；方向库是<strong>已跑完 run 的副产物</strong>。"
              "若「早期向量当起点」能达到探针 warm 的效果，开局库就是零成本的。",
         algo="把 <strong>trade_off_coeff 初始化为该电路的早期向量</strong>（sb4 起 <strong>0.087</strong> 档），"
              "外层其余不变；对照为 uniform 起点（B2 的 B 臂）。",
         group="<strong>long_runs/20261209_warmdir_sb4/</strong>（s3/s7/s11）<br/>"
               "<strong>long_runs/20261209_warmdir_sb7/</strong>（s3/s7/s11）<br/>"
               "状态：sb4 已 18/30 次评估、sb7 7/30，无 SUCCESS 标记",
         res=(["电路", "进度", "当前 best（中间值）", "对照"],
              [["sb4", "18/30", "389.2 / 402.0 / 398.6", "uniform 388.05"],
               ["sb7", "7/30", "870.4 / 930.9 / 975.0", "uniform 910.60"]],
              [0.12, 0.14, 0.40, 0.34]),
         verdict="在跑，本周不下结论", vcolor="$orange",
         concl="sb4 在 18 次评估时已接近 uniform 的 30 次水平（389 vs 388），<strong>值得等</strong>；"
               "sb7 需等 30 次评估再看。"),

    dict(code="C1", name="surrogate 触发评估：算法",
         tag="评估很贵（54–73 s/次）——能否让 surrogate 自己决定何时值得评估？",
         idea="固定表（eval=50/100/200）是均匀撒点。但权重空间早期几乎不动、中后段才漂移（B5 的 L1 曲线）。"
              "若能用离线 surrogate 判断当前预测 PPA 与上次评估相比还有没有变化，"
              "就能在平台期跳过评估、在真正变化时再评估。",
         algo="① 用 <strong>surrogate_observations.csv</strong> 离线拟合 "
              "<strong>ŷ = b₀ + Σ bᵢ·proxyᵢ</strong>（reg, hier, df, wire, port, ep_fraction；每电路 6 系数，run 内冻结）；<br/>"
              "② 每次权重更新后算 <strong>|ŷ_now − ŷ_last_eval|</strong>；<br/>"
              "③ 若 <strong>＜ 阈值 τ</strong> → 跳过评估；否则触发物理评估；<br/>"
              "④ 保底：距上次评估 ＞ K 次更新则强制评估。",
         group="实现：<strong>src/main.py</strong> 的 evaluation_trigger 分支 + "
               "<strong>script/fit_surrogate.py</strong>（逐电路系数）<br/>"
               "in-sample R²：sb18 0.63、sb1 0.67、sb4 0.78、sb7 0.72",
         res=(["电路", "R²", "系数数"],
              [["sb18", "0.626 / 0.628", "6"], ["sb1", "0.671", "6"],
               ["sb4", "0.782 / 0.811", "6"], ["sb7", "0.721", "6"]],
              [0.34, 0.42, 0.24]),
         verdict=None, vcolor=None,
         concl="门禁（0 GPU，回放 210 run）：触发式与固定表对比，<strong>评估次数减半</strong>而排序不劣。"),

    dict(code="C1", name="surrogate 触发评估：结果", tag="省评估成立，提质不成立（n=3 → 6 更正）",
         idea="上一页的机制跑实机：sb18 上 3 + 3 个 seed，比较三个臂的<strong>质量</strong>与<strong>评估次数</strong>。",
         algo="三臂：<strong>fixed</strong>（eval=200，15 次）/ <strong>trig</strong>（reward 信号触发，17.2 次）/ "
              "<strong>surtrig</strong>（surrogate 触发，7.7 次）。其余（起点、温度、3000 ep）相同。",
         group="<strong>long_runs/20261202_surtrig_sb18/</strong> + 补 seed（n=6）<br/>"
               "<strong>long_runs/20261202_trig_sb18/</strong>（n=6）；对照取 fixed 268.86",
         res=(["臂", "n", "mean ± sd", "评估次数", "vs fixed"],
              [["fixed（eval=200）", "—", "268.86", "15", "基线"],
               ["trig", "6", "263.23 ± 4.07", "17.2", "−5.63M"],
               ["surtrig", "6", "262.93 ± 7.69", "7.7", "−5.93M"]],
              [0.30, 0.08, 0.26, 0.18, 0.18]),
         verdict="省评估成立，提质不成立", vcolor="$green",
         concl="<strong>⚠ 原「比 trig 好 4.2M」在 n=3→6 后作废</strong>；真实结论只有"
               "<strong>一半评估、同等质量</strong>，代价是 sd 从 4.07 涨到 7.69。"),

    dict(code="C2", name="surtrig 搬到 sb4", tag="换一个层次主导的电路：配方整体成立吗？能归因给触发吗？",
         idea="sb18 上 surtrig 成立，但 sb18 主导是 df。sb4 由 <strong>hier 主导（+0.52）</strong>，"
              "如果配方只在 df 主导的电路成立，就不能写进方法。",
         algo="配置 <strong>surtrig_sb4.yaml</strong> = <strong>warm 起点（df=.50 × hier=.20）+ T=0.5 + surrogate 触发</strong>；"
              "对照为 EXPlace 原始权重（fixed，15 次评估）。",
         group="<strong>long_runs/20261204_surtrig_sb4/</strong>fixed_global/superblue4/seed_{3,7,11}<br/>"
               "对照：<strong>long_runs/20261207_fixedctrl_sb4/</strong>",
         res=(["臂", "seed 3", "seed 7", "seed 11", "mean ± sd", "评估"],
              [["surtrig 配方", "366.91", "388.66", "388.11", "381.23 ± 10.13", "7.7"],
               ["EXPlace 原始", "417.59", "413.60", "402.84", "411.34 ± 6.23", "15"]],
              [0.24, 0.15, 0.15, 0.15, 0.21, 0.10]),
         verdict="配方成立（−30.1M），不能归因触发", vcolor="$orange",
         concl="起点、温度、触发三处同时变了，<strong>归因缺口必须用「同起点、只切触发」的 3 run 对照补</strong>"
               "（QUEUE P0）；7.7 次评估就到 381M，说明 sb4 的权重空间更平。"),

    dict(code="D1", name="surrogate 混合终局奖励：算法",
         tag="外层一次 run 只有 12–15 次更新——让内层第一天就用上 210 个归档 run 的经验",
         idea="D4/D5 两个缺陷（n=4 时 Spearman 只有几个离散值、累计全历史不衰减）都指向"
              "<strong>外层学得太慢</strong>。而我们已有 210 个 run 的（权重 → PPA）数据："
              "把它拟合成 surrogate，<strong>直接混进终局奖励</strong>，等于给内层一个经验的先验。",
         algo="<strong>terminal_reward = (1−β)·norm(proxy 成本) + β·norm(−ŷ)</strong>，β=0.3；<br/>"
              "ŷ 用上一页的 6 系数线性 surrogate；两项都在 <strong>episode 间 running min–max 归一化</strong>；<br/>"
              "β=0 默认关（零副作用）；只改 <strong>global 粒度</strong>的终局奖励，不改每 step 的 mask 项。",
         group="实现：<strong>src/place_env/place_env.py::_mix_surrogate_reward</strong>；"
               "单测 <strong>tests/test_reward_surrogate_mix.py</strong>（4 项）；<br/>"
               "门禁 <strong>script/surrogate_reward_mix_replay.py</strong>（0 GPU，210 run 留一拟合）",
         res=(["电路", "β=0 现状", "β=0.3 回放", "结论"],
              [["sb18", "0.344", "0.433", "不劣"],
               ["sb4", "0.500", "0.565", "不劣"],
               ["sb3", "0.590", "0.665", "不劣"],
               ["sb1", "0.581", "0.584", "打平"]],
              [0.18, 0.26, 0.26, 0.30]),
         verdict=None, vcolor=None,
         concl="回放测的是评估点排序（within-run Spearman）：<strong>4 个电路全不输</strong> ⇒ 允许烧卡。"),

    dict(code="D1", name="surrogate 混合终局奖励：结果", tag="n=5：−4.43M，5/5 一致，但仍小于判据",
         idea="用 fixed 外层（隔离内层改动），sb18 上 5 个 seed；对照是历史 fixed_global 的 3 seed。",
         algo="β=0.3、<strong>reward_weight_mode: fixed</strong>（外层冻结，避免归因污染）、3000 ep、eval=200（15 次）。",
         group="<strong>long_runs/20261205_surrmix_b03_sb18_seed_{3,7,11}</strong><br/>"
               "<strong>long_runs/20261207_surrmix_b03_sb18_s{17,23}</strong>",
         res=(["臂", "逐 seed best（s3 / s7 / s11 / s17 / s23）", "mean±sd", "SE"],
              [["surrmix β=0.3", "265.65 / 272.19 / 269.03 / 267.22 / 266.49", "268.12 ± 2.32", "1.04"],
               ["fixed 对照", "275.2 / 270.7 / 271.7 / — / —", "272.55 ± 1.95", "1.12"]],
              [0.19, 0.47, 0.22, 0.12]),
         verdict="小效应、高一致性（首个正向内层改动）", vcolor="$green",
         concl="<strong>Δ = −4.43M</strong>，5/5 低于基线；但按判据（|Δ| ＞ 9.3M）仍属噪声内 ⇒ "
               "<strong>不是大幅改进，是方向确定的小改进</strong>。"),

    dict(code="D2", name="GAE(λ=0.95)", tag="MC 折扣回报噪声大——换更低方差的优势估计，best 会动吗？",
         idea="内层用 <strong>γ=1 的 Monte-Carlo 折扣回报</strong>：同一 episode 内所有 step 的 target 相同，"
              "advantage 只剩 critic 残差（噪声大）。<strong>GAE(γ=1, λ=0.95)</strong> 用 TD 残差加权，"
              "方差更低、偏差可控，且<strong>不改优化目标</strong>（γ 保持 1）。",
         algo="adv = Σ (γλ)ᵏ·δₜ，γ=1、λ=0.95；<strong>adv_norm 打开</strong>；critic 仍只看 state[:,:1]；"
              "其余（clip 0.2、ppo_epoch 10、lr 2.5e-3）不变。",
         group="<strong>long_runs/20261205_gae095_sb18_seed_{3,7,11}</strong>（15 次评估）<br/>"
               "对照：<strong>20261205_mc_ctrl_sb18_*</strong>（同配置、无 GAE）",
         res=(["臂", "s3", "s7", "s11", "mean ± sd"],
              [["GAE λ=0.95", "267.20", "277.65", "285.95", "276.93 ± 7.67"],
               ["MC 对照", "275.23", "270.67", "271.74", "272.55 ± 1.95"]],
              [0.24, 0.19, 0.19, 0.19, 0.19]),
         verdict="无 PPA 增益（Δ +4.39M，噪声内）", vcolor="$red",
         concl="机制<strong>确实生效</strong>：adv_std 0.008 → 1.0、critic_ev −5.8 → +0.9；"
               "但 <strong>best 不动</strong> ⇒ 优势估计更准 ≠ 探索到更好的布局。"),

    dict(code="D3", name="PPO 信号触发评估（0 GPU）",
         tag="与其拟合 surrogate，不如用内层自己的学不动了的信号来决定何时评估",
         idea="surrogate 触发需要离线系数（电路特异、冷启动难）。内层信号（KL↓、熵↓、EV≈0、adv_std↓）"
              "直接反映这一步学不到东西了——若这些信号能预测下一次评估有改善，就能做零参数触发器。",
         algo="① 每个 PPO update 记 8 个信号（<strong>ppo_stats.csv</strong>）；<br/>"
              "② 规则：<strong>KL ＜ q10 且 熵 ＜ q10 且 |EV| ＜ 0.5，连续 2 次</strong> → 触发；<br/>"
              "③ 在 12 个已归档 run 上回放：检验触发点之后的评估是否更容易改善（Spearman + 命中率）。",
         group="<strong>script/analyze_ppo_stats.py</strong>、<strong>script/plot_ppo_stats.py</strong>（0 GPU）<br/>"
               "数据：12 个 sb18 run × 15 个评估点 = 180 个样本",
         res=(["信号", "与下次改善的相关", "seed 间符号"],
              [["KL", "|ρ| ＜ 0.3", "乱翻"], ["熵", "|ρ| ＜ 0.3", "乱翻"],
               ["EV", "|ρ| ＜ 0.3", "乱翻"], ["adv_std", "|ρ| ＜ 0.3", "乱翻"]],
              [0.28, 0.40, 0.32]),
         verdict="关闭（未烧卡）", vcolor="$red",
         concl="<strong>模拟触发从未命中</strong>：内层平稳 ≠ 布局变好（外层是标定，不是优化轨迹）⇒ "
               "评估时机只能由 <strong>PPA 代理</strong>决定，不能由 PPO 内部量决定。"),

    dict(code="D4", name="内层特征进 surrogate（0 GPU）",
         tag="surrogate 只用 5 个 proxy；加入 KL/熵/EV 会不会预测更准？",
         idea="如果内层状态影响最终 PPA（例如熵高 → 探索多 → 布局更差），加入这些特征应提升"
              "surrogate 的泛化能力——用<strong>留一 run 交叉验证</strong>衡量，而不是 in-sample 拟合。",
         algo="特征由 6 维（reg, hier, df, wire, port, ep_fraction）扩到 12 维"
              "（+ KL、熵、EV、adv_std、clip_frac、buffer_n）；<strong>留一 run 交叉验证</strong>比较 CV 误差。",
         group="<strong>script/fit_surrogate_inner.py</strong>（0 GPU，210 run）",
         res=(["特征集", "LOO CV（越低越好）", "判定"],
              [["6 维（只用 proxy）", "0.566", "基线"],
               ["12 维（+ 内层信号）", "0.523", "变差"]],
              [0.44, 0.34, 0.22]),
         verdict="不进（CV 反而变差）", vcolor="$red",
         concl="内层信号与 PPA 的关系<strong>在 run 间不稳定</strong>（与 D3 同源）："
               "它们解释的是训练过程，不是布局质量。"),

    dict(code="E1", name="拥挤度 info 通道",
         tag="拥挤度是 PPA 的直接原因——让策略看到它，但不进奖励",
         idea="df 掩码是<strong>密度</strong>，而布线拥挤才是 HPWL/时序的直接原因。把它作为"
              "<strong>只给观测、不进奖励</strong>的额外通道：策略能看到拥挤，但优化目标不变"
              "（避免又变成一个新的权重问题）。",
         algo="<strong>info_masks: [congestion]</strong> → 状态张量多一张 mask，concat 进 CNN 输入；"
              "奖励仍是 4 项（reg/hier/df/wire）；<strong>默认 null（零副作用）</strong>。",
         group="<strong>long_runs/20261205_cong_info_sb18_seed_{3,7,11}</strong><br/>"
               "对照：<strong>20261205_cong_ctrl_sb18_*</strong>（同配置、空 masks）",
         res=(["臂", "s3", "s7", "s11", "mean ± sd"],
              [["cong info", "266.07", "273.11", "273.76", "270.98 ± 3.48"],
               ["ctrl（逐 seed 同基线）", "275.23", "270.67", "271.74", "272.55 ± 1.95"]],
              [0.28, 0.18, 0.18, 0.18, 0.18]),
         verdict="噪声内（−1.57M），关闭", vcolor="$red",
         concl="0 GPU 诊断显示拥挤度与 PPA 相关 |ρ|≈0.5，但<strong>观测到 ≠ 用得上</strong>："
               "4 项奖励已覆盖密度信息，加通道没有改变最优布局。"),

    dict(code="E2", name="WNS mask（0 GPU 门禁）",
         tag="时序最差的路径若集中在少数宏之间，那些宏的摆放就是关键",
         idea="WNS/TNS 是最终指标，但不可微、也不能逐 step 算。如果<strong>最差路径的时序主要由少数宏–宏 net 决定</strong>，"
              "就能为这些宏做一张 mask，把时序敏感区告诉策略。",
         algo="① OpenTimer <strong>report_timing(20)</strong> 取最差 20 条路径；<br/>"
              "② 路径上的 net → 端点宏 → 宏间 net 集合；<br/>"
              "③ 门禁指标：<strong>这 20 条路径经过「两端都是宏」的 net 的比例</strong>（接近 0 则 mask 无意义）。",
         group="<strong>script/wns_s1_gate.py</strong>（0 GPU，5 电路回放）<br/>"
               "数据：sb18 / sb4 / sb1 / sb3 / sb10 的归档 best 布局 + OpenTimer 时序",
         res=(["电路", "最差路径经宏间 net 占比", "判定"],
              [["sb18", "0.81%", "无意义"], ["sb4", "1.81%", "无意义"],
               ["sb1", "0%", "无意义"], ["sb3 / sb10", "1.74% / 2.07%", "无意义"]],
              [0.28, 0.45, 0.27]),
         verdict="结构上不可能，关闭", vcolor="$red",
         concl="关键路径几乎全走在<strong>宏与标准单元</strong>之间，而标准单元已在预处理中被丢弃 ⇒ "
               "<strong>宏级几何无法影响这些路径</strong>。这条线在 0 GPU 阶段关闭。"),

    dict(code="E3", name="朝向（贪心旋转，0 GPU 门禁）",
         tag="宏可旋转 90°，朝向改变 pin 位置——加一个后处理可能免费减 HPWL",
         idea="RL 动作空间只有位置、没有朝向，而 ICCAD2015 里所有宏都是 N 朝向。若把宏旋转 90° 让输入 pin "
              "朝向扇出中心，宏间 HPWL 应下降。这是<strong>零训练成本的后处理</strong>。",
         algo="对每个宏枚举 4 个朝向（N/FN/S/FS），<strong>贪心</strong>选使宏间 net HPWL 最小者（位置不动）；"
              "在归档 best 布局回放，再 DREAMPlace 合法化 + 评估，看 gp_hpwl 是否跟着降。",
         group="<strong>script/orientation_headroom.py</strong>、<strong>script/orientation_gate.py</strong>（0 GPU）<br/>"
               "回放电路：sb18 / sb4 / sb1",
         res=(["电路", "宏间 HPWL", "gp_hpwl（真值）", "判定"],
              [["sb18", "−12.46%", "+0.34%", "背离"], ["sb4", "−17.63%", "+1.47%", "背离"],
               ["sb1", "−5.17%", "−0.34%", "噪声内"]],
              [0.20, 0.26, 0.28, 0.26]),
         verdict="判伪：proxy 与真值背离", vcolor="$red",
         concl="<strong>把 pin 转向邻居只是把长度搬到别的 net 上</strong>；且旋转破坏对齐与密度，"
               "合法化后的位置变化抵消了收益 ⇒ 朝向不进动作空间。"),

    dict(code="E4", name="宏放置顺序",
         tag="EXPlace 按顺序把宏种进画布——顺序决定初始拓扑，换个排序会不会更好？",
         idea="MaskPlace 用 mask 决定顺序，EXPlace 用自己的规则。若顺序是隐藏的强变量，"
              "用图算法（度优先 / PageRank / 社区）排序，或让规则搜索，可能带来可观增益。",
         algo="<strong>macro_order</strong> 分派 6 种：maskplace（默认）/ size_desc / degree / pagerank / score / random / file；"
              "另加 <strong>ppr6</strong>（6 特征线性融合）与<strong>簇跟随</strong>（同社区连续放置）；"
              "每次 run 落盘 <strong>macro_order.csv</strong> 以便复算。",
         group="<strong>long_runs/20261204_order_sb4_*</strong>（6 臂 × seed 3）<br/>"
               "<strong>long_runs/20261204_order_sb4_ppr6_s11</strong>（中断，未完成）",
         res=(["臂", "best（sb4, seed 3）", "说明"],
              [["默认（maskplace）", "≈411M 量级", "与 size 序 ρ=0.997"],
               ["最好替代臂", "单点 −21.8M", "n=1，且 sb4 sd 27M"],
               ["ppr6", "—", "中断"]],
              [0.30, 0.34, 0.36]),
         verdict="关闭：效应落在噪声里", vcolor="$red",
         concl="诊断发现默认序 = <strong>度优先邻域扩张 + PLM 社区簇 + 尺寸分组 + 簇跟随</strong>，且<strong>簇跟随主导</strong>；"
               "22M 的效应被 sb4 的 27M sd 盖过。要重开必须学 OrderPlace："
               "<strong>把排序当程序搜 + 确定性贪心探针</strong>。"),

    dict(code="E5", name="紧凑化后处理（0 GPU 门禁）",
         tag="best 布局不是局部最优——确定性地往中间推能免费几 M？",
         idea="R43 的抛光探针显示：随机单宏平移 <strong>10/10 全改善</strong>（−0.75~−1.52M）⇒ best 布局仍有空隙。"
              "那么用<strong>确定性</strong>紧凑化（把宏向质心/空位推）做后处理，应该白拿收益。",
         algo="对每个宏贪心平移到使宏间 HPWL 最小的合法位置（保持不重叠），不重跑 RL；"
              "再 DREAMPlace 合法化 + 评估，比较前后 gp_hpwl。",
         group="<strong>script/compaction_gate.py</strong>（0 GPU）<br/>回放：sb18 / sb1 / sb4 的归档 best",
         res=(["电路", "Δ gp_hpwl", "自身 sd", "判定"],
              [["sb18", "−0.76M", "9.3M", "＜ 1 sd"], ["sb1", "−6.33M", "59.9M", "＜ 1 sd"],
               ["sb4", "−18.0M", "27.2M", "＜ 1 sd"]],
              [0.22, 0.28, 0.24, 0.26]),
         verdict="关闭：收益 ∝ 离局部最优的距离", vcolor="$red",
         concl="三个电路<strong>方向一致但全在 1 sd 内</strong>；收益大小与布局离局部最优多远成正比 ⇒ "
               "这是<strong>度量布局质量</strong>的指标，不是改进手段。"),
]


def row_px_long(rows):
    return any(len(str(c)) > 14 for r in rows for c in r)


# ---------------------------------------------------------------- 页面
def exp_page(e, no):
    els = []
    els += sec("① 思路（为什么做这个）", 32, 100, 434, e["idea"], h=112)
    els += sec("② 算法 / 机制（怎么做）", 32, 248, 434, e["algo"], h=170)
    els += sec("③ 实验组（对应哪批 run）", 486, 100, 442, e["group"], h=98, tone="$deep")
    hdr, rows, widths = e["res"]
    y = 234
    els.append(rect("rt", [486, y, 442, 20], "$mid"))
    els.append(txt("rtl", [492, y + 2, 430, 16], "④ 结果（best gp_hpwl, M）", 11, "#FFFFFF", True))
    # 行高按行数收缩，保证结论块不压到页脚（y=506）
    maxlen = max(len(str(c)) for r in rows for c in r)
    if maxlen > 18 and len(rows) <= 2:
        row_px = 30
    elif row_px_long(rows):
        row_px = 26
    else:
        row_px = 24 if len(rows) <= 2 else (21 if len(rows) == 3 else 19)
    rh = row_px * (len(rows) + 1)
    els.append(tbl("tb", [486, y + 24, 442, rh], hdr, rows, widths, size=9.2))
    y2 = y + 24 + rh + 12
    if e.get("verdict"):
        els += badge("vd", [486, y2, 442, 30], e["verdict"], e["vcolor"], 11.5)
        y2 += 38
    els.append(txt("cc", [486, y2, 442, max(40, 498 - y2)],
                   "<p><strong>结论：</strong>" + e["concl"] + "</p>", 10.8))
    return page(f"{e['code']}｜{e['name']}", e["tag"], els, no)


def cover(no):
    els = [txt("k", [60, 248, 840, 28], "组会材料｜2026-12-10", 15, "$mid", True),
           txt("t", [60, 284, 840, 60], "一周实验详解：每个实验的思路、算法与实验组", 29, "$primary", True),
           rect("l", [60, 352, 220, 5], "$mid"),
           txt("s", [60, 368, 860, 70],
               "5 个方向 · 18 个实验页 · 每页四块：① 思路（为什么）② 算法（怎么做）"
               "③ 实验组（哪批 run）④ 结果与判定。所有数字来自 run 目录现算。", 13, "$text")]
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"},
            "elements": [rect("hb", [0, 0, W, 196], "$xlight")] + els + footer(no)}


def guide(no):
    els = []
    els += sec("每页四块", 32, 96, 560,
               "① <strong>思路</strong>：为什么认为这个方向可能有效（假设与动机）<br/>"
               "② <strong>算法</strong>：改了什么代码 / 哪个公式 / 关键超参<br/>"
               "③ <strong>实验组</strong>：真实 run 目录 + config + seed + 评估次数<br/>"
               "④ <strong>结果与判定</strong>：只放本实验自己的数字", h=120)
    els += sec("判定规则（先写死，避免事后挑口径）", 32, 240, 560,
               "· <strong>sb18</strong>：|Δ| ＞ <strong>9.3M</strong>（归档 sd, n=32）<br/>"
               "· <strong>sb4</strong>：同周配对比值优先（sd 9.4M，跨批 27M）<br/>"
               "· <strong>sb1 / sb7</strong>：sd 47–60M ⇒ 只作存在性证明，不当效应证据<br/>"
               "· 3 seed 只说描述性，不写显著", h=112)
    els += sec("实验组命名", 620, 96, 308,
               "<strong>long_runs/＜批次日期_名字＞/＜variant＞/＜circuit＞/seed_N</strong><br/><br/>"
               "结果表 <strong>physical_evaluations.csv</strong>（取 valid 行 min gp_hpwl）<br/>"
               "权重表 <strong>reward_weights.csv</strong><br/>"
               "内层表 <strong>ppo_stats.csv</strong>", h=112, tone="$deep")
    els.append(img("gf", [620, 226, 308, 250], "figures_gm/fig1_effects_vs_noise.png"))
    return page("怎么读这份 deck", "四块模板 + 判定规则 + 实验组命名 + 本周效应量总图", els, no)


def overview(no):
    SHORT = {"$green": ("有效", "#2E7D32"), "$orange": ("待定", "#C55A11"),
             "$red": ("无效", "#C00000"), "$mid": ("前提", "#1F4E79")}
    half = (len(EXPS) + 1) // 2
    els = []
    for col, group in ((0, EXPS[:half]), (1, EXPS[half:])):
        x = 22 if col == 0 else 486
        for i, e in enumerate(group):
            y = 94 + i * 36
            g = e["group"].split("<br/>")[0]
            for t in ("<strong>", "</strong>"):
                g = g.replace(t, "")
            g = g.replace("long_runs/", "")[:30]
            els.append(txt(f"l{col}{i}", [x, y, 384, 18],
                           f"{e['code']}　{e['name'][:14]}", 9.6, "$text"))
            els.append(txt(f"g{col}{i}", [x, y + 15, 384, 16], g, 8.2, "$gray"))
            word, colr = SHORT.get(e["vcolor"], ("见结果", "#595959"))
            els.append(txt(f"v{col}{i}", [x + 388, y, 62, 18], word, 9.4, colr, True,
                           align=["right", "top"]))
    els.append(txt("lg", [22, 464, 900, 32],
                   "有效　无效　待定　前提　　每行 = 一个实验页，第二行是它的实验组目录（详见后文）",
                   10.5, "$gray"))
    return page("全景：18 个实验页 → 实验组 → 判定", "两栏共 18 行；实验组为真实 run 目录", els, no)


def closing(no):
    els = []
    els += sec("本周 7 条没烧卡就判伪的方向", 32, 96, 900,
               "E2 WNS mask（路径 0–2% 走宏间 net）· E3 朝向（proxy 与真值背离）· E4 排序（sd 盖过效应）· "
               "E5 紧凑化（全部 ＜ 1 sd）· D3 PPO 信号触发（|ρ|＜0.3、符号乱翻）· D4 内层特征（CV 变差）· "
               "B3（uniform 不普适——负结果也是结论）", h=62, tone="$deep")
    els.append(img("f1", [32, 176, 440, 210], "figures_gm/fig1_effects_vs_noise.png"))
    els.append(img("f6", [492, 176, 440, 210], "figures_gm/fig6_circuit_noise.png"))
    els.append(txt("n1", [32, 394, 900, 62],
                   "<strong>方法学三条：</strong>① 先门禁后烧卡（本周省下 ≈ 7 条线）② 默认关闭必须逐位一致"
                   "（mc_ctrl ≡ cong_ctrl 逐 seed 相同）③ <strong>选电路先看 sd</strong>——sb4 的 27M "
                   "曾把 22M 的排序效应埋掉（E4）。", 11.3))
    els.append(txt("n2", [32, 460, 900, 42],
                   "<strong>下周：</strong>surrmix 扩 sb4/sb1（系数已在）· sb7 surtrig（R²=0.721）· "
                   "surtrig 的「同起点只切触发」对照 · 等 warmdir 跑完（sb4 18/30、sb7 7/30）。", 11.3))
    return page("收束：省下的卡比跑出的结论更值钱", "左：本周效应量 vs 噪声带；右：各电路 seed 噪声", els, no)


def main():
    os.makedirs(os.path.join(DECK, "exps"), exist_ok=True)
    pages, slugs = [], []
    pages.append(cover(1))
    slugs.append("01_cover")
    pages.append(guide(2))
    slugs.append("02_guide")
    pages.append(overview(3))
    slugs.append("03_overview")
    no = 4
    for e in EXPS:
        pages.append(exp_page(e, no))
        slugs.append(f"{no:02d}_{e['code'].lower()}")
        no += 1
    pages.append(closing(no))
    slugs.append(f"{no:02d}_closing")

    names = []
    for pg, slug in zip(pages, slugs):
        name = f"exps/{slug}.page"
        with open(os.path.join(DECK, name), "w", encoding="utf-8") as fh:
            yaml.safe_dump(pg, fh, allow_unicode=True, sort_keys=False, width=400)
        names.append(name)
    spec = dict(THEME)
    spec["pages"] = names
    with open(os.path.join(DECK, SPEC), "w", encoding="utf-8") as fh:
        yaml.safe_dump(spec, fh, allow_unicode=True, sort_keys=False, width=400)
    print(f"wrote {SPEC} with {len(names)} pages")


if __name__ == "__main__":
    main()
