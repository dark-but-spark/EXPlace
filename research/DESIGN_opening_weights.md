# 需求文档：开局权重函数 `opening_weights()`

> 给**实现方 agent** 的规格书。目标是把"开局权重怎么给"变成一个**可复用、可测试、可记录**的函数，
> 但**不许**在这个函数里塞任何未经验证的"预测模型"。
> 数据依据：`research/LEDGER.md`（R20/R21/R25/R28）、`research/SUMMARY_BY_DIRECTION.md`。
> 撰写：2026-12-01。

---

## 1. 目标与背景

EXPlace 的奖励权重是 4 个可学 mask（`reg, hier, df, wire`）+ 1 个固定 `port`。
当前所有实验都是**手工**把 5 个数写进 config 的 `trade_off_coeff`（如 `[0.10,0.20,0.50,0.15,0.05]`）。
我们要把它参数化成"**一个标量旋钮**"：

```
alpha ∈ [0, 1]  ──opening_weights()──▶  {"reg","hier","df","wire","port"}  → trade_off_coeff
```

`alpha` = **对 df-heavy 方向的信任度**。`alpha=0` 贴着原方法（reg-heavy）；`alpha=1` 是 E10 网格冠军点。

**为什么只给一个旋钮**：权重落在单纯形上（4 个可学 mask 之和固定 0.95），只有 3 个自由度；
在现有参数化下 "df 与 reg 各自值多少" **不可分离**（改 df 必然改 reg 或 hier/wire），
所以不设计多参数模型，只固定 hier/wire、让 df 走一条路径、reg 当残差。

---

## 2. 已验证的标定数据（函数只能锚在这些点上）

| alpha | df | hier | wire | port | reg（残差）| 实测 best（frozen，sb18）| 实测 best（当 init）|
|---|---|---|---|---|---|---|---|
| 0.00 | 0.20 | 0.20 | 0.15 | 0.05 | 0.40 | ~274.8（df.20/h.20，1 seed）| — |
| 0.33 | 0.30 | 0.20 | 0.15 | 0.05 | **0.30** | 264.8（df.30/h.20，**1 seed**）| — |
| 0.67 | 0.40 | 0.20 | 0.15 | 0.05 | **0.20** | 267.1（df.40/h.20，3 seed）| — |
| **1.00** | **0.50** | **0.20** | **0.15** | **0.05** | **0.10** | **260.3**（3 seed）| **261.5**（n=5）|

参考基线：EXPlace 原始 `[.45,.20,.15,.15]` = **268.86**（同配置 3500 eps/17 次评估）；
uniform `[.2375×4,.05]` = **264.63**。⇒ 方向这一档值 −1.6%（uniform）再 −1.2%（方向）。

> 校准锚点：`config/e10_grid/e10_fixed_df{30,40}_{hier20}.yaml` 的实际值是
> `[0.30,0.20,0.30,0.15,0.05]` 与 `[0.20,0.20,0.40,0.15,0.05]`（**reg 是残差，不是我最初写错的 0.35/0.25**）。
> 实现里已用四个真实 E10 网格 config 做锚点测试（`OpeningWeightsMatchesE10GridTest`）。

**只有两个端点（alpha=0 与 1）可信，中间值没有单调性证据**（0.30/0.40 是 1–3 seed，且 0.40 比 0.30 更差）。
因此：
- 默认必须 `alpha = 1.0`；
- **函数不得**在文档/日志里把中间 alpha 说成"已验证的剂量曲线"；
- 若有人要用中间值，必须在 config 注释里标 `# 未验证，仅探索`。

---

## 2.5 两条路径（`path`）与 uniform 锚点

`opening_weights(alpha, path=...)` 有两个参数化，都是单纯形上的仿射插值：

| path | alpha=0 | alpha=1 | 用途 |
|---|---|---|---|
| `df`（默认，原标定）| `[0.40,0.20,0.20,0.15,0.05]` | `[0.10,0.20,0.50,0.15,0.05]` | 与 E10 网格逐位对齐（已标定）|
| **`uniform`（科学对照）** | **`[0.2375,0.2375,0.2375,0.2375,0.05]`** | 同上冠军点 | 问"方向值多少"时必须用它——uniform 不带任何先验 |

