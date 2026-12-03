# 相关工作清单（宏放置 / 顺序 / 目标进化）

> 2026-12-03 整理。所有链接都实际访问过（HTTP 200）。PDF 已下载到
> `.local/papers/eda_2026/`（gitignore，不入库）。
> 各条后面的「对我们」是**我判断的用处**，不是论文自己的说法；我只读了摘要，没有读全文。

## 一、直接对口：宏放置顺序

| ID | 标题 | 链接 | 对我们 |
|---|---|---|---|
| **2606.08904** | *Order Matters: Unveiling the Hidden Impact of Macro Placement Sequences via Proxy-Guided LLM Evolution*（OrderPlace）| [abs](https://arxiv.org/abs/2606.08904) · [pdf](https://arxiv.org/pdf/2606.08904) | **★★★ 唯一正面研究"顺序"的**：主张顺序不是预处理而是决定性变量（早期次优→不可逆多米诺），静态启发式（area/connectivity）不够，用 proxy-guided LLM 进化搜排序策略。我们的 `macro_order` 钩子正是它的弱化版（手工特征 + 可学权重），可作为 baseline 对照与引用 |
| 2512.23189 | *Agentic EDA*（综述）| [abs](https://arxiv.org/abs/2512.23189) · [pdf](https://arxiv.org/pdf/2512.23189) | 领域定位：把 AI4EDA 推进到"agent 编排 RTL→GDSII"（L3），可用来交代"我们处在哪一层" |

## 二、反范式：不做顺序的生成式方法

| ID | 标题 | 链接 | 对我们 |
|---|---|---|---|
| **2510.15897** | *DiffPlace: A Conditional Diffusion Framework for Simultaneous VLSI Placement Beyond Sequential Paradigms* | [abs](https://arxiv.org/abs/2510.15897) · [pdf](https://arxiv.org/pdf/2510.15897) | **★★★** 明说顺序 RL 的两个病：累积误差、为压 HPWL 把模块挤成密团导致布线热点。这条批评我们要能反驳（我们有 TNS/WNS 数据可查），也是"未来换范式"的对照 |
| 2604.23658 | *FlowPlace: Flow Matching for Chip Placement* | [abs](https://arxiv.org/abs/2604.23658) · [pdf](https://arxiv.org/pdf/2604.23658) | 硬约束采样做到零重叠、采样快 10–50×；我们的 legalization 每次 ~4.5 s，这块可以被"生成即合法"替代 |
| 2605.16451 | *Physics-Guided Geometric Diffusion for Macro Placement Generation*（MacroDiff+）| [abs](https://arxiv.org/abs/2605.16451) · [pdf](https://arxiv.org/pdf/2605.16451) | 推理期用显式梯度做物理引导——PPA 进布局的第三条路（既不进奖励也不进外层权重）|
| 2610.33099 | *EGGPlacer: Energy-Guided Generative Chip Placement* | [abs](https://arxiv.org/abs/2610.33099) · [pdf](https://arxiv.org/pdf/2610.33099) | 直接点出 **macro-only HPWL（mHPWL）忽略 std-cell 连接与空间需求**——这正是我们奖励里的 wire 项的偏差，值得在论文里正面回应 |

## 三、和我们外层权重学习同题异构

| ID | 标题 | 链接 | 对我们 |
|---|---|---|---|
| **2607.17398** | *CoEvoP&R: Co-Evolving Placement Objectives with Routing Feedback via LLMs* | [abs](https://arxiv.org/abs/2607.17398) · [pdf](https://arxiv.org/pdf/2607.17398) | **★★★** 把"目标函数"本身当搜索对象（LLM 生成候选目标项 + 布线反馈筛选）。两点可直接借鉴：①闭环用 **routing feedback**（比 post-route PPA 便宜一个量级）；②"目标项可增删"比我们"只调 4 个标量"更激进 |
| 2611.34472 | *DiversePlace: Diversity-Seeking Curriculum RL for Macro Placement* | [abs](https://arxiv.org/abs/2611.34472) · [pdf](https://arxiv.org/pdf/2611.34472) | 维护 HPWL 相当但彼此不同的布局档案，供下游选；与 QUEUE 里的"surrogate top-k 复评"是同一思路，可合并 |

## 四、主流补丁形态：初解 + 局部重排

| ID | 标题 | 链接 | 对我们 |
|---|---|---|---|
| 2610.06316 | *RollPlace: Improving Macro Placement via Monte Carlo Rollout Search* | [abs](https://arxiv.org/abs/2610.06316) · [pdf](https://arxiv.org/pdf/2610.06316) | 明确批评"传统顺序 RL 的顺序生成约束"，改用"初解 + 挑特定宏重排" |
| 2609.34452 | *Coarse-to-Fine Macro Placement via Evolutionary Search and Critical Macro Tuning*（C2FPlace）| [abs](https://arxiv.org/abs/2609.34452) · [pdf](https://arxiv.org/pdf/2609.34452) | 随机 rip-up & re-place 宏子集——"重排哪些、什么次序"就是顺序问题；critical macro tuning 与我们 critical-first 想法同源 |
| 2511.08054 | *Re²MaP: Macro Placement by Recursively Prototyping and Packing Tree-based Relocating* | [abs](https://arxiv.org/abs/2511.08054) · [pdf](https://arxiv.org/pdf/2511.08054) | 分组 + 组内顺序的联合调整（packing tree 重定位）|

## 五、Agent / VLM 路线

| ID | 标题 | 链接 | 对我们 |
|---|---|---|---|
| 2609.21263 | *PlaceReasoner-Beta: Reasoning-Driven Macro Placement and Benchmarking* | [abs](https://arxiv.org/abs/2609.21263) · [pdf](https://arxiv.org/pdf/2609.21263) | VLM planner + 几何/物理双 verifier 闭环，用下游物理反馈迭代 |
| 2607.18536 | *MAGE: Human-Like Macro Placement via Agentic Multimodal Reasoning* | [abs](https://arxiv.org/abs/2607.18536) · [pdf](https://arxiv.org/pdf/2607.18536) | 同类 agent 视角 |
| 2603.28733 | *See it to Place it: Evolving Macro Placements with Vision-Language Models* | [abs](https://arxiv.org/abs/2603.28733) · [pdf](https://arxiv.org/pdf/2603.28733) | 把布局图当输入做进化搜索 |

## 六、底座与基准（我们正在用的那批）

| ID | 标题 | 链接 | 备注 |
|---|---|---|---|
| 2211.13382 | MaskPlace | [abs](https://arxiv.org/abs/2211.13382) · [pdf](https://arxiv.org/pdf/2211.13382) | **我们 `macro_order=maskplace` 的出处**（netlist 索引序 + 聚类跟随）|
| 2306.16844 | Macro Placement by Wire-Mask-Guided Black-Box Optimization | [abs](https://arxiv.org/abs/2306.16844) · [pdf](https://arxiv.org/pdf/2306.16844) | wire mask 的出处 |
| 2306.14744 | ChiPFormer | [abs](https://arxiv.org/abs/2306.14744) · [pdf](https://arxiv.org/pdf/2306.14744) | 离线决策 Transformer |
| 2505.16445 | DAS-MP | [abs](https://arxiv.org/abs/2505.16445) · [pdf](https://arxiv.org/pdf/2505.16445) | 我们**已判伪**的那条线（与 hier 共线 0.88–1.00）|
| 2510.23472 | BBOPlace-Bench | [abs](https://arxiv.org/abs/2510.23472) · [pdf](https://arxiv.org/pdf/2510.23472) | 黑盒优化评测口径 |

## 七、图节点重要性（顺序打分用）

- 综述 *Centrality Measures in Networks*（检索结果，未取到 arXiv id）；
- *Node and Edge Eigenvector Centrality for Hypergraphs*（同上）。
- 我们实际实现的是**超图两步游走 PageRank**：`P = D_v⁻¹ H W D_e⁻¹ Hᵀ`、`W = 1/(|e|−1)`、
  `damping = 0.85`，见 `src/place_env/place_env.py::_pagerank_hg`。

## 八、下载位置

```
.local/papers/eda_2026/
  orderplace__2606.08904.pdf          diffplace__2510.15897.pdf
  coevopr__2607.17398.pdf             rollplace__2610.06316.pdf
  c2fplace__2609.34452.pdf            re2map__2511.08054.pdf
  diverseplace__2611.34472.pdf        flowplace__2604.23658.pdf
  macrodiff_plus__2605.16451.pdf      eggplacer__2610.33099.pdf
  agentic_eda_survey__2512.23189.pdf
```
（共 11 篇 / 51 MB，`.local` 不入库；其余条目需要时按上表链接再下。）
