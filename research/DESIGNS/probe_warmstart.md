# 实验设计：探针 warm-start（probe → direction → 正式训练）

> 实验族 ID：`probe_warmstart`
> 建立：2026-11-24　状态：**探针阶段已启动**

## 1. 要回答的问题

在**总训练预算相同**的前提下，「先花 n 轮探出方向、再据此 warm-start 训练 m 轮」是否优于
「不做探针、直接训练 m+n 轮」？

这是一个**策略效率**问题，不是「哪个权重更好」问题。

## 2. 背景（已有的三个事实）

1. `trade_off_coeff` 在 `ppa_correlation` 模式下是**先验起点**，不是固定奖励
   （`adaptive_reward.py:78`：`prior = initial_weights / budget`；每次更新
   `0.75*learned + 0.25*prior`）。
2. `df` 是唯一跨 benchmark 一致为正的 PPA 预测项；`reg` 符号随电路翻转。
3. 已跑过的 warm-start（B 臂：df-heavy 初始 + adaptive）优于原始初始（A）和冻结（C）：
   sb18 -3.06%、sb1 -9.38%。

**但 B 臂的「df-heavy 方向」是从一个已跑完的 3000 轮 run 里拿的**——那是「事后才知道的方向」。
真实场景下方向必须**先花时间探出来**。本实验就是要量化这个「探」的成本是否值得。

## 3. 实验臂

| 臂 | 流程 | 探针 | 正式训练 | 总轮次 |
|---|---|---|---|---|
| **P** | 500 轮探针（eval=50）→ 提取方向 → warm-start | 500 | 3000 | **3500** |
| **B0** | 直接训练，EXPlace 原始初始权重 | 0 | 3500 | **3500** |
| **B0-uniform**（消融） | 直接训练，uniform 初始 | 0 | 3500 | **3500** |

### 为什么主对比用 EXPlace 原始权重
- 这就是「没有 heavy、没有探针」的字面含义，是论文基线；
- P 臂的探针也从同一权重出发，两臂起点一致；
- 结论可直接说成「从 EXPlace 自己的权重出发，花 500 轮探方向 vs 直接训 3500 轮」。

### 为什么还要加 B0-uniform
**必须排除一个混淆**：EXPlace 的 `[0.45,0.20,0.15,0.15]` 本身就是一个 reg-heavy 的**坏起点**。
P 臂的优势可能来自两种完全不同的机制：

- (a) 探针发现了**额外信息**（真本事）
- (b) 只是**逃出了一个坏默认值**（uniform 起点也能做到）

判读：

| 观察 | 结论 |
|---|---|
| P ≫ B0(EXPlace) 且 P ≈ B0(uniform) | 收益主要来自「逃出坏默认」，探针只是便宜的逃离手段 |
| P ≫ B0(EXPlace) 且 P ≫ B0(uniform) | 探针带来额外信息，是真本事 |

uniform 必须用 **0.2375**（=0.95/4），不能用 0.25：否则 learnable 和 =1.0，再加 port 0.05
= 1.05，违反「总权重=1」的不变式（见 `EXPERIMENTS.md`）。

## 4. 探针设计

| 项 | 值 | 理由 |
|---|---|---|
| 轮次 n | 500 | 8 个 batch，PPO 有基本训练量 |
| eval 间隔 | 50 | → 10 次物理评估 |
| min_observations | 4 | 第 4 次（ep200）起更新，共 7 次更新 |
| 初始权重 | EXPlace 原始 | 不预设方向，避免偏置 |
| 模式 | ppa_correlation | 与正式训练一致 |

**为什么 500 而不是更短**：实测 ep450（n=10）时方向已明确（sb18 seed3 df=0.535，接近
15000 轮收敛值 0.604），但 n≤4 时秩相关无方差（`_rank_correlation` 在 `ptp≤1e-12` 时返回 0），
n=5~7 出现过反向抖动。500 轮是「足够稳 + 足够便宜（~20 min）」的折中。

## 5. 方向提取（`script/probe_direction.py`）

