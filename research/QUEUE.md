# 待跑队列（QUEUE）

> 只放「设计已定、等着跑」的实验。跑完请移到 [`LEDGER.md`](LEDGER.md) 并从此处删除。
> 状态：`READY`=可立即启动，`WAIT`=等 GPU/等前置，`RUNNING`=进行中。

## 当前在跑（RUNNING）

（空——`20261203_queue` 11/11 于 12-03 00:51 UTC 全部 SUCCESS，入账 R31）

## READY（2026-12-03 重排，依据 R31）

| 优先级 | 实验 | 动机 | 规模 |
|---|---|---|---|
| P0 | **H2 + surrogate 触发**（冠军臂 × 数据效率工具）| combo 的失败教训：锚点必须保留 E10 方向。H2 起点=df+hier 方向、15 次评估 → surrogate 触发若把评估降到 ~8 次且不掉点，就是「最强 × 最省」 | 3 run（sb18）|
| P0 | **openA05 补 seed 到 n=6**（260.77 ± 1.82，sd 最小）| 与 H2 只差 0.4M 但 sd 小一半，是最稳的臂；补 seed 定胜负 | 3 run（sb18）|
| P1 | **surrogate top-k checkpoint 复评**：训练末用 surrogate 预测挑 top-3 再物评 | 离线分析：预测 top-3 必含真实 best，成本 2–3 次评估；与任何臂正交 | 改码 + 附在任意臂 |
| P1 | **H2/trig/surtrig 的 sb3/sb4/sb10 版**（跨电路泛化）| 所有结论只建立在 sb18/sb1 上；组会图已支持多电路 | 每电路 3 run |
| P2 | frozen 其余格点补 seed | 只有想画「可信地形图」时才需要；frozen 方差 ±11.6M | 每格 +2 seed |
| ❌ | ~~组合配方（opening × surrogate 触发）~~ | **已证伪（R31）**：稀疏评估下锚点主导，opening 优势需要密集评估兑现，两目标冲突 | — |
| **P0** | **T 反向退火（0.25 → 0.5）** | 检验"步长衰减"假说：若后期缩步长更好，这臂的 final 应优于 D2；若像 D2 一样差，则说明"承诺方向"比"缩小步长"更重要（见 MECHANISM_QA Q5） | 3 run（sb18，3500ep） |
| **P0** | **ps 后期钉住（0.25 → 0.75）** | 检验"冻结目标"假说：后期把 w 钉在已定方向，应改善 final 而不动 best | 3 run（sb18，3500ep） |
| ~~P1~~ | ~~**宏放置顺序 6 臂（sb4）**~~ | **关闭（R34）**：EXPlace 默认顺序已是"度优先邻域扩张 + PLM 社区簇 + 尺寸分组 + 簇跟随"，且簇跟随主导（area 序与默认序 ρ=0.997）；sb4 的 seed sd 27M 盖过 22M 效应 | — |
| **P1** | **GAE（λ=0.95，γ 保持 1）** | `global` 粒度下所有 step 的 target 相同（γ=1）⇒ advantage 全靠 critic 残差；GAE 保持目标不变、只缩短信用视野。默认关，`fixed` 外层、3 seed、sb18，判据 >1 sd（9.3M）| ~30 行 + 3 run |
| ~~P1~~ | ~~**PPO 信号触发（`ppo_plateau`）**~~ | **❌ 已关闭（R40）**：12 sb18 run × 15 评估点，8 个内层信号 vs 评估改善量的 Spearman 全部 |ρ|<0.3 且符号随 run/seed 翻转，触发模拟从未触发；与 R37（内层特征并入 surrogate 被 CV 证伪）两次独立证伪。ppo_stats 保留为机制诊断日志 | — |
| **P1** | **uniform + eval=50 密集短测**（sb18/sb1/sb3 × 1 seed，`prior_strength=0`，800–1000ep） | 去掉先验偏向测"方向"本身；16–20 个观测才够算 Spearman（现有 reg-heavy 数据 n=4 只有 ±0.2 台阶）| 3 run（各 ≈40–60min），**占满 3 卡上限** |
| **P1** | **sb1 的 α 曲线（α=0 / 0.5 / 1，df 路径）** | 开局库目前只有 sb18；sb1 只有端点（uniform 495.0 / P 471.0）| 9 run（sb1） |
| **P2** | **取回 df-heavy 等其余电路的 `reward_weights.csv`**（0 GPU） | 方法 2 页 2 的雷达只有 reg-heavy 起点；df-heavy 目前只有 sb18 的 ep15000 | scp `<批次>/**/reward_weights.csv` |