- `path="uniform"` 中点示例：`alpha=0.5 → [0.16875, 0.21875, 0.36875, 0.19375, 0.05]`；
- 端点 `alpha=1` 两条路径**完全一致**（同一冠军点），所以 `alpha=1` 的历史结果可直接复用；
- `alpha=0` 语义**随路径变化**（df 路径 = reg-heavy；uniform 路径 = 无偏向）。
  ⇒ 配置里写了 `path` 就必须显式写出来，日志行 `[reward_opening]` 会打印 `path=` 与最终 `trade_off_coeff`。

**规则**：任何"相对论文/相对 reg-heavy"的叙述可以用 `df` 路径；任何"我们方法本身值多少"的结论必须用 `uniform` 路径作为对照。

## 3. 硬约束（实现必须全部满足）

1. **顺序固定**：返回值顺序 = `used_masks` 去掉 `pos` 的顺序 = `[reg, hier, df, wire, port]`。
   （`main.py` 只校验长度：`len(trade_off_coeff) == len(used_masks) - 1`，**不校验和**。）
2. **总和必须为 1.0**：`learnable_budget = sum(trade_off_coeff[learnable])`（`adaptive_reward.py:89`），
   若总和不是 1.0，学习器的预算就不是 0.95，奖励尺度会跟着变 → 必须保证 `sum == 1.0`（误差 ≤1e-12）。
3. **port 固定 0.05**（历史上从未改动）。
4. **每个可学 mask ≥ `min_weight`（默认 0.02）**；且 `min_weight*4 ≤ budget`。
5. **reg 有下限** `reg_floor`（默认 0.10）：`df=.50, hier=.20, wire=.15` 时 reg 正好 0.10，
   再低属于未测区域（E10 正因为 `df=.50,hier=.30` 会让 reg=0 而把该格排除）。
   当 `reg < reg_floor` 时，**从 hier 借**（hier 只在 df 高时才有正作用，删一点最安全），
   并把"借了多少"显式返回/记录，**不允许静默修改**。
6. **不许改默认行为**：新配置键缺省 = `None`，此时 `trade_off_coeff` 完全按 config 原样使用，
   合法路径与现在**逐位一致**。

---

## 4. 接口契约

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class OpeningWeights:
    reg: float
    hier: float
    df: float
    wire: float
    port: float
    alpha: float
    hier_borrowed: float          # 为满足 reg_floor 从 hier 挪走的量（0.0 = 没动）
    def as_coeff(self) -> list[float]:   # [reg, hier, df, wire, port]，sum == 1.0
        ...

def opening_weights(alpha: float, *, hier: float = 0.20, wire: float = 0.15,
                    port: float = 0.05, df_lo: float = 0.20, df_hi: float = 0.50,
                    reg_floor: float = 0.10, min_weight: float = 0.02) -> OpeningWeights