```
读 probe 的 reward_weights.csv
  → 只用 updated==1 的行（排除 episode 0 种子行）
  → 取样：last（默认）或 best（正相关和最大，抗噪）
  → corr_* 决定排序（报告用）
  → weight_* 归一化后写入 trade_off_coeff（已含方向+幅度）
  → 生成 config，episode 覆盖为 3000
```

**已知风险**：探针只有 ~7 次更新，Spearman 精度有限。

### 实测结果（阶段 0/1 探针，500 轮，`--select last`）

| benchmark | seed | 相关性排序 | corr_df | corr_reg | 探出 df 权重 | 判断 |
|---|---|---|---|---|---|---|
| superblue18 | 3 | df > wire > hier > reg | **+0.954** | -0.255 | 0.557 | ✅ 清晰 |
| superblue18 | 7 | df > wire > hier > reg | +0.442 | -0.042 | 0.304 | ✅ 清晰 |
| superblue1 | 3 | **wire** > df > reg > hier | +0.207 | -0.255 | 0.179 | ⚠️ 与 sb18 相反 |
| superblue1 | 7 | hier > df > reg > wire | **-0.012** | -0.620 | 0.208 | ⚠️ **无方向**（几乎全负）|
| superblue1 | 11 | **hier** > df > wire > reg | +0.818 | +0.103 | 0.275 | ⚠️ hier 主导，与 sb18 不同 |

**结论（重要）**：
- **superblue18 上探针有效**：两个 seed 一致给出 `df` 主导，且 seed3 探出的 df=0.557
  与 15000 轮收敛值 0.604 只差 0.05 —— 500 轮就探到了收敛方向。
- **superblue1 上探针不稳定**：三个 seed 互斥（wire / 无方向 / hier）。
  推测原因：sb1 设计更大、每次物理评估约 250s、PPA 波动更大，7 个观测点不足以定方向。

**处理决定（2026-11-25）**：**不做挑选，sb1 照跑**（方案 A）。理由：我们要评估的是
「探针流程」本身，不是「精选出来的好方向」。sb1 若跑输，恰好如实反映「探针在该设计上
不可靠」——这是有价值的负结果，比 cherry-pick 更有信息量。结果会标注此局限。

**后续可选改法**（若 sb1 P 臂确实失败）：把 sb1 探针延长到 1500 轮（30 次观测），
或改用多 seed 共识方向。

## 6. 判读指标

1. **最终 PPA**：P vs B0 vs B0-uniform 的 best / final GP-HPWL。
2. **等效性**：P 在 3000 轮时是否达到 B0 在 3500 轮的水平（等效即说明探针净收益为正）。
3. **方向一致性**：探针方向 vs 长跑收敛方向是否吻合（验证探针可靠性）。

## 7. 覆盖范围

- benchmark：`superblue18`、`superblue1`
- seeds：`3 7 11`（**每 seed 独立探针**，保证每臂预算严格 3500 轮）
- 配置：`config/adaptive_global_probe500.yaml`、`config/adaptive_global_base3500.yaml`、
  `config/adaptive_global_base3500_uniform.yaml`，以及脚本生成的 `probe_warm_*.yaml`

## 8. 已知风险与对策

| 风险 | 对策 |
|---|---|
| OpenTimer 偶发 JSON 解析崩溃（`parse_error ... unexpected end of input`，exit 134） | `RESUME=1` 补跑；该失败与配置无关 |
| 某次评估返回 NaN → `ValueError: PPA metrics must be finite` 让任务崩溃 | 待改进（见 `code-cjy/TODO.md` 健壮性项） |
| 探针 10 次观测噪声大 | 双提取（last/best）比对；必要时延长探针 |
| 两臂 GPU 争抢导致时长不可比 | 按批次独占跑，不混跑 |

## 9. 执行计划

| 阶段 | 内容 | 任务数 |
|---|---|---|
| 0 | probe: sb18 s3/s7 | 2（进行中） |
| 1 | probe: sb18 s11 + sb1 s3/s7/s11 | 4 |
| 2 | P 臂 sb18×3 + B0 臂 sb18×3 | 6 |
| 3 | P 臂 sb1×3 + B0 臂 sb1×3 | 6 |
| 4 | B0-uniform sb18×3（消融） | 3 |

阶段 2~4 需等 `heavy_direction` 实验（H1/H2）释放 GPU。