### 已完成（2026-11-27 状态）

| 批次 | 结果 |
|---|---|
| `20261126_e10_df*hier*`（11 格，seed 3）| 11/11 SUCCESS → **LEDGER R21**；谷底 df=.40×hier=.30 = 263.36M（-3.37% vs frozen 基线）|
| `20261126_e8_front/half`（6 任务）| 6/6 SUCCESS（8 次臂有 4 次非法评估）→ **LEDGER R22**；两臂都**更差**（+2.04% / +4.80%）|
| `20261126_sb1_unif_s3/s11` | 2/2 SUCCESS；s7 跑到 ep2800 被误杀（partial）→ **R23 更正：n=3 best 495.04M（-1.16% vs B0，比 P 差 +5.11%）** |
| `20261124_probe_sb18` / `_probe_rest` | 8/8 SUCCESS（探针）→ LEDGER R16 |
| `20261124_H1_hierheavy_adapt` | 6/6 SUCCESS → LEDGER R17 |
| `20261124_H2_dfhierheavy_adapt` | **6/6 SUCCESS**（sb18 s3 flaky 已补跑）→ LEDGER R17 |
| `20261124_B0_sb18` / `20261124_B0_sb1` | 3/3 + 3/3 SUCCESS → LEDGER R18 |
| `20261124_B0u_sb18`（uniform 对照）| 3/3 SUCCESS → LEDGER R20 |
| P 臂（探针 warm-start）| 6/6 SUCCESS（首次 rc=2 的 log-stdout bug 已修）→ LEDGER R19 |
| `20261123_ep15000` seed 11 | SUCCESS（27611 s）→ W4 结清 |

### 已知问题

- **sb1 探针方向不可靠**（三 seed 互斥）。已决定**不做 cherry-pick，sb1 照跑**（方案 A），
  结果作为「探针在 sb1 上不稳定」的负结果记录。见 `DESIGNS/probe_warmstart.md`。
- ~~8 次评估臂的非法布局是「评估太稀」的副作用~~ → **已更正**：全库基础率 1.9%（80/4134），是背景噪声，见 R22 更正段。

## 组会结论（2026-11-26）→ 方向调整

| 项 | 结论 |
|---|---|
| **A1（SE 通道注意力）** | **不做**。只做通道重标定，不解决宏–宏长程依赖，收益预期 ≤1%，不值得占 GPU |
| **A3（df 掩码细分）** | **要做**，但先评估 A3a（从网表抽标准单元 cluster）的工程量 |
| **heavy 方向策略** | 要**完善**：先用 frozen 定方向，再 warm 精调；不要再用「起点标签」当剂量 |
| **新增：适应性评估周期** | 新增一条实验线（见 E8），目标是用更少的物理评估拿到同样结果 |

## 下一步实验计划（2026-11-26 重排，按优先级）

> 依据：`papers/notes/IDEA_LIBRARY.md` §10（机制缺陷 + 待验证假设）。
> 全部为纯 config，除标注「需改码」的两项。

### P0 — 必须先做，否则结论不可写

| # | 实验 | 目的 | 状态 |
|---|---|---|---|
| **E1** | **3 臂归因**：A=B0（3500ep ev200，原始先验）/ **B=只加密不迁移**（500ep ev50 + 3000ep ev200，**仍用原始先验**）/ C=P | 把「前期评估密度」与「方向迁移」拆开 | 🟡 **B 臂已跑**：`config/e1b_dense_early_25ev.yaml` —— 单跑 3500 eps + `evaluation_schedule` 25 点（前 500 eps 每 50 = 10 次，之后每 200 = 15 次），**不需要两段式**；A=B0、C=P 已有 ⇒ P−B=方向净效应、B−B0=密度净效应 |
| **E2** | **frozen 剂量曲线**：`fixed` 模式，`trade_off_coeff` 的 df ∈ {0.2,0.3,0.4,0.5,0.6}（其余按比例），sb18 × 3 seed | 得到**真正**的「df 权重 → best」曲线（无 corr 内生） | ⬜ 待跑 |
| **E3** | **sb1 uniform**：`adaptive_global_base3500_uniform`，sb1 × 3 seed | 消除 P 在 sb1 上的归因歧义 | ✅ 2/3（s7 重跑中）→ **R23：uniform -9.14%，比 P 还好** |
| **E8** | **适应性评估周期**（新增方向，见下节） | 用更少/更靠前的物理评估拿到同等 PPA | ✅ 跑完 → **R22：负结果，两臂都更差** |

