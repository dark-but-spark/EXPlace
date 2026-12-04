# 步级功劳分配：A（折扣）vs B（GAE）vs C2（分段掩码奖励）

> 2026-12-04 立项。**只改"回报/优势怎么算"，不改奖励、不改网络结构。**
> 起因：`global` 粒度 + `global_reward_gamma = 1.0` ⇒ 同一 episode 内所有 step 的 target
> 完全相同，PPO 的 `advantage = target_v − V(s_t)` 只剩 critic 残差，中间步骤的梯度近似噪声。

---

## 1. 现状（代码事实）

```python
# place_env.py:471
learning_reward = total_reward if done else 0.0        # global 粒度：中间步 reward = 0

# agent.py::resolve_return_gamma
return_gamma = getattr(args, 'global_reward_gamma', 1.0)   # 所有 config 都是 1.0

# agent.py 反向扫
for i in range(T-1, -1, -1):
    if done[i] == 1: target = 0
    target = r[i] + return_gamma * target
```
⇒ `r_t = 0` 除最后一步，且 `γ = 1` ⇒ **target_t ≡ r_terminal**（全 episode 同一个数）。

## 2. A：`global_reward_gamma < 1` —— 一行配置，但会改动优化目标

`target_k = γ^{T−1−k} · r_terminal`，于是 target 不再是常数。代价是**目标变了**：
策略不再最大化"总回报"，而是最大化"折扣回报"，**早期宏的权重被压制**——而按 OrderPlace 的
"多米诺"论点，早期决定恰恰最重要。所以 γ 必须非常接近 1。

数值（解析式，`target_k = γ^{T-1-k}·r`；梯度质量按 `|A_k| ∝ target_k` 近似，V≈0 成长期）：

| γ | 有效视野 1/(1−γ) | sb18 (T=57) 首/末 target | sb4 (T=143) | sb7 (T=246) |
|---|---|---|---|---|
| 1.0 | ∞ | 1.000（全相同）| 1.000 | 1.000 |
| 0.999 | 1000 | 0.946 | 0.868 | 0.783 |
| 0.995 | 200 | 0.755 | 0.491 | 0.293 |
| 0.99 | 100 | 0.570 | 0.240 | 0.085 |
| 0.98 | 50 | 0.323 | 0.057 | 0.007 |
| 0.95 | 20 | 0.057 | 0.001 | 0.000 |

**前 25% 的步骤分到的梯度质量**（V≈0 时的代理指标）：

| γ | sb18 | sb4 | sb7 |
|---|---|---|---|
| 1.0 | 24.6% | 24.5% | 24.8% |
| 0.999 | 24.0% | 23.2% | 22.6% |
| 0.995 | 22.0% | 18.3% | 14.7% |
| 0.99 | **19.5%** | **13.1%** | **7.8%** |

⇒ 结论：
- **sb18（T=57）上 γ=0.99 只把早期份额从 24.6% 压到 19.5%**，相对温和；
- **sb4/sb7 上同样 γ=0.99 会把早期份额压到 13%/7.8%**，等于"只学后半段"——**不可接受**；
- 因此若用 A，γ 必须按电路长度调（sb18: 0.99；sb7: 0.999），这本身是个坏味道（超参随电路变）。

## 3. B：GAE —— 保持目标不变，只改"优势的估计"

**公式**：`δ_t = r_t + γV(s_{t+1}) − V(s_t)`，`A_t = Σ_{l≥0} (γλ)^l δ_{t+l}`，`returns = A + V`。

关键差别：**γ 可以是 1（目标不变），用 λ 控制信用视野**（衰减因子是 `γλ`）。
λ=1 退化为折扣 MC；λ=0 退化为 1 步 TD。视野 ≈ `1/(1−γλ)`。

### 3.1 主流实现方式（四种，按"抄起来最快"排序）

**① 反向循环（最通用；CleanRL / SB3 风格）**
```python
adv = torch.zeros_like(rewards); last = 0.0
for t in reversed(range(T)):
    nnt = 1.0 - dones[t]                      # 1 = 非终止
    next_v = values[t + 1] if t + 1 < T else 0.0
    delta = rewards[t] + gamma * next_v * nnt - values[t]
    last = delta + gamma * lam * nnt * last
    adv[t] = last
returns = adv + values
```
- 需要 buffer 里**每条 transition 存 `V(s_t)`**（我们现在的 `Transition` 只有
  `state/action/reward/action_log_prob/done`，所以要么加一列，要么在 update 里批量重算——后者内存翻倍）；
- 需要 `done` 正确标记 episode 边界（我们已有）。

