# DAS-MP（df 掩码细分）与「开局库」的接口约定

> 2026-12-01。回答两个问题：**① 改 DAS-MP 会不会影响开局库的生成？② 会不会让后续训练接口不齐？**
> 结论前置：**不会影响开局库的"结构"，但会让它的"数值"全部失效；接口不会"不齐"，前提是引入 `mask schema` 版本并 fail-fast。**

---

## 0. 现状（本文件撰写时的真实状态）

| 项 | 现状 |
|---|---|
| `df_mask_mode` | **未实现**，`main.py` 现在会校验：只允许 `single`，其它取值直接 `NotImplementedError`（不静默忽略） |
| df 掩码 | `place_env.get_dataflow_mask()`：单一 `dataflow_mat`（macro–macro，top-10% 剪枝）× 距离的连续加权 |
| `macro_clusters` | **已存在**（`community_partition()`，sb18: 57 宏 → 30 簇），已被 `hier` 掩码使用，也用于 state 重排 |
| 标准单元网表 | **本地就有**：`benchmarks/iccad2015.ot/superblue18/superblue18.v`（85 MB）、`superblue18_prototype.def`（55 MB）⇒ A3a 不需要找数据 |
| 开局库 | `opening_weights(alpha)` 只定义在 **mask schema v1**（`[reg,hier,df,wire,port]`）上；换 mask 集合会被 `apply_reward_opening` 直接拒绝 |

---

## 1. 它到底拓展了哪个"维度"

**不是**把优化维度从"4 维权重"扩成"7 维权重"——**权重仍然是那些 mask 上的单纯形**。
DAS-MP 改的是 **reward 的输入表示**：把 `df` 这一个通道，从一个粗粒度信号（macro–macro 距离加权）
换成**分层的 dataflow**（按连接类型拆成多张图，或加入 cell-cluster 层）。

| 维度 | 现状 | DAS-MP 之后 |
|---|---|---|
| **特征表示**（proxy 是什么） | 1 个 df 通道 | 1 个 df 通道（内部由多张子图合成）**或** 多个 df 子通道 |
| **权重参数化** | 4 个可学 mask 的单纯形 | 不变（除非把子通道都做成可学） |
| **开局库** | `alpha` → `[reg,hier,df,wire,port]` | 若子通道不可学：**同一套接口，换 df 的实现**；若子通道可学：**schema 变了** |

⇒ 表述建议：
> ❌ "我们把优化维度从 4 扩到 7"
> ✅ "我们**升级了 df 这个通道的表示**（macro-only → 分层 dataflow），权重空间不变"

**两种可选设计（先选小的那个）**

| 设计 | 做法 | 对开局库的影响 | 工作量 |
|---|---|---|---|
| **D1 合成式（推荐先做）** | `df_mask = w1·M_macro_macro + w2·M_macro_cluster + w3·M_cluster_cluster`，权重固定（如 .6/.3/.1），**对外仍是 1 个 df 通道** | **零 schema 变化**；但 `alpha` 的标定值要重跑（df 信号变了） | 小（只改 `get_dataflow_mask` + 预处理存簇 ID） |
| D2 拆通道式 | `df_1..df_4` 各成一个 mask（`used_masks` 变 7–8 个） | **schema v2**：`trade_off_coeff` 长度、`weight_df*` 列、learner 的 `min_weight*K`、所有按 mask 名索引的脚本都要改；开局库必须另建一版 | 大（接口全线） |

---

## 2. 对开局库生成的影响（回答"会不会影响"）

**结构不受影响，数值全部失效。** 具体：

1. 开局库的条目是 `(电路, alpha) → trade_off_coeff`。D1 下这仍然是 5 个数，**接口不变**；D2 下向量长度变，**必须新建 v2 版本的库**。
2. **但 E10 网格标定出来的最优点（df .50 / hier .20 / reg .10）是在 macro-only df 上测的**。
   df 信号一旦变化，`corr(df)`、`df=.20 行贴基线`、`df 与 reg 混淆的形状`都会变 ⇒
   **`alpha` 必须在新掩码下重新标定**（至少 3 格 frozen 网格 × 3 seed），不能沿用 v1 的值。
3. 因此规则写死：
   - **同一 `mask schema` 内的开局库可复用**；
   - **跨 schema 禁止迁移**（`apply_reward_opening` 已经会 raise，这正是我们想要的"不静默"）。

---

## 3. 会不会导致训练接口不齐（回答"会不会"）

D2 情况下**会**，而且是全线；D1 情况下**不会**。清单（D2 必须同时改的 8 处）：

| # | 位置 | 改动 |
|---|---|---|
| 1 | `config.used_masks` | 加 `df_1..df_4`（并决定它们是否 `learnable`） |
| 2 | `config.trade_off_coeff` | 长度 5 → 8（`main.py` 只校验长度，不校验和） |
| 3 | `adaptive_reward.OPENING_MASK_ORDER` / `opening_weights` | 向量定义变；`apply_reward_opening` 的 `used_masks` 校验会拦住旧库 |
| 4 | learner | `learnable_budget = sum(coeff[learnable])` 必须仍为 0.95；`min_weight*K ≤ budget`（K 变多 ⇒ 0.02*7=0.14，仍 OK 但要注意） |
| 5 | `reward_weights.csv` | 列名 `weight_df` → `weight_df_1..4`、`corr_df*` 同理 |
| 6 | `probe_direction.py` | `MASK_ORDER`/`LEARNABLE` 写死 5 个名字 |
| 7 | 归档/画图/汇总 | `export_fig_numbers.py`、`plot_group_meeting*.py`、`archive_queue_*.py` 里按 mask 名索引 |
| 8 | 历史结论 | E10 的 `[.10,.20,.50,.15]`、C 臂、方向库条目**全部不能在 v2 上复用** |

**降低风险的做法**：引入 `mask_schema` 概念（现在是隐式的）：
- `mask_schema = "v1:" + ",".join(used_masks)`，写进 `resolved_config.yaml` 与归档 README；
- 开局库/Directions 文件按 schema 分节；
- 任何跨 schema 的复用直接报错（`apply_reward_opening` 已实现，D2 时把校验从"精确等于 v1"改成"查 schema 注册表"）。

---

## 4. 建议的实施顺序（D1 优先）

| 步 | 内容 | 成本 | 判据 |
|---|---|---|---|
| **0** | **离线诊断**：用现有 placement + PPA 记录，比较 `df(single)` 与 `df(single + macro_cluster)` 的 mask IoU 与"与 HPWL 的相关性"；**同时看 `df_cluster` 与 `hier` 的相关性**（hier 已用簇，二者可能共线） | 0 GPU，半天 | IoU > 0.9 且相关性提升 <0.05 ⇒ 停，不做了 |
| 1 | 实现 D1（合成式）：`df_mask_mode: cluster`，`env_utils` 落盘 `macro_cluster_id` | 1–2 天 | — |
| 2 | **frozen 3 格 × 3 seed** 重新标定 `alpha`（df .30/.40/.50，hier .20） | 9 run ≈ 15 GPU·h | 新最优点 vs 旧 260.3M，差 ≥3M 才算有意义 |
| 3 | 若 2 赢了，再考虑 A3a（从 `.v`/`.def` 抽 cell cluster）与 D2 | 3–5 天 + 重标定 | 同 step 2 的判据 |

**一句话**：**先做 D1（不改 schema）、先做离线诊断（0 GPU）、先重标定再谈复用**——这样"开局库"和"训练接口"都不会被打断。
