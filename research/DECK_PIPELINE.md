# 答辩材料的制作流水线（deck_mine）

> 2026-12-03 建立。目的：答辩 deck 不再是「一个 py 脚本画 20 页」，而是
> **一页一个 YAML 文件 + 一个渲染器**，改字/换图只动那一页，且每页的数字都能追到 CSV。
> 本文只讲怎么做；结论见 [`LEDGER.md`](LEDGER.md)，机制问答见 [`MECHANISM_QA.md`](MECHANISM_QA.md)。

---

## 1. 目录结构（全部在 `.local/创新实践/`，已 gitignore）

```
.local/创新实践/
├── 创新实践.pptx                     # 主 deck（22 页：背景 + 6 方向 + 负结果）
├── 方法1_奖励口径与自适应.pptx        # 3 页
├── 方法2_方向与开局库.pptx            # 5 页（相关性 3 页 + 开局库 2 页，合并）
├── 方法3_评估优化.pptx                # 5 页（次数 / 位置 / 触发式设计 / 触发结果 / 工程）
├── 方法4_系数退火.pptx                # 3 页（目的 / 策略 / 结果）
└── deck_mine/                        # ★ 源文件
    ├── 创新实践_v3.pptd              # 每份 deck 一个 spec
    ├── 方法1_奖励口径与自适应.pptd
    ├── 方法2_方向与开局库.pptd
    ├── 方法3_评估优化.pptd
    ├── 方法4_系数退火.pptd
    ├── method1/ corr/ opening/ method2/ eval/ anneal/   # page 文件（按用途分目录）
    └── figures/                      # 每页的图（.png + .svg 各一份）
```

**约定**：`pages/*.page` 是内容，`figures/*` 是图，`.pptd` 只存主题 + 页序。
换主题只改 `.pptd`，不动任何 page。

## 2. 文件格式（自定义，不是 OOXML）

### `.pptd`（deck）
```yaml
version: method1
title: 方法 1：奖励口径 + 外层自适应
size: [960, 540]
theme:
  colors: {primary: "#1F4E79", mid: "#2E75B6", light: "#9DC3E6",
           xlight: "#DEEBF7", bg: "#F4F9FD", text: "#262626",
           gray: "#595959", red: "#C00000", green: "#2E7D32"}
  textStyles: {pageTitle: {...}, body: {...}, small: {...}}
  tableStyles: {default: {cellStyle: {...}, firstRowStyle: {...}}}
pages: [method1/01_dataflow.page, ...]      # 顺序 = 页码
```

### `.page`
```yaml
pageType: content
background: {type: solid, color: $bg}
elements:
  - elementId: t                # 元素 id（渲染出错时能定位到它）
    elementType: text           # text | shape | image | table | chart
    bounds: [x, y, w, h]        # 单位 px（960×540 画布）
    content:
      text: "<strong>粗</strong>：<span style='color:$mid'>彩色</span>"
      fontSize: 12              # px；×0.75 = pt
      color: $primary           # $key 会去 theme.colors 里查
      align: [center, top]
```
- `image`：`src: figures/x.png`，`fit: {mode: contain|stretch}`
- `table`：`columnWidths`（比例）、`rowHeights`（**个数必须等于 rows 行数**，否则 IndexError）
- `chart`：只支持 `radar`（spokeAxis 的 min/max 决定 0 点位置；`min=-v, max=+v` ⇒ 0 在半径一半）

## 3. 渲染

```bash
# 单份（--spec 必须给，因为一个目录里有多份 pptd）
python script/render_pptd.py --deck .local/创新实践/deck_mine \
    --spec 方法3_评估优化.pptd --out .local/创新实践/方法3_评估优化.pptx
```
- 目标 pptx 被 PowerPoint 占用时会 `PermissionError` → 先渲染到 `_new.pptx`，关闭后覆盖；
- 渲染器限制：`line` 形状被当成矩形；`chart` 只画雷达（用 matplotlib 画完嵌成图片）。

## 4. deck → 脚本 对照

| deck | 生成脚本 | 图 |
|---|---|---|
| 创新实践（主） | `script/build_innovation_deck.py` | `figures/figB*`、`figW*` |
| 方法1 | `script/build_method1_deck.py` | `make_method1_figure.py` → `fig_method1_dataflow` |
| 方法2 | `script/build_merged_deck.py`（合并 `build_corr_deck.py` + `build_opening_deck.py` 的 page） | `fig_corr_run/shortrun/heavy`、`fig_opening_alpha` |
| 方法3 | `script/build_eval_deck.py` | `fig_eval_count/schedule/trigger/trigger_design` |
| 方法4 | `script/build_anneal_deck.py` | `fig_anneal_schedule/result` |
| EXPlace 流程 / PPA 图 | `script/make_explace_flow_figure.py`、`make_ppa_diagram.py` | `fig_explace_flow`、`fig_ppa_flow` |

**重做顺序**：先跑 figure 脚本（重画图）→ 再跑 deck builder（重写 page）→ 最后 render。

## 5. 配色标准

以 `创新实践_v3新主题.pptx` 为准（从该 pptx 的 slide background + shape fills 统计得来）：

| 用途 | 色值 | 说明 |
|---|---|---|
| 页底 | `#F4F9FD` | 22/22 页都用它 |
| 色带 / 表头 | `#DEEBF7` | 出现 31 次 |
| 主色 | `#2E75B6` | 32 次 |
| 浅色（序号/装饰） | `#9DC3E6` | 6 次 |
| 深色（标题） | `#1F4E79` | 主题 dk1 |
| 语义红 | `#C00000` | 失败/警告 |
| 语义绿 | `#2E7D32` | 我们新增/正向 |

matplotlib 出图时也要用这套色，并且 `rcParams["svg.fonttype"] = "none"`，
保证 SVG 里是 `<text>`（Inkscape 可改字），不是字形路径。

## 6. 硬规则

1. **数字不手写**：任何出现在页面上的数值必须由脚本从 `physical_evaluations.csv` /
   `reward_weights.csv` / `fig_numbers.json` / `LEDGER.md` 现算；
2. **区分口径**：`fixed_step`（EXPlace 原口径）与 `uniform`（科学对照）不能混；
3. **画完自查**：几何图跑坐标检查（端点是否在框边、线段是否穿框），
   统计图缩成 ~600px 缩略图读回来确认标签不重叠；
4. **一页一个论点**：标题写"发现"而不是"操作"（例：`权重自己漂向 df —— 3 个 seed 同向`）。

## 7. 踩过的坑

| 症状 | 原因 | 解法 |
|---|---|---|
| 字符串语法错误 | 中文句子里用了 ASCII 双引号 | 内层用 `「」` |
| 页面上字形是方块 | YaHei 缺 `⇒`(U+21D2)、`✅/❌/🔶` | 换成 `→`、`●`、`×` |
| 打印时 `UnicodeEncodeError: gbk` | Windows 控制台是 GBK，遇 `−`(U+2212) 崩 | 子进程加 `PYTHONIOENCODING=utf-8` |
| 标题看起来是空的 | 上面的 GBK 崩溃让检查脚本提前退出（不是渲染问题） | 同上；或写文件再读 |
| 表格 `row index out of range` | `rowHeights` 比 rows 多一项 | 两者长度对齐 |
| 大标题里是副标题 | `page(els,no,title,subtitle,notes)` 形参顺序写错 | 已修（提交 `7bbdc2c`） |