### E8 设计：适应性评估周期

**动机（来自已有数据）**：① `best` 的 90% 增益在 **ep~2200** 就拿到了；② 权重在 **ep6000** 后进平台；
③ eval=50（60 次评估）反而比 eval=100（30 次）差 —— 说明**评估"次数"不是越多越好，位置更重要**。
所以固定 200 轮一评（15 次）大概率**不是最优排布**。

| 臂 | 评估点（ep） | 次数 | 隔离的问题 |
|---|---|---|---|
| **A. fixed-200（现状）** | 200,400,…,3000 | 15 | 对照 |
| **B. 前重后轻（同预算）** | 100,200,300,400,500,600,800,1000,1200,1500,1800,2200,2600,3000 | 14 | 同样的钱，放在前面是否更值 |
| **C. 前重后轻（半预算）** | 100,200,300,450,650,900,1400,2200 | **8** | 能否用一半评估拿到同等结果（省墙钟）|
| **D. 触发式（真"适应"）** | 距上次评估 |Δbest_proxy|/best_proxy > 3% 才评，且间隔 ≥100、≤600 | 可变 | 无变化时不浪费评估 |

**实现**：`main.py` 加一个**可选**配置，默认不改变现状（约 3 行）：
```python
eval_schedule = config.get('evaluation_schedule')      # list[int]，缺省 None
due = (episode_counter in eval_schedule_set) if eval_schedule else       (episode_counter % args.evaluation_interval == 0)
```
D 臂另需一个阈值判断（约 5 行）。

**判读**：三者一起比 mean best / mean final **和墙钟**；C 臂是"省钱"候选，B 臂是"同钱更优"候选。
注意：评估次数不同时**必须同时报墙钟**，否则不可比。

**E1 命令**（B 臂需要新建 config：`adaptive_global_base3500_denseearly`，episode 3500、ev 前 500 用 50？——注意：现有矩阵脚本不支持分段 ev，故 B 臂实现为「500ep ev50 + 3000ep ev200 两段各跑一次、第二段继承先验=原始」；若嫌复杂，退化为「3500ep ev50 全程加密」也能回答一半问题）

### P1 — 方法学修正（影响后续所有结论的解释）

| # | 实验 | 目的 |
|---|---|---|
| **E4** | `prior_strength ∈ {0, 0.25, 0.5}`，df=.50 起点，sb18 × 3 seed | 验证 D1/D2：起点回落是否由锚定强度导致 |
| **E5** | **corr-derived 方向**对照：`[.10,.13,.52,.22]`（按 corr 映射）vs 现用 `[.19,.29,.33,.14]` | 验证 H-c：corr 定方向是否优于 weight 定方向；同时检验「压掉 hier」是否关键 |
| **E6** | `reward_weight_temperature ∈ {0.1,0.25,0.5,1.0}` | 验证 D6：温度是否让权重"赢者通吃" |
| **E9** | **A3b 掩码细分**（组会同意做）：`df_mask_mode` 开关 + 4 个子掩码 | 在唯一稳定为正的 df 上做细；**前置是 A3a** |
| **E10** | **heavy 策略 v2（二维冻结网格）**：`fixed` 模式，df ∈ {0.20,0.30,0.40,0.50} × hier ∈ {0.10,0.20,0.30}（其余按比例），先用 seed 3 筛，最优组合再补 3 seed | H2（df+hier）目前只有一个点却是最好的，需要二维确认；且 `fixed` 消除 corr 内生 | ✅ seed 3 的 11 格跑完（R21）；**⬜ 待补 seed 7/11** |

### A3 拆两段（组会同意做，但先评估工程量）

| 子任务 | 内容 | 前置 |
|---|---|---|
| **A3a（预处理）** | 从 verilog 抽标准单元 cluster → 映射到 macro → 重跑 `preprocessed_data` | 需先确认 verilog 里有没有层次信息（30 min 可查）|
| **A3b（掩码）** | `df_mask_mode` 开关；Type1（macro–macro，已有）、Type2/3/4 需 A3a | A3a 完成 |

> 当前数据实测：`dataflow_mat` 只有 macro–macro；`net_info` 里**非 macro 节点 = 0** → 标准单元已被丢弃。