```

**参数域与异常**（全部要 `ValueError`，并在 message 里带上具体值）：

| 条件 | 处理 |
|---|---|
| `not 0.0 <= alpha <= 1.0` | raise |
| `df_lo <= 0` / `df_hi < df_lo` / `df_hi > 0.95` | raise |
| `port <= 0` / `wire <= 0` / `hier < min_weight` | raise |
| `reg_floor < min_weight` | raise |
| 借完 hier 后 `hier < min_weight` | raise（说明 alpha 与 hier 组合非法）|
| 借完后 `sum != 1.0`（|err| > 1e-12）| raise |

**数值策略（重要）**：`0.95 - 0.50 - 0.20 - 0.15 = 0.09999999999999998`。
实现要：先按浮点算，再 `round(x, 6)`，最后把最大项做一次微调强制 `sum == 1.0`；
并在 docstring 里写明 `alpha=1.0` 的输出必须等于 `[0.10, 0.20, 0.50, 0.15, 0.05]`（abs ≤ 1e-12）。

---

## 5. 集成点

1. **`src/experiments/adaptive_reward.py`**：放 `opening_weights()` + `OpeningWeights`（纯函数，无 torch/np 依赖）。
2. **`src/main.py::process_args`**：新增可选键
   ```yaml
   reward_opening: {alpha: 1.0, hier: 0.20, wire: 0.15, reg_floor: 0.10}
   ```
   - `None`（缺省）→ 完全不生效（现有 config 零影响）；
   - 非空 → 用 `opening_weights(**reward_opening).as_coeff()` **覆写** `trade_off_coeff`；
   - 若同时显式给了 `trade_off_coeff`，**报错**（二选一，别让人猜）；
   - 把最终系数写进 `resolved_config.yaml`，并把 `alpha / hier_borrowed` 打进日志（一行）。
3. **`reward_weights.csv`**：首行（episode 0）已记录初始 `weight_*`，无需改格式。
4. （可选，第二期）`config/directions.yaml` + `--direction-from <design>`：
   按电路覆盖 `alpha`，缺省走 `default`。
   **规则**：`alpha` 只允许 `1.0`，除非该电路上有 3 seed 的 frozen 网格证据。

---

## 6. 明确不做（写进 docstring，防止下一个 agent 扩歪）

- ❌ **不做 "电路特征 → alpha" 的预测**：目前只有 2 个设计（sb18/sb1），探针已被证否（净效应 ≈0），
  没有 ≥5 个设计无法拟合。等有 5+ 电路再谈。
- ❌ 不改 `update_rate` / `prior_strength` / `temperature`（这三个各有自己的实验线）。
- ❌ 不做在线自适应 alpha（训练中调开局没有语义：开局只在 `min_observations` 之前是实际权重）。
- ❌ 不引入"按 proxy 相关性动态算开局"的逻辑——那等于把探针搬进训练循环，已被 R25 否掉。

---

## 7. 测试清单（实现方必须补齐）

单元测试（`tests/test_opening_weights.py`）：

| 用例 | 断言 |
|---|---|
| `alpha=1.0` | 输出 == `[0.10,0.20,0.50,0.15,0.05]`（1e-12）；`hier_borrowed == 0` |
| `alpha=0.0` | 输出 == `[0.40,0.20,0.20,0.15,0.05]` |
| `alpha=0.5` | 输出 == `[0.25,0.20,0.35,0.15,0.05]` |
| 任意 alpha | `sum(coeff) == 1.0`（1e-12）；`coeff[4] == 0.05`；每个可学 ≥ `min_weight` |
| `alpha=1.0, hier=0.30` | reg = 0 → 从 hier 借 0.10 → `hier=0.20`，`hier_borrowed=0.10`，且 sum==1（这就是 E10 排除 df.50/hier.30 的原因）|
| 借到 hier<min_weight（如 `hier=0.05, wire=0.25, df_hi=0.60` ⇒ reg=.05 需借 .05）| raise |
| 借到恰好 `hier == min_weight` 的边界 | 通过，`hier_borrowed` 记录实际借走量 |
| `alpha=-0.1` / `alpha=1.1` / `hier=0.001` | raise |
| 和 `PPACorrelationWeightLearner` 联调 | `learnable_budget == 0.95`（1e-12）；`prior` 和 == 1.0 |

集成测试（服务器）：

1. 生成 `config/op_df50h20_17` 的等价 config（用 `reward_opening.alpha=1.0` 而不是写死 coeff），
   跑 `DRY_RUN=1` 能起；
2. 跑一个 120 eps / ev40 的小 run，确认 `physical_evaluations.csv` 的 3 行 PPA 与
   **写死 coeff 的版本逐位相同**（同一个 seed，确定性对比）；
3. 确认 `resolved_config.yaml` 里 `trade_off_coeff` 是 `[0.1, 0.2, 0.5, 0.15, 0.05]`，
   且日志里有 `alpha=1.0 hier_borrowed=0.0`。

---

## 8. Definition of Done

- [ ] `opening_weights()` + `OpeningWeights` 落地，**纯函数、无重依赖**；
- [ ] 上表 7 个单测全绿（本地 + 服务器）；
- [ ] `reward_opening` 键接入 `process_args`，缺省 `None` 时行为**逐位不变**（跑一次现有 config 对比 PPA）；
- [ ] `alpha=1.0` 的等价 config 与现有 `op_df50h20_17.yaml` 产生**相同**的 `physical_evaluations.csv`；
- [ ] 文档已加：`TODO.md` 一条 + 本文件的"实测标定"表保持与 `LEDGER` 一致；
- [ ] 提交信息写清"默认不改变现有行为"。

---

## 9. 给实现方的一句话

> 这个函数**不是**一个预测器，而是**把"我们已经验证过的那条路径"参数化**：
> `alpha=0` = 原方法（reg-heavy），`alpha=1` = E10 冠军点（df .50 / reg .10）；
> 中间值**未验证**，默认永远取 1.0，任何"用电路特征选 alpha"的想法都留到有 5+ 个设计之后。
