# AGENTS.md — EXPlace 自适应奖励权重项目

> 给接手的 AI agent / 合作者看的**当前状态说明书**。取代 `.local/archive/docs_2026-09/AGENT.md`
> （那份写于设计阶段、大量「NOT YET IMPLEMENTED」已过期，仅作历史）。
> 最后更新：2026-12-02（仓库已搬到项目根目录，`.server` / `.local/EXPlace` 已退役）

---

## 0. 三十秒上手

```bash
# 本地（Windows）：仓库根就是工作分支 cjy-test 本身，只读代码 / 写文档，不跑实验
D:\project\PSS-MLOHI\EXPlace        # = git clone 自 fork:cjy-test（origin）
  src/ config/ script/ tests/        # 代码
  experiment_records/ reports/       # 实验档案（每批一个目录）与图
  research/                          # 队列 / 账本 / 实验设计 / 会话纪要
  patches/openroad-flow/             # OpenROAD-flow 的 13 个 overlay 文件（整树不跟踪）
  .local/                            # 本地专属、已 gitignore：papers/ ppt_assets/ archive/

# 云端（Linux，8×GPU）：唯一能跑实验的地方
cjy_cxsj@172.18.36.140:/data0/cjy_cxsj/EXPlace-test/EXPlace
```

**GPU 预算（硬规则，2026-12-01 起）**：EXPlace 实验**同时最多占 3 张卡**，且
**禁止 `GPU_IDS=auto`**（它会抢任意空闲卡，导致一次占 6 张的事故）。起任何新任务前先跑
`bash script/gpu_budget_guard.sh 3`（达到上限会返回 1 并拒绝）。要更多卡先问，不要自己加。

**关键纪律**：代码改动走 GitHub → 同步到云端；实验只在云端跑；结果只在云端，
本地只取 CSV / 图片小文件。详见 `LOCAL_REMOTE_MAP.md`。

---

## 1. 项目现在是什么状态

原 EXPlace（ICLR 2026）= 4 个专家 mask（reg/hier/df/wire）加权成 reward + 固定权重 + step 奖励。
本项目把它扩展成**自动学权重**，并且已经跑完一整轮实验。逐项状态：

| 功能 | 状态 | 位置 |
|---|---|---|
| `reward_granularity: global`（终局奖励） | ✅ 已实现并验证 | `place_env.step` |
| `reward_weight_mode: ppa_correlation`（学权重） | ✅ 已实现 | `src/experiments/adaptive_reward.py` |
| 秩归一化 PPA penalty（rank） | ✅ 已实现（本轮修复） | `_penalty_series` |
| warm-start（用某方向当先验） | ✅ 已实现 | `prior` + `prior_strength` |
| 合法性门禁（valid/failure_reason） | ✅ 已实现 | `physical_evaluations.csv` |
| 探针 → 方向 → warm-start 管线 | ✅ 已实现（`script/probe_direction.py`） | 队列/账本 |
| 评估周期调度 `evaluation_schedule`（固定表） | ✅ 已实现并跑完（触发式未做） | `src/main.py`、R22 |
| 先验衰减 `reward_weight_prior_anneal_episodes` | ✅ 已实现（默认 0 = 关，解 D2） | `adaptive_reward.py` |
| 温度退火 `reward_weight_temperature_start/_anneal_episodes` | ✅ 已实现（默认 None/0 = 关，解 D6） | `adaptive_reward.py` |
| `blend_direction()`（早期 corr 与先验收缩混合） | ❌ 未实现（设计见 SESSION_2026-11-27 §7） | — |
| df 掩码细分（`df_mask_mode`） | ❌ 未实现（缺 cell cluster 数据） | — |
| PPA surrogate | ❌ 未实现（数据量不足） | — |
| 拥挤度 info mask（`info_masks` 观测专用管道） | ✅ 已实现，0 GPU 验证通过（待训练 A/B） | `place_env.py`/`state_parsing.py`/`cnn.py` |
| SE 通道注意力（A1） | ❌ **已决定不做** | — |

---

## 2. 代码结构（只列你会碰到的）

