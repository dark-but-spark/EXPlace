# 机制问答（MECHANISM_QA）

> 记录 2026-12-02/03 讨论中反复被问到的机制问题，**答案都对着代码/账本核过**。
> 与 [`LEDGER.md`](LEDGER.md)（结论）互补：这里讲「为什么这样设计」。
> 代码位置以 2026-12 的 `cjy-test` 分支为准。

---

## Q1 为什么只学 4 个掩码？port 和 pos 是什么关系？

`config/*.yaml`：
```yaml
used_masks: ["reg", "hier", "df", "wire", "port", "pos"]
trade_off_coeff: [0.45, 0.2, 0.15, 0.15, 0.05]
```
- `place_env.py:113`：`trade_off_coeff` 只对应 `used_masks[:-1]`，即 **reg/hier/df/wire/port**；
- 最后一项 `pos` 是**位置掩码**，不进奖励，也不在系数表里；
- 外层学习器的单纯形是 `OPENING_MASK_ORDER = ("reg","hier","df","wire","port")`，
  但可学预算是 **0.95**（`port` 恒定 0.05），四个专家分这 0.95：
  `uniform_coefficients()` = `[.2375]*4 + [.05]`，`min_weight = 0.02`。

**为什么不让 port 也学**：它是**物理约束**（引脚可达性）而不是"专家意见"，学它等于允许把约束压到 0；
且一次训练只有 ~12–15 个更新点，n=4 时 Spearman 只有几档，再加一维更不可辨识。

## Q2 port 掩码到底算什么？

`get_port_mask()`：每个端口位置向芯片内部伸出一个 **pin blocking 矩形**（引脚逃逸走廊），
对每个候选位置算「候选宏矩形与这些矩形的重叠面积」，累加即为掩码值。
值越大 = 越压住引脚通道 = 代价越高；`port_pos` 为空时返回全 0（等于该项不起作用）。

## Q3 「四个掩码量纲不同，不能直接相加」—— 这是不是 EXPlace 已经解决了？

**是，已解决，不要当成我们的难点讲。** 代码里两层归一化：
1. **网络输入**：`__mask_normalization()` 用 `max(|mask|,|next_mask|)` 作共同分母，把当前/下一步掩码压到同量级；
2. **奖励**：`use_reward_scaling: True`（所有 config 都开）→ 每个掩码各自维护 running min/max，
   `costs_norm = (c − min)/(max − min)`，再按 w 加权。

⇒ 归一化之后四个 cost 都是 [0,1]，**剩下的唯一自由度就是 w**。
我们的外层之所以用**未加权的原始掩码代价**去算 Spearman，正是因为这套 running min/max
随训练漂移，会把相关性算脏。

## Q4 外层两个系数：`prior_strength`(ps) 与 `temperature`(T) 各做什么？

公式（`adaptive_reward.py`，每次评估走一遍）：
```
corr → clip(·,0) → ÷T → softmax → learned → (1−ps)·learned + ps·prior → target → EMA(0.25) → w
```

| | 物理含义 | 数值直觉（corr=[.6,.3,.1,0]） |
|---|---|---|
| **ps** | **信任度 / 阻尼器**：信相关性还是信起点 | ps=0 → w≈.589/.191/.097/.071（纯 corr）；ps=.25 → .470/.194/.192/.093；ps=1 → 恒等于 prior（学习器失效）|
| **T** | **反步长 / 陡峭度**：第一名赢多少 | T=.10 → .944/.047/.006/.002（403×）；T=.25 → .655/.197/.089/.059（11×）；T=1 → .345/.256/.209/.189；T=4 → ≈均匀 |

- **ps 只改幅度、不改方向**（等于 learner 的增益/阻尼），同时是抗 D5（累计 corr 永不衰减）漂移的稳定器；
- **T 决定承诺速度**，不改"往哪去"；
- 两者有交互：ps→1 时 T 完全无效；T→∞ 时 dist→(1−ps)·uniform+ps·prior。

**实测**（R26/R27/R28）：先验退火 **+8.55M 有害**（3/3 seed 更差，终点漂向 wire .284）⇒ ps 是稳定器；
温度退火 best 中性（+0.84M）但 **final −6.31M**，终点 df 提到 .427 ⇒ T 是"守 final"的杠杆；
静态 T 四档全在 258.0–261.5（< seed sd）⇒ **温度对 best 无剂量效应**。

## Q5 若要"像梯度下降那样收敛"，T 应该上升还是下降？