**② 向量化（torch，无 Python 循环）**
`δ` 先算出来，然后 `A = W @ δ`，`W[i,j] = (γλ)^{j−i} (j ≥ i)` 的上三角矩阵。
O(T²) 内存；T = n_macro × buffer_size（sb18: 57×16≈912；sb7: 246×16≈3936）⇒ 3936² 太大，
**不适合我们**，除非按 episode 分块算。

**③ 库实现**（直接看它们的写法，不必依赖）
| 库 | 位置/接口 | 备注 |
|---|---|---|
| Stable-Baselines3 | `RolloutBuffer.compute_returns_and_advantage(last_values, dones)`，参数 `gae_lambda` | 与我们结构最像（buffer + epoch + minibatch）|
| Ray RLlib | `rllib/evaluation/postprocessing.py::compute_advantages`（`use_gae=True`）| 处理 truncation 最完整 |
| Tianshou | `tianshou.policy.GeneralizedAdvantageEstimation` | 作为 Policy 包装器，需 buffer 存 value |
| TorchRL | `torchrl.objectives.value.GAE` | 张量化、支持批量 |
| CleanRL | `ppo.py` 里的 20 行循环 | 抄这段最快 |

**④ 势函数整形（等价视角，最小改动）**
`r'_t = r_t + γΦ(s_{t+1}) − Φ(s_t)`，取 `Φ = V`（或 `Φ = −累计掩码代价`）。
- 理论保证：**不改变最优策略**（Ng et al. 1999）；
- 实现只有 3 行（在 env 返回 reward 处或 agent 存储时加一项）；
- 风险：`Φ=V` 会与 critic 的目标耦合（V 在变），实践中要 detach 并降低整形权重。

### 3.2 在我们代码里的最小改动

| 步骤 | 改动 | 量 |
|---|---|---|
| 1 | `Transition` 加一列 `value`；`select_action` 顺带返回 `V(s_t)`（critic 反正已经算了） | ~10 行 |
| 2 | `update()` 里把反向扫换成 GAE 循环（γ 保持 1，`gae_lambda` 进 config，默认 0.95） | ~15 行 |
| 3 | `returns = adv + values` 作为 critic 目标；advantage 归一化（`(A − mean)/std`） | ~5 行 |
| 4 | config：`gae_lambda: 0.95`、`adv_norm: True`；默认关闭以保持历史可比 | ~3 行 |

**默认必须关**（`gae_lambda: null` ⇒ 走原 MC 路径），否则所有历史 run 不可比。

## 4. C2：分段掩码奖励 —— 便宜，但踩循环论证

见 `research/DESIGN_ppo_trigger.md` 与 IDEA_LIBRARY §12.8。摘要：

- **成本 ≈ 0**（复用手上的 mask 代价，不需要额外评估）；
- 但段奖励 = 同一批掩码代价之和 ⇒ 与"外层用掩码代价和 PPA 求 Spearman"**同一变量**，
  奖励与相关性分析互相污染（R1 选 global 就是为避开它）；
- **只在 `reward_weight_mode: fixed` 时可接受**（那时不做相关性结论），作为内层 shaping 技巧。

## 5. 结论与建议顺序

| 顺序 | 做什么 | 成本 | 风险 |
|---|---|---|---|
| **1** | **B（GAE，γ=1、λ=0.95，默认关）** | ~30 行，0 额外评估 | 目标不变，只改优势估计；与历史 run 通过配置开关隔离 |
| 2 | 若 B 的正向信号明显，再扫 λ ∈ {0.9, 0.95, 0.99} | 3 run/点 | — |
| 3 | A（γ<1）**只作对照**，且按电路长度调（sb18: 0.99；sb7: 0.999）——这个"随长度调参"本身就是它不如 B 的证据 | 3 run/点 | 改动优化目标 |
| 4 | C2 仅在 `fixed` 外层的臂上试 | ~10 行 | 循环论证（若同时学权重则不可用）|

**判据**：sb18、`fixed` 外层、3 seed、|Δ| > 1 sd（9.3M）。

## 6. 待办

- [ ] `Transition` 增 `value` 列 + `select_action` 返回 V（注意：`worker_rollout=1` 时 transition 在 Ray worker 里造，要同步改 `main.py:832` 附近）
- [ ] GAE 分支 + `gae_lambda` 配置（默认 null = 原 MC 路径）
- [ ] advantage 归一化开关
- [ ] A/B：sb18 × 3 seed × {MC(现状), GAE(λ=0.95)}
- [ ] 用 `ppo_stats.csv` 的 `critic_ev` 做旁证（GAE 应提升 EV）