```
EXPlace/            # 仓库根（本地 / 云端 / GitHub 同一棵树）
├── src/
│   ├── main.py                    # 入口：训练循环、评估调度、权重同步
│   ├── agent.py                   # PPO agent；resnet18 在此创建（:26）
│   ├── model/cnn.py               # MyCNN（局部 1×1 conv）/ MyCNNCoarse（ResNet18 + deconv）
│   ├── model/actor.py             # 局部+全局双分支融合 → 动作概率
│   ├── experiments/adaptive_reward.py   # ★ 权重学习器（外层）
│   ├── place_env/place_env.py     # ★ 环境：5 个 mask 的计算与奖励合成
│   ├── problem_instance.py        # DREAMPlace + OpenTimer 评估
│   └── state_parsing.py           # 状态张量 ↔ 各分支输入；soft mask
├── config/                        # 一个实验一个 yaml（见 §4）
├── script/
│   ├── run_experiment_matrix.sh   # ★ 矩阵运行器（GPU 门控、RESUME、summary.csv）
│   ├── summarize_experiment.py    # ★ 从 physical_evaluations.csv 生成 per_seed/aggregate
│   ├── probe_direction.py         # 探针 run → warm-start config
│   ├── export_fig_numbers.py      # ★ 把所有图上的数字导成 JSON（禁止手写数字）
│   ├── plot_group_meeting.py      # 生成组会所有图（fig1-8 + fig9 E10 地形 / fig10 E8）
│   ├── archive_queue_20261126.py  # ★ 批量归档：summarize + README + grid 表，全部由数据生成
│   └── finish_after_sb1_unif.sh   # 等待器：跑完自动归档 + 刷数字/图
├── experiment_records/            # 冷归档（每批一个目录：README + 5 个 CSV）
├── reports/                       # 组会/汇总图（SVG 入库，PNG ignore）
├── research/                      # LEDGER / QUEUE / DESIGNS / 各次总结
├── patches/                       # DREAMPlace 补丁 + OpenROAD-flow overlay（见下）
├── OpenROAD-flow/                 # ★ 不入库（264MB 第三方树），用 setup 脚本恢复
└── tests/                         # 61 个单测
```

**OpenROAD-flow 是 vendored 的第三方插件树**（Tier-2 post-GRT 用）：639 个文件里只有 13 个是我们的
（6 个设计的 `config_EXPlace.mk`/`own_pdn.tcl` + `scripts/write_ref_sdc.tcl`，见 `patches/openroad-flow/`）。
所以 2026-12-02 起**整树不跟踪**，固定版本放在 `vendor/openroad-flow` 分支，用
`script/setup_openroad_flow.sh restore|check|status` 管理。别 `git add -f`。

---

## 3. 机制：必须先搞清的 6 件事

1. **`trade_off_coeff` 有双重身份**：ep0 到「攒够 `min_observations=4` 次评估」之前，它是**实际
   reward 权重**；之后它是 learner 的**先验锚点**（`prior = coeff/0.95`）。
   ⚠️ 所以「`df=.50` warm」指的是**起点**，终点可能完全不同（实测 df=.50 起点 → 终点 0.26）。
2. **四项更新公式完全对称**；「heavy」只通过 ①先验更大 ②EMA 起点更高 起作用，没有特殊规则。
3. **EMA 让起点几乎失效**：`new = 0.75·current + 0.25·target`，15 次更新后起点只剩 ~1.3%。
   → **终点由 corr 决定**。
4. **weight ≠ corr**：`weight = 0.75·softmax(clip(corr,0)/0.25) + 0.25·prior` + EMA。
   所以 weight 里混着起点先验（实测 hier 被高估 +0.099）。
5. **内外层尺度差 25 倍**：PPO 每 10 eps 更新一次（3000 eps → 300 次），权重每 200 eps 一次（→12 次）。
   外层不可微，用 Spearman 相关当代理梯度。
6. **代码正交 ≠ 统计独立**：改内层（策略）→ 改 rollout → 改 proxy → 改 corr → **间接推动外层权重**。
   所以做内层改动的 A/B 必须 `reward_weight_mode=fixed`。

### 已知缺陷（详见 `.local/papers/notes/IDEA_LIBRARY.md` §10.4）

| # | 缺陷 | 一句话 |
|---|---|---|
| D1 | 起点与锚点被同一字段绑死 | 想换起点必然改变锚定强度 |
| D2 | `prior_strength` 从不衰减 | 坏先验的拉力永不消失 |
| D3 | 全零相关性分支用 `prior`、非全零用 softmax | **不连续**（0 vs 1e-6 结果差很多）|
| D4 | `min_observations=4` | n=4 时 Spearman 只有几个离散值 |
| D5 | 相关性用累计全历史 | 早期噪声永不衰减 |
| D6 | `temperature=0.25` 极陡 | 一个 proxy 易"赢者通吃" |

---

## 4. 跑实验的标准流程