**先纠正类比**：我们的 learner 不是梯度下降——
1. 没有 w 空间的损失函数，`target` 是 `corr` 的**绝对映射**，不是 `−∇L`；
2. T 变大的效果不是"在当前点附近细搜"，而是把 `target` 拉向**固定的 uniform/prior 混合点**；
3. 目标本身在动（w 就是奖励函数，且 corr 用累计历史）。

两个方向的**不动点**不同：

| T 走向 | w 最终趋近 | 性质 |
|---|---|---|
| T 下降（D2 试的 0.5→0.25） | softmax 的 argmax 顶点（df-heavy 一侧） | 果断承诺；reward 方向稳定 → final 好 |
| T 上升（0.25→0.5） | (1−ps)·uniform + ps·prior（回起点附近） | 步子变小、振荡变小，但等于"后期把学到的东西退掉" |
| T→∞ | 完全等于不用相关性 | 学习器失效 |

真正在打架的是两件事：**早期估计噪声**（n=4–6，corr 只有 ±0.2 台阶 → 要求 T 大）
与**后期目标冻结**（要求 w 停在某个固定点，而"停在哪个点"由 T 的方向决定）。

⇒ 「T 上升更接近局部最优」只在"后期振荡是真问题"时成立；而我们的观测是 corr_df 末值
三 seed 全正（+0.64/+0.36/+0.33），排名并没有翻来翻去。**更对症的三种「冻结」做法**：
1. 两阶段：早期 T 大、后期 T 小 + **ps 增大**（把 w 钉在已定方向）；
2. 后期直接**关闭学习器**（stop-grad weights），这才是真正的 objective 冻结；
3. **T 按估计噪声自适应**（T ∝ se(corr)，等价 inverse-variance 加权），比线性时间表更有依据。

待验证的两臂（已进 QUEUE）：**T 0.25→0.5**（检验"步长衰减"假说）、**ps 0.25→0.75**（检验"冻结"假说）。

## Q6 触发式评估（trigger / surrogate）是怎么设计的？

共同骨架（`main.py:571-592`）：每个 rollout_batch 结束判定一次
```
① 还没评过 → 评
② gap ≥ max_gap(600) → 强制评（保底）
③ gap <  min_gap(200) → 不评（防抖）
④ 否则看代理信号变化 ≥ rel_change(3%) → 评
```
⇒ 3000 episode 内评估次数夹在 **5–15**。

两种代理（`trigger_proxy`，`main.py:412-425`）：

| | 信号 | 触发方向 |
|---|---|---|
| trigger | `scaled_reward`（本局加权奖励） | 涨跌都算 `|Δ|/|prev| ≥ 3%` |
| **surrogate** | `intercept + Σ coef·[reg,hier,df,wire,port,进度]`（预测 gp_hpwl） | **只有变好才评**（`(prev−cur)/|prev| ≥ 3%`），恶化等保底 |

surrogate 系数来自 `script/fit_surrogate_coef.py`：每次**真评估**时 `save_surrogate_observation()`
落盘 `episode + 5 个掩码累计代价 + gp_hpwl`，汇总历史（163 run / 2947 条）后**按 benchmark 分组**
做最小二乘（`gp_hpwl ~ intercept + Σ coef·feature`）。⇒ 每电路一套系数，不能跨电路搬。

**为什么更稳**：reward 的权重每 200 episode 变一次，同一个数值含义在漂；预测的 gp_hpwl 量纲语义都固定。
实测 17.2 → 7.7 次（−55%），mean 263.2 → 259.0M；墙钟几乎不变（评估只占 ~1%）⇒ 价值在数据效率。

## Q7 「评估」是不是外层更新权重的位置？

**是唯一的观测点**：每次物理评估完成（sync `main.py:549` / async `:657`）都会调
`update_reward_weights → learner.observe(costs, gp_hpwl, tns, wns, episode)`，
但 `observe()` 里 `updated = len(metric_history) >= min_observations(4)`
⇒ **前 4 次只攒不算**，第 5 次起每来一次评估就更新一次权重。

因此触发式同时改变"更新时刻与次数"：固定 15 次 → 11 次更新；surrogate 7.7 次 → **约 3–4 次**。
⚠️ 别把"少更新"当收益来源：R22 的**均匀 8 次**臂 281.77M（+4.80%），
与 surrogate 的 7.7 次几乎同次数但明显更差 ⇒ 收益来自**触发时机与信号**，不是"更新少"。
