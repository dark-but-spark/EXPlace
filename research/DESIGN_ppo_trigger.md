# 用内层训练信号触发外部评估（PPO-signal trigger）

> 2026-12-04 立项。**只在评估侧**：不改策略、不改奖励、不改动作空间。
> 与"排序 / 朝向 / WNS mask"三条已关闭的轴无关，和现有 `evaluation_trigger` 正交。
> 目的：把"每 200 episode 或 surrogate 预测变好才评估"换成**"策略稳定了才评估"**。

---

## 1. 动机

现在的触发信号全部来自**环境侧**（掩码代价 → 预测 gp_hpwl，或 `scaled_reward`）。
但一次评估真正想要的是"**当前策略水平**"，而这个水平能不能被可信地测出来，取决于
**策略是否已经稳定、价值函数是否可信**——这两个量在内层训练里每 10 个 episode 就算出来了，
现在却全部丢掉。

两个互补的问题：

| 信号来源 | 回答什么 | 现状 |
|---|---|---|
| 环境侧（现有）| 布局质量是不是在变好 | ✅ surrogate / reward 触发 |
| **优化侧（本方向）** | **策略是否已settle、回报是否可信** | ❌ 未记录、未使用 |

## 2. 记录什么（已实现，只读，不改训练行为）

`src/agent.py::_write_ppo_stats()`，每次 PPO 更新（buffer 满）追加一行
`<log_dir>/ppo_stats.csv`：

| 列 | 含义 | 为什么可能有用 |
|---|---|---|
| `episode` | 触发该更新的 episode 计数 | 与 `physical_evaluations.csv` 对齐 |
| `update_idx` | `training_step` | 审计 |
| `action_loss` | PPO clipped surrogate 均值 | 策略目标的噪声水平 |
| `value_loss` | critic 的 smooth-L1 | 回报可预测性 |
| `entropy` | 动作分布熵（50,176 路 softmax 的均值熵）| 探索是否收敛；平台期 = 策略不再乱动 |
| `kl_abs` | `mean|logp_old − logp_new|`（近似 KL）| 策略改动幅度；小时评估更代表"当前水平" |
| `clip_frac` | `ratio` 超出 `±clip_param` 的比例 | 同上，PPO 的"饱和"程度 |
| `adv_std` / `adv_absmean` | 优势的幅度 | 优势全是噪声时，评估信息量低 |
| `critic_ev` | `1 − var(target−value)/var(target)` | 价值函数解释方差；高 = 回报可信 |

实现细节：
- 只在**最后一个 epoch** 的 minibatch 上采样，避免每步都算熵（50k 路 softmax 不便宜）；
- `args.ppo_stats`（默认 True）可关；写 CSV 失败被 try/except 吞掉，**绝不影响训练**；
- 因为只读、不改梯度，**与历史 run 可比**（这一点很重要：不需要重跑旧实验）。

## 3. 怎么用（三步，全部 0 GPU，除最后一步的 A/B）

1. **相关性（离线）**：`script/analyze_ppo_stats.py` 把每条物理评估对齐到它之前最近一次更新，
   算「信号 vs 本次评估相对前一 best 的改善量」的 Spearman。
   判据：某个信号的 |ρ| > 0.4 且方向可解释，才值得做触发。
2. **触发模拟**：同一脚本用「`kl_abs` < 阈值 且 熵变化 < tol」当触发条件，统计
   触发次数与"命中真实改善"的比例，与固定间隔（15 次）比较。
3. **A/B（占卡）**：`evaluation_trigger: {mode: ppo_plateau, kl_thr, ent_tol, min_gap, max_gap}`
   对比现有 `surrogate` 触发，`reward_weight_mode: fixed`、3 seed、同一电路。

## 4. 预期与反例（先写下去，防事后编故事）

- **预期**：KL/熵回落之后再评估，单次评估更能代表策略水平 ⇒ 同样的**评估次数**下，
  best 曲线更平（少"评到半路状态"）。
- **反例风险**（必须承认）：
  1. 优化平台 ≠ 设计质量平台：HPWL 可能还在缓慢下降，而 KL 已经很低；
  2. 熵在 50k 路 softmax 上极不稳定（n=4 观测时更甚），阈值难定；
  3. 与 `surrogate` 触发可能高度重合（都偏向"没什么变化时才评"），届时只能算更好的实现，不算新机制。

## 5. 与现有机制的关系

| 机制 | 触发依据 | 备注 |
|---|---|---|
| 固定间隔（eval=100/200）| episode 计数 | 现状基线 |
| `trig_eval` | `scaled_reward` 变化 ≥3% | R30 |
| `surtrig` | 预测 gp_hpwl 改善 ≥3% | R30 更正：评估减半、质量≈trig |
| **`ppo_plateau`（本方向）** | **内层 KL/熵/EV 稳定** | 未实现，先记录信号 |

## 6. 落地状态

| 项 | 状态 |
|---|---|
| `agent.py` 记录 8 个信号 → `ppo_stats.csv` | ✅ 已实现（默认开，只读）|
| `main.py` 把 `episode_counter` 传给 `agent.update()` | ✅ |
| `script/analyze_ppo_stats.py`（相关性 + 触发模拟） | ✅ 已实现，等新 run 产出 `ppo_stats.csv` |
| `evaluation_trigger.mode = ppo_plateau` | ⬜ 未实现（等第 1 步的相关性结果）|
| A/B（sb4/sb18 × 3 seed） | ⬜ 未排 |
