# 实验设计：待实现的代码侧消融

> 实验族 ID：`pending_code_ablation`
> 建立：2026-11-24　状态：**全部未实现**

这些实验都需要先改代码，所以归入本文件而不是 QUEUE 的可执行区。全部设计为**开关**，
默认关闭（行为 = 现状），保证 baseline 可复现。

## A1. SE 通道注意力（HMPlace 启发）

**开关**：`use_se_attention: false`（默认）

| 项 | 内容 |
|---|---|
| 假设 | 在 actor 的 CNN 编码器里插 SE（Squeeze-Excitation）block，能提升特征提取 |
| 位置 | `src/model/cnn.py`（actor 编码器），**不是** mask 计算，**不是**奖励合成 |
| 实现 | Squeeze（全局平均池化）→ Excitation（两层 FC + ReLU/Sigmoid）→ Scale（逐通道乘） |
| 消融臂 | CNN（现状）/ CNN+SE / （可选）换 attention |
| 判读 | mean best GP-HPWL + 训练墙钟（SE 增加的计算量） |
| 风险 | SE 收益可能很小（HMPlace 是在 ISPD2005 上验证，与我们设置不同）；必须同 seed 配对 |

> **注意**：HMPlace 的「attention」是**通道注意力**，不是 transformer 自注意力；它的
> 「mask」是**合法性/重叠消除掩码**，与我们 reward 分解掩码同名不同义。别混淆。

## A2. PPA surrogate（PPAPlace 启发）

**开关**：`use_surrogate: false`（默认）

| 项 | 内容 |
|---|---|
| 假设 | 用 proxy 成本预测 PPA，可做 checkpoint 排名/早停，省掉物理评估 |
| 数据 | ✅ 已有 298 行 `surrogate_dataset.csv`（21 任务）+ 新增对齐日志 `surrogate_observations.csv` |
| 已验证 | 排名相关性：df↔gp_hpwl Spearman +0.37~+0.40，df↔tns -0.39~-0.66 |
| 下一步 | 训一个回归/排序模型；**先只用于 checkpoint 排名，不直接改 PPO reward** |
| 借鉴 | PPAPlace：post-GRT 标签（快 9×）、混合尺寸表示（宏+标准单元+RUDY）、GAT 编码 netlist |
| 风险 | 需要 post-GRT 标签 → 要跑 GRT，成本高；预测器可能过拟合到特定设计 |

## A3. df 掩码细分（DAS-MP 启发）

**开关**：`df_mask_mode: "single"`（默认）；`"dasmp"` 启用细分

| 项 | 内容 |
|---|---|
| 现状 | `get_dataflow_mask` 只算 `Σ(distance × dataflow_mat[a,b])`，即**macro–macro 单一连接** |
| 细分后 | 拆成 4 个子掩码：`df_direct`（macro-macro 直连）、`df_indirect`（共享 cell cluster）、`df_1hop`（macro-cluster）、`df_2hop`（macro-cluster-cluster） |
| 目的 | 让 learner 分辨「哪种连接最能预测 PPA」（现在只有一个聚合 df 信号） |
| 可行性 | Type 1/2 现有数据够（`dataflow_mat` + `macro_clusters`）；**Type 3/4 需先从 netlist 抽标准单元 cluster** |
| 判读 | 各子掩码的 `corr_*` 与最终 PPA |
| 风险 | 若需补 cell cluster 抽取，工作量远大于「纯 mask 拆分」；先查 `preprocessed_data/*.pt` 里有没有现成 cluster 信息 |

## A4. 方向库（参数库）

**开关**：`--direction-from <name>`（默认无）

| 项 | 内容 |
|---|---|
| 目的 | 存每个电路收敛出的方向，新电路/新 seed 直接取用当 warm-start 起点 |
| 现状 | ✅ `script/probe_direction.py` 已能从探针 run 生成 warm-start config |
| 待做 | `config/directions.yaml`（方向库文件）+ `--direction-from` CLI（照抄 `--reward-weight-mode` 的覆盖写法） |
| 判读 | 探针实验（`probe_warmstart.md`）验证「探方向」的价值后，再决定是否值得建库 |

## 优先级建议

| 序 | 项 | 理由 |
|---|---|---|
| 1 | **A4 方向库** | 探针实验正在跑，配套工具最紧 |
| 2 | **A1 SE 注意力** | 纯模型改动、独立性强、可与现有实验并行 |
| 3 | **A3 df 细分** | 直接强化我们已证实的 df 发现 |
| 4 | **A2 surrogate** | 价值最高但成本也最高（要攒 GRT 标签） |

## 附：其它已设计但未跑的实验（不需改代码，见 QUEUE）

以下实验已设计但没有改动代码，因此放在 [`../QUEUE.md`](../QUEUE.md) 的 WAIT 区：
W1 探针 warm-start 阶段 1~4、W2 B0-uniform 消融、W3 H2 flaky 补跑、W4 ep15000 补 seed 11、
W5 用收敛值当开局点。