### heavy 方向策略 v2（三步走）

1. **冻结定方向**（E10）：`fixed` 模式做 (df, hier) 二维网格 → 得到真正的「方向 → best」地形图；
2. **warm 精调**：把地形图最优的 (df, hier) 当 warm 起点跑自适应，看能否再进一步；
3. **报告污染**：同时给 `weight` 与 `corr` 两套方向（见 P2/C1），说明先验残留（hier 被高估 +0.099）。

### P2 — 代码改动（需改码，做成开关，默认关=现状）

| # | 改动 | 说明 |
|---|---|---|
| **C1** | 日志新增 `corr_weight_{reg,hier,df,wire}` 四列 | 把「纯 corr 映射的权重」和实际权重并列，让先验残留可视化（~3 行，不动训练）|
| **C2** | 修 D3 不连续分支：全零时 `learned = ones/K` 而非 `prior` | 让"无信号"语义一致（1 行，但会改变已有 run 的可复现性）|
| **C3** | 新增 `reward_weight_prior:` 独立字段 + `prior_anneal_steps` | 解耦起点与锚点（D1）；让 prior 可衰减（D2）|

### P3 — 数据/后续

- `sb1` 上只跑过 warm/adaptive，缺 uniform（见 E3）、缺 frozen 剂量（见 E2 扩展）。
- 探针：sb1 需 1500 轮（30 次观测）再验证方向稳定性。

## WAIT

### W1. 探针 warm-start 阶段 1~4（[设计](DESIGNS/probe_warmstart.md)）
- 等阶段 0 探针跑完 → 用 `script/probe_direction.py` 提取方向 → 生成 `probe_warm_*.yaml`。
- 阶段 1 补探针（sb18 s11 + sb1 全部）；阶段 2~4 等 H1/H2 释放 GPU。

```bash
# 阶段 1：补探针
RUN_ROOT=.../20261124_probe_rest CONFIG=adaptive_global_probe500 \
  BENCHMARKS='superblue18 superblue1' SEEDS='11 3 7' VARIANTS='adaptive_global' \
  GPU_IDS='1 2' RESUME=1 bash script/run_experiment_matrix.sh

# 提取方向（每个 seed 一份）
/usr/bin/python3 script/probe_direction.py \
  <probe的 reward_weights.csv> \
  --template config/adaptive_global_e200.yaml \
  --output config/probe_warm_<bench>_s<seed>.yaml --episode 3000 --select last

# 阶段 2：P 臂 + B0 臂（sb18）
CONFIG=<probe_warm_sb18_s3> ... # 每 seed 一个 config，用 VARIANTS='adaptive_global'
CONFIG=adaptive_global_base3500 BENCHMARKS='superblue18' VARIANTS='adaptive_global'
```

### W2. B0-uniform 消融（3 任务）
- 等有空闲卡。
```bash
RUN_ROOT=.../20261124_base3500_uniform CONFIG=adaptive_global_base3500_uniform \
  BENCHMARKS='superblue18' SEEDS='3 7 11' VARIANTS='adaptive_global' GPU_IDS='...' RESUME=1 \
  bash script/run_experiment_matrix.sh
```

### ~~W3. 复现 H2 失败任务~~（已结清：11-27 补跑 SUCCESS，H2 现 6/6）
```bash
RUN_ROOT=.../20261124_H2_dfhierheavy_adapt CONFIG=adaptive_global_e200_dfhierheavy \
  BENCHMARKS='superblue18' SEEDS='3' VARIANTS='adaptive_global' GPU_IDS='...' RESUME=1 \
  bash script/run_experiment_matrix.sh
```

### ~~W4. ep15000 补 seed 11~~（已结清：27611 s SUCCESS）
- 现只有 seed 3/7，补齐后才能和 3000 轮组公平比。
```bash
RUN_ROOT=.../20261123_ep15000 CONFIG=adaptive_global_dfinit_ep15000 \
  BENCHMARKS='superblue18' SEEDS='11' VARIANTS='adaptive_global' GPU_IDS='...' RESUME=1 \
  bash script/run_experiment_matrix.sh
```

### W5. 长跑用收敛值当开局点（P1 假设）
- 假设：用 ep15000 收敛值 `[0.13,0.15,0.55,0.13,0.05]` 做 warm-start，3000 轮即可达到
  15000 轮的效果 → 省 80% 时间。
- 需先建 `config/adaptive_global_e200_convinit.yaml`（纯 config）。