```bash
# ① 写配置（从已有 config 复制改名，别新建一套）
cp config/adaptive_global_e200.yaml config/<新实验>.yaml
#    必看字段：episode / evaluation_interval / trade_off_coeff /
#              reward_weight_mode(fixed|ppa_correlation) / reward_weight_prior_strength /
#              use_dmp_for_evaluation: True / evaluate_best_reward_with_dmp: False

# ② 干跑检查计划
DRY_RUN=1 CONFIG=<新实验> BENCHMARKS='superblue18' SEEDS='3 7 11' \
  VARIANTS='adaptive_global' GPU_IDS='0 1 2' bash script/run_experiment_matrix.sh

# ③ 真跑（tmux 里，必须显式 RUN_ROOT 避免同秒碰撞）
tmux new-session -d -s <名字> "cd <root> && RUN_ROOT=<root>/long_runs/<日期_名字> \
  CONFIG=<新实验> BENCHMARKS='superblue18' SEEDS='3 7 11' VARIANTS='adaptive_global' \
  GPU_IDS='0 1 2' RESUME=1 bash script/run_experiment_matrix.sh"

# ④ 汇总
/usr/bin/python3 script/summarize_experiment.py long_runs/<run> --output-dir /tmp/arch
```

**`VARIANTS` 语义**（决定 `--reward-weight-mode/--reward-granularity`）：
`fixed_step` / `fixed_global` / `adaptive_step` / `adaptive_global`。

**执行模式**：`EXECUTION_MODE=legacy`（默认）关掉所有性能优化、同步评估，用于可比实验；
`optimized` 才开 AMP/worker-rollout 等。

---

## 5. 当前结论（可直接引用，附证据编号）

| 结论 | 数值 | 证据 |
|---|---|---|
| 秩归一化 penalty 必要 | 相关性从粗值变平滑分数值 | LEDGER R1 |
| global 粒度是自适应前提 | step 下自适应无效 | R1 |
| **df 是唯一跨电路一致为正的 proxy** | sb18 +0.40 / sb1 +0.37（对 tns 更负） | R1/R2 |
| `reg` 符号随电路翻转 | sb18 负、sb1 正 | R2 |
| **方向本身有价值**（冻结即可） | −2.81%（sb18）/ −7.12%（sb1） | R3/R4 |
| **warm 起点优于冻结/默认** | −3.06% / −9.38% | R11 |
| `prior_strength` 0.25 > 0.5 | D 臂 −2.69% vs B 臂 −3.06% | R11/R12 |
| **uniform（无方向）已能 −2.91%** | 264.6M，终点自己漂到 df=0.493 | R20 |
| **hier 不能单独主导** | H1 sb18 −1.15% / sb1 −13.60% | R17 |
| **df+hier 最好**（但只有一点） | sb18 −4.93% / sb1 −15.93% | R17 |
| **探针等预算 6/6 全胜，但归因被推翻** | sb18 −1.41% / sb1 −5.96% → 其中方向迁移净效应 **+0.09%≈0**，全部来自多 8 次评估 | R19/R25 |
| eval=100 是甜点 | 264.9M（50→267.2、200→269.0） | R8/R9 |
| 训练长度：90% 收益在 ep2200 | 3000 轮 = 15000 轮的 99.14% | R15/R18 |
| **warm 组不能当剂量曲线** | 标签 0.33/0.40/0.50 → 终点 0.42/0.54/**0.26** | §10.2 |
| **frozen 地形有脊**：df 0.40–0.50 × hier 0.10–0.30 | 3 seed：df50_hier20 **260.28M（−4.50%）**、df40_hier30 264.05M；df=0.20 整行贴基线 | R21 |
| **frozen 追平 warm** → 自反馈没有额外贡献 | H2 warm 258.95M vs df50_hier20 frozen 260.28M（差 1.3M < 摆幅 7–8M）| R21 |
| **省评估不划算**（14 次 +2.04% / 12 次 +1.82% / 8 次 +4.80%） | 三种形状全输；观测少 → 留在 reg-heavy 先验 | R22 |
| **评估次数 vs 初始点**：uniform@17 ≈ reg-heavy@25 | 264.63 vs 264.81 → 两个杠杆疑似替代（A/B/C 在验）| R20/R25 |
| **best 落在中段**：中位数 ep 1800，1200–2200 占 14/21 | → 「前重后轻」方向本身错 | R22 |
| **sb1 上 uniform 不如探针 warm**（与 sb18 相反） | 495.04M（n=3，−1.16% vs B0，比 P 差 +5.11%） | R23 |
| **P 的收益 = 评估密度，不是方向迁移** | E1-B（25 次评估/无迁移）264.81M（−1.51%）；P−E1-B = +0.25M | R25 |
| **中段密 12 次也不行** | 272.31M（+1.28%）→ 主导因素是次数不是位置 | R24 |
| **GAE(λ=0.95) 无 PPA 增益** | 276.93 vs MC 272.55（Δ+4.39M，噪声内）；机制生效（adv_std 0.008→1.0、critic_ev −5.8→+0.9）但 best 不动 | R35 |
| **拥挤度 info 通道无增益** | 270.98 vs ctrl 272.55（Δ−1.57M，噪声内）；0-GPU 诊断 |ρ|≈0.5 未转化为在线收益 | R36 |
| **surrogate 触发（n=6）≈ trig，但评估减半** | 262.93M vs trig 263.23M，评估 7.7 vs 17.2；对 fixed 268.86 仍 −5.93M（⚠️ 原「比 trig 好 4.2M」已作废）| R30 更正 |

---

## 6. 踩过的坑（照抄这份能省几小时）

| 坑 | 症状 | 解法 |
|---|---|---|
| **`rsk get` 静默挂起** | 下载 200KB 文件卡 48 分钟 | **用 `scp -o ConnectTimeout=10`**；所有 `rsk exec` 加 `--timeout` |
| **同秒启动两个矩阵 → RUN_ROOT 碰撞** | summary.csv 被两个批次交叉写入 | 显式 `RUN_ROOT=<日期_名字>`，不要靠时间戳 |
| **失败 run 残留半成品 CSV** | 汇总时把坏数据算进去（曾误判 df=.40 更差） | `summarize_experiment.py` 报 "multiple eval_metrics.csv" 时，先把无 `physical_evaluations.csv` 的目录移走 |
| **OpenTimer flaky 崩溃** | `nlohmann::json parse_error` + core dumped，exit 134 | `RESUME=1` 重跑；与配置无关 |
| **新版 matplotlib + 系统 mpl_toolkits 冲突** | 所有新 run 在 import DREAMPlace 时 `ImportError: cannot import name 'docstring'` | 系统 `matplotlib-3.5.1-nspkg.pth` 把 `mpl_toolkits` 钉在 `/usr/lib/python3/dist-packages`，与 `~/.local` 的 matplotlib 3.10 不兼容。修法：把 DREAMPlace 里 8 处 `from mpl_toolkits.mplot3d import Axes3D`（只在 3D 调试画图用）包成 try/except + `Axes3D = None`（install 与源码两份都改） |
| **NaN PPA 让任务整体崩** | `ValueError: PPA metrics must be finite` | 待修（TODO 健壮性）；临时靠重跑 |
| **`log()` 写 stdout 污染 `$(...)`** | 配置名带上时间戳 → 矩阵 rc=2 | 日志一律 `>&2`，stdout 只留返回值 |
| **bash 运行中改脚本** | 读到错位、行为诡异 | 运行中的脚本不覆盖；改成 `.fixed` 等它结束后替换 |
| **幻灯片手写数字与数据不符** | 改图后忘了改表 | **所有数字从 `export_fig_numbers.py` 导出的 JSON 读** |
| **把 legality 失败当成结论** | 曾误判「评估太稀→非法布局」 | 全库基础率 80/4134≈1.9%，26 个 run 都有 → 是背景噪声，`valid=0` 要报数但别做因果 |
| **E10 网格是 11 格不是 12** | df=.50+hier=.30 会让 `reg = 0` | 构造权重时 reg 是残差项，先算一遍再建 config |
| **`pkill -f <脚本名>` 会打死整个 tmux** | tmux server 的 argv 带会话命令 → 匹配到自己 → 全会话 SIGHUP | **只用 `tmux kill-session -t <名字>`**；要杀子进程就按 `--config` 精确匹配 |
| **partial run 的 final 不能当真** | 被中断的 run 最后一行只是「中断时的值」 | 归档脚本已按 `SUCCESS` 标记 `complete`，final 只统计完整 run |
| **DMP 跨进程漂移 ~1.3M** | 同一布局两个进程各评一次，gp 差 1.33M（同进程内连评只差 0.036M） | **跨进程比较必须用「同进程起点→终点」的 Δ 口径**；绝对数字只能同进程内比。这与 Batch Dimension 论文的「different summation order at float32 error floor amplified by chaotic dynamics」是同款现象——是噪声底，不是 bug |

**零副作用开关的三层验证协议**（借自 Batch Dimension 论文的三层等效法）：
任何默认关闭的开关（`info_masks`、`reward_surrogate_mix`、`regularity_sign`、`macro_order`…）上线前按三层验证：
① **bitwise**：默认路径与历史逐字节一致（如 `macro_order: maskplace`）；
② **deterministic pointwise**：对照臂逐 seed 完全一致（如 mc_ctrl/cong_ctrl 275.2/270.7/271.7）；
③ **ensemble-statistical**：跨进程 gp 分布/sd 一致即可，接受 ~1.3M 的求和顺序漂移当噪声底，**不要求逐位相等**。
| **OpenROAD-flow 不在 git 里了**（12-02 起） | 新 clone 后 Tier-2 直接失败（`designs/nangate45/.../config_EXPlace.mk` 找不到） | `script/setup_openroad_flow.sh restore`（拉 `vendor/openroad-flow` 分支）；改过那 13 个文件就跑 `... check` |

---

## 7. 文档地图（按用途找）

| 想做什么 | 看这里 |
|---|---|
| 现在有什么待跑实验 | `research/QUEUE.md`（含组会结论、P0/P1/P2、E1~E10）|
| 已跑完的结论与数字 | `research/LEDGER.md`（R1~R29，含修正警示）|
| 单个实验族的完整设计 | `research/DESIGNS/*.md` |
| 论文启发 + 机制缺陷 + 待验证假设 | `.local/papers/notes/IDEA_LIBRARY.md`（§0~§10）|
| **某一天做了什么、哪些说法被修正** | `research/SESSION_2026-11-27.md` |
| **机制问题（ps/T 语义、触发式评估、port 掩码、为什么只学 4 个）** | `research/MECHANISM_QA.md` |
| **用内层训练信号（KL/熵/EV）触发外部评估** | `research/DESIGN_ppo_trigger.md` |
| **步级功劳分配（γ / GAE / 分段奖励）** | `research/DESIGN_credit_assignment.md` |
| **答辩 deck 怎么改（.pptd/.page 格式、渲染器、配色、每份 deck 的脚本）** | `research/DECK_PIPELINE.md` |
| 2026-12-02/03 这轮做了什么、哪些说法被推翻 | `research/SESSION_2026-12-03.md` |
| 组会材料与图 | `reports/group_meeting_2026-12-03/`（最新）+ `.local/archive/group_meetings/`（历史）|
| 冷归档原始数据 | `experiment_records/<日期_批名>/` |
| 代码里待办 | `TODO.md` |
| 本地/云端/GitHub 路径 | `LOCAL_REMOTE_MAP.md` |
| 当前在跑什么 + 交接给下一个 agent | `NEXT_AGENT.md` |

---

## 8. 写文档 / 做图的硬规则

**对照基线（2026-12-01 新规则）**：
- **科学对照 = `uniform` 开局**（`trade_off_coeff=[.2375×4,.05]`，无偏向先验）——问"方向值多少"时一律与它比；
- **`fixed_global` 原始 reg-heavy 权重（272.55M）只作"vs 论文"的参考**，不再作为主基线，
  因为它本身带偏向（reg 占 45%），拿它当基线会把"去掉偏向"的收益算进我们的方法；
- 报告里两个数都写：`Δ vs EXPlace`（对外可比）与 `Δ vs uniform`（科学上诚实）。

1. **不手写数字**：图上的数字必须来自 `script/export_fig_numbers.py` 生成的 JSON。
2. **warm 臂的标签必须写 `init`**（如 `init df=.50`），并同时报 final 与全程平均。
3. **冻结 vs 自适应要标清**：`fixed` 才是"方向剂量"，`ppa_correlation` 是"起点+自反馈"。
4. **评估次数不同时必须同报墙钟**，否则"更少评估"会被误读成"更强方法"。
5. **3 seed 只说描述性结果**，不写"显著"（MarkovReview 的教训）。
6. **只改一个变量**；内层改动要冻结外层。

---

## 9. 下一步（按组会决定）

0. **（已完成 11-27）E1-B 归因**：结论是「P 的收益来自评估密度」→ 见 R25。
1. **E1-B 的 sb1 版**：sb1 上 P 的 −5.96% 是否也只是密度（3 seed × 8h）
2. **E10 补 seed 7/11**（已完成 11-27：冠军是 df=.50×hier=.20 = 260.28M）；下一步是 warm 精调
   各补 2 seed = 6 个任务 → 才能把 R21 从「描述性单点」升级为可写结论。
2. **warm 精调**：用地形图最优点（df=.40×hier=.30）做 warm 起点，看能否超过 H2 的 259.1M。
3. **重设探针问题的问法**：R23 说明 sb1 上 uniform > P。要证明「探针方向有净增益」，
   应当做「uniform → warm 精调」而不是再比 P vs B0。
4. **A3（df 细分）**：先花 30 min 查 verilog 有没有层次信息，决定 A3a 是「几天」还是「两周」。
5. **E1 三臂归因**（评估密度 vs 方向迁移）：仍缺，但优先级已下降（E8 显示加密评估无益）。
