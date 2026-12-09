# EXPlace 改进 TODO

本文档只记录下一步工作，不替代历史结果。每个实验完成后，应把命令、配置、
commit/工作区状态、原始日志和结论追加到 `EXPERIMENT_ARCHIVE.md`。

## P0: 先保证可比性和可复现性

- [x] 增加 `script/capture_run_metadata.sh`，记录 Python、PyTorch/CUDA、driver、
  GPU、DREAMPlace CMake cache、git 状态和生成文件状态。
- [x] 矩阵启动时自动保存 `<RUN_ROOT>/run_metadata.txt`；任务目录仍保存
  `command.sh` 和 `resolved_config.yaml`。
- [x] 增加 `script/summarize_experiment.py`，从非零 `gp_hpwl` 行识别真实物理评估，
  分别报告 best GP、best TNS、best WNS、final 和 best-to-final。
- [x] 确认 `hcg.lp`、`vcg.lp` 是 DREAMPlace 生成物并加入 `.gitignore`；这两个文件
  在历史提交中仍被跟踪，运行产生的本地改写不得加入后续提交。
- [ ] 在正式 GPU 节点重新采集一次 cu118 基线，记录真实 GPU/driver 和 native
  `sm_XX` 架构。
- [x] 在同一 benchmark/seed 上确认 `final`、`best`、`best-to-final` 三种指标口径；
  结果归档在 `experiment_records/20260920_superblue18_4x3/`。

## P0: CUDA 12 算子迁移

- [x] 增加 `script/build_dreamplace_cuda12.sh`，强制独立 build/install 目录、显式
  CUDA 架构，并自动保存命令、metadata、完整日志和第一条错误。
- [ ] 在 `DREAMPlace/build-cuda12` 中隔离编译，不覆盖当前 `DREAMPlace/install`。
- [ ] 建立失败算子清单：源文件、第一条 compiler error、CUDA API、最小修改。
- [ ] 逐个重写 CUDA 12 不兼容算子，并保留 cu118 原实现用于 A/B 对照。
- [ ] 对每个算子做 CPU/cu118/CUDA12 输出和梯度比较。
- [ ] 完成完整 DREAMPlace import、单次 placement、三次重复稳定性测试。
- [ ] 对同一输入测量 100/300/1000 iterations、legalization、OpenTimer 和显存。
- [ ] 只有通过数值和 placement-level gate 后，才将 CUDA12 标记为可比较基线。

详细记录入口：`CUDA12_MIGRATION.md`。

当前主机（2026-09-21）有 CUDA 12.2 toolkit，但 NVIDIA driver 不可用，且
`/usr/bin/python3` 的 PyTorch 是 `2.0.0+cu118`。可以做隔离编译诊断，不能完成 GPU
正确性/性能 gate。当前 preflight 在 `experiment_records/cuda12_20260921/`。

## P1: DREAMPlace 评估流水线

- [ ] 增加 short/full 两级评估：short 用于筛选，full 用于最终报告。
- [ ] 验证 100/300 iterations 与 1000 iterations 的 Spearman/Kendall 排名相关性。
- [ ] 实现独立 evaluator process；请求只传不可变 macro placement snapshot。
- [ ] 使用有界 latest-wins 队列，避免旧 placement 堵塞训练。
- [ ] 记录 evaluator version，过期结果不更新 adaptive reward weights。
- [ ] 实现 DREAMPlace standard-cell warm start，并与冷启动做单独消融。
- [x] ~~评估是否可以直接更新 `dmp_placer.pos`~~ —— **已证伪（R45）**：warm-start 把 DMP 锁进旧盆地，
      Δgp 最大 +41.8M，等效门禁否决。
- [ ] 将 DEF、PNG、model checkpoint 写入独立 writer process，主训练循环不等待磁盘。
- [ ] 对评估结果增加 placement hash/cache，避免相同 placement 重复跑 DREAMPlace。

## P1: RL 和数据通路效率

- [ ] profile 每个 mask generator，确认 `df/hier/wire/reg/port` 的实际耗时。
- [ ] 缓存只依赖 macro geometry 的 mask，并向量化依赖已放置 macro 的更新。
- [ ] 用 compact channel tensor 或按需重建替代完整 flattened transition。
- [ ] 让 Ray worker 按 episode 返回 rollout fragment，减少逐 step 大 observation 传输。
- [ ] 每个 PPO minibatch 只做一次 device transfer。
- [ ] 在数值对照通过后测试 CNN 分支 mixed precision。
- [ ] 单独测量 GPU utilization，区分 GPU 空转、CPU mask、PPO 和物理评估等待。

## P1: 评价指标和实验设计

- [x] 增加 seed `17/23/29`（部分完成：opC s17/23、T 扫描补 s29/31/37、e10 冠军补 s29/31/37）。
      **新规则（2026-12-01）**：主结论一律 n≥5，并改报 **median/IQR**——T=0.50 的 3 seed 258.0
      vs 8 seed 269.7、E10 单 seed 冠军翻车，两次 winner's curse 证明 3 seed 均值系统性偏乐观。
- [ ] **方差缩减主张验证**：trig sd≈1.9M、openA05 sd≈1.7M vs 普通臂 2.6–7.5M——
      「好开局 + 触发式评估把 seed 方差压到 1/3」。补 trig seed 17/23/29 确认后可以作为独立卖点。
- [x] 增加 `superblue1`、`superblue3`（已完成；df 一致正、reg 随电路翻转）。
- [ ] 补充 rWL、rOverflow、congestion、DRC；条件允许时补 Power/Area/NVP。
- [ ] 明确 post-placement OpenTimer、post-GRT、post-DRT 的评估阶段和量纲。
- [ ] 使用固定 checkpoint/validation 选择，减少周期物理评估后取 best 的选择偏差。
- [ ] 增加 `port` 可学习对照，确认 `.05` 不漂移是约束还是数据结果。
- [ ] 报告每个 seed 的绝对值、均值、方差和 best-to-final，而不只报百分比。
- [ ] 将 `fixed_global` 保留为反例，验证 global reward 单独是否足够。

## P2: PPA surrogate 方向

- [x] 收集 placement、proxy costs、GP-HPWL、TNS、WNS 的统一数据集（`script/build_surrogate_dataset.py`，298 行）。
- [ ] 先训练 post-placement surrogate，用于 checkpoint ranking，不直接改变 PPO reward。
- [x] 验证 surrogate 排名与真实 DREAMPlace/OpenTimer 的相关性（df 最稳：gp_hpwl +0.37~0.40、tns -0.39~0.66）。
- [x] **排序可预测性验证（2026-12-01，`script/surrogate_rank_analysis.py`）**：聚合全库
      163 个 run / 2947 行 `surrogate_observations.csv`，留一 run 交叉验证：
      **线性组合（M1）全面超过单 df 启发式**——sb18 within-run 0.51 vs 0.31、pooled 0.68 vs 0.43；
      sb1 pooled 0.78；tns/wns pooled 0.6–0.68（单 proxy 在 run 内是负相关，线性组合翻正）。
      **best-checkpoint recall**：预测 top-3 含真实 best，中位差距 sb1 0.02% / sb18 1.1%。
      ⇒ 结论：proxy→PPA 排序可用（checkpoint 排名、触发器升级），不能替代物理评估（within-run 只有 ~0.5）。
- [ ] **surrogate 应用一：触发式评估 v2**——trig 现用裸 `|Δscaled_reward|>3%` 触发，
      换成「surrogate 预测有改善才评」。接在已验证的 trig 机制上，改码小。
- [ ] **surrogate 应用二：评估间隔内的 checkpoint 排序**（省 DREAMPlace 调用）。
- [ ] **surrogate 应用三：混合终局奖励（回放通过，A/B 在跑）**（`reward_surrogate_mix`，默认 0=关）：
      回放门禁（`script/surrogate_reward_mix_replay.py`，210 run）：β=0.3 的混合 reward
      在全部 4 个电路上 within-run Spearman(cost, gp) 不输现状
      （sb18 0.344→**0.433**、sb4 0.500→0.565、sb3 0.590→0.665、sb1 0.581→0.584）⇒
      现状 reward 在 sb18 上是最弱一环。A/B：`reward_surrmix_b03_sb18`（β=0.3、sb18 系数 R²=0.628、
      fixed 外层）× seed 3/7/11 在跑（`queue_20261205_surrmix`），对照 = mc_ctrl 272.55±1.95（已有）。
      通过后：β 扫描 {0.1, 0.5} + sb4/sb1 系数拟合扩展。
- [ ] 再考虑加入 Post-GRT 标签和 PPAPlace 风格 dual-stream predictor。
- [ ] 仅在 surrogate 稳定后，将其用于 adaptive weight 或 terminal reward。

## P1: 自适应奖励权重（rank penalty + df-heavy 方向）

- [x] `ppa_penalty_normalization: rank` 修复 HPWL/TNS/WNS 量纲/变异失衡（`adaptive_reward.py`）。
- [x] df-heavy 固定方向出样本验证：sb18 -3.9%、sb1 -7.1%（优于原始 fixed 和 adaptive）。
- [x] eval 频率消融：eval=100 是甜点（50/100/200 对比）。
- [x] 长跑收敛：ep10000 权重收敛到更均衡分布，df↑reg↓ 方向稳定。
- [x] warm-start：df-heavy 作为 adaptive 初始先验（见 LEDGER R11）。
- [ ] 参数库（方向库）：`config/directions.yaml` + `--direction-from <名>` CLI 读取方向；
      脚本从 `reward_weights.csv` 自动写入。参考 TODO 下方「工具」节。
      **优先级上升**：C 臂证明「用固定方向当 init」是目前最好的开局（261.29M），方向库正好承载它。
      前置：扩到 ≥5 个电路（sb3/sb4/sb10 各补 frozen 2–3 格 × 3 seed），否则库里没有可迁的条目。
- [x] 固化方向为默认 `trade_off_coeff`：**暂不固化**。C 臂在 sb18 拿到 261.29M（−4.13%），
      但 sb1 上无同向证据，且方向跨电路会变（reg 的 corr 符号翻转）→ 方向应进方向库按电路选。
- [x] ~~A1: SE 通道注意力编码器~~ —— **组会决定不做**（只做通道重标定，不解决宏–宏长程依赖，预期 ≤1%）。
- [x] **E8 固定评估表**：`evaluation_schedule` 已实现并跑完三种形状（14/12/8 次），**全部输给均匀 15 次** → LEDGER R22/R24。
- [x] **E8 触发式评估**（2026-11-30 跑完，3/3 SUCCESS）：`rel_change=0.03, gap∈[200,600]`，
      17–18 次评估，best 259.24/259.06/262.43 → **mean 260.24M、sd 仅 ~1.9M**（追平 frozen 冠军
      260.28M，且是所有臂里方差最小的）→ 固定表三形状全输（R22/R24）后，触发式是第一个赢家。
      **待办**：补 seed 到 n=6 确认方差优势；做触发机理分析（触发时刻 × 权重轨迹，解释为何固定表必输）。
- [x] **E10 heavy 策略 v2**：frozen (df × hier) 网格 11 格跑完，冠军 df=.50/hier=.20 = 260.28M（−4.50%，3 seed）→ R21。
      补 seed 29/31/37 在 2026-12-01 被杀（GPU 被抢，ep2260 处中断）→ **待 RESUME 重跑 3 个**。
- [x] **开局参数策略**：uniform@10 / uniform@25 / E10方向@17 / 先验衰减 / 温度退火 → R25/R26。
      **结论：起点方向是唯一大杠杆；评估次数是燃料；系数退火里"先验衰减"有害。**
- [ ] A3: df 掩码细分。**更新（2026-12-01）**：DAS-MP 宏簇拆分已被离线诊断**证伪**
      （簇内部分与 hier 共线 r>0.88，跨簇部分本身弱，见 `research/OPENING_BOOK_STRATEGY.md` §5）；
      唯一活路是 **A3a cell 级连接**（从 `superblue18.v` 抽标准单元 cluster，30 min 预研至今未做）。
- [x] **开局库 `opening_weights()`（已验收）**：等价性（alpha=1.0 与写死 coeff 逐字节相同）、
      零影响、CLI 校验全部通过（`research/OPENING_BOOK_STRATEGY.md` §1）。
      **alpha 曲线已测三点**（df 路径，17 次评估，sb18）：0.0 → ~264.6M（n=2，s7 flaky 待补）、
      0.5 → **260.77M（n=3，sd 1.7M）**、1.0 → 261.54M（n=5）。单调成立但 **0.5→1.0 进平台**
      ⇒ 方向收益在 df≈0.35 饱和，reg 不必压到 0.10。待补：openA00_s7 重跑、uniform 路径中点 openA05u。

## P1: 早停与评估效率（2026-12-01 新增，回放已出结论）

- [x] **proxy 耐心早停 = 证伪**（`script/early_stop_replay.py`，207 个完成 run 回放）：
      `scaled_reward` 在 ep400–800 就进平台，而真实 best 中位数落在 ep1800——proxy 耐心
      在 best 到来之前早就触发，任何 patience 都救不了。**别再往这个方向做。**
      （副作用：这解释了 trig 的收益不可能来自「proxy 能预测改善时机」，机理分析更必须做。）
- [x] **物理评估版早停回放**（`script/early_stop_replay_evalbased.py`，318 run、5 个 benchmark）：
      「连续 K 次评估 best 无改善 → 停」。K=4 时 sb18 省 ~40% 墙钟、中位损失 0.00%（但 max +11.75%）。
      ⇒ **中位无损失，尾部有风险**（~15% 的 run best 来得很晚，如 ep3200）。
- [ ] **早停开关化（仅用于 sweep，不用于定稿 run）**：`early_stop_eval_patience: K`（默认 0=关）。
      注意与「评估次数是燃料」机制的冲突：坏开局下早停 = 自断燃料，只应在 alpha=1.0 好开局下用。
- [ ] **trig 触发机理分析**（0 GPU）：把 trig 三个 run 的触发时刻 × 权重轨迹 × proxy 变化画出来，
      对照 E8 被否的三种固定表——回答「自适应排布到底长什么样、为什么固定表怎么排都输」。
- [ ] **blend_direction() 离线回放**（0 GPU，`SESSION_2026-11-27` §7）：`n/(n+k)` 收缩混合
      早期 corr 与先验；探针被否的根因是方向估计精度不足，这是唯一没被否掉的探针变体。

## P2: 新优化维度（权重空间已饱和，往这几处找增量）

- [ ] **方向库 warm 首测（corr 归一化先验，在跑）**（`queue_20261209_warmdir`）：
      sb4 warm `[0.087,0.392,0.257,0.214,0.05]`（corr: hier 主导）× seed 3/7/11，对照 = unidir sb4 388.05M；
      sb7 warm `[0.000,0.358,0.208,0.385,0.05]`（corr: wire 主导、reg clip 到 0）× seed 3/7/11，
      对照 = unidir sb7 910.60M。依据 = corr 归一化（clip(corr,0)/Σ×0.95+port），
      剔除 mean-final 里的 uniform 锚点污染（weight = 0.75·EMA(corr 目标) + 0.25·prior）。
      通过 = 「电路特异先验」从描述变为可执行资产；不通过 = 方向库降级为描述性材料。

- [x] **拥挤度 info mask（0 GPU 验证通过，待训练 A/B）**（commit c8edfd0 / ab452c7 / 4400de3）：
      `info_masks: [congestion]` = 观测专用通道（不进 reward、不进 soft mask），
      高斯模糊 occupancy（σ=5 格）；`place_env`/`state_parsing`/`cnn`/`main` 管道已打通。
      验证（`script/congestion_mask_diag.py`）：
      ① 正确性——归一化动态正常（cong_mean 随画布填充 0.004→0.354），单测通过
      （test_async_safety / test_evaluation_mode 是 ppo_stats 提交遗留的 mock 不匹配，
      `update(episode=...)` 与 ModeRecordingAgent 不兼容，与本改动无关，待修）；
      ② 冗余门通过——像素 |ρ| 对全部 6 个现有 mask <0.8（max 0.63 vs df 瞬态，
      均值 <0.15），sb18/sb4 一致；
      ③ 潜力——归档布局 density_under_macros vs best gp_hpwl 的 Spearman =
      **−0.49（sb18，n=175）/ −0.53（sb1，n=46）**，密度信号可预测终局质量；
      **⚠️ 符号为负：高密度 = 好**（宏靠拢 → 线长短）⇒ 只能作 info 通道，
      朴素「拥挤惩罚」方向是反的（这正证明观测专用管道是对的）；
      ④ 成本——含在 step 内（全 step ~412ms）。
      下一步：等 ppo_stats 内层诊断确认欠拟合方向 → sb18 × fixed 外层 × 3 seed A/B。
      sb4 归档布局太少（仅 5 个 order run），Part B 数据不足，A/B 也别选 sb4（R34 教训：sd 27M）。
- [x] **正交候选门禁（2026-12-07，`script/mask_orthogonality_diag.py`）**：iopull（端口拉力）与
      lookahead（前瞻拉力）**淘汰**——像素 ρ vs wire = **1.000 / 0.967**（早期画布上 wire 的
      端点主要是端口/原型引脚，两个候选实际是 wire 的子集/复制）；congestion 通过（max|ρ|=0.149）
      但已被 R36 证伪过（info 通道无效应）。候选池结论：**没有新的正交算法活下来**，
      唯一在测的「新方向」是 reg 符号翻转（−reg，corr(reg) 符号翻转电路的重塑，
      `queue_20261207_regneg`，sb18×3 + sb7×3，对照 = queue_20261207_unidir_ev100 / unidir sb7）。

- [ ] **宏放置顺序 v2：重要性排序 + 合成 score（双轨验证）**（IDEA_LIBRARY §12.3/§12.4）：
      **阶段 0 已完成**（`script/order_feature_diagnostics.py`，0 GPU）：sb18 只有 57 宏/61 宏间 net，
      拓扑全家塌缩一维（degree↔pr_hg ρ=0.984/0.931），area 与拓扑负相关 −0.5~−0.6（两条独立轴）⇒
      score 定为两维 `w_area·rank(area) + w_pr·rank(pagerank_hg)`。
      **钩子已实现**（commit 26f3de7）：`place_env.py` macro_order dispatch
      （maskplace 默认逐字节一致 / size_desc / degree / pagerank / score / random / file），
      `_pagerank_hg` 超图两步游走（P = D_v⁻¹HWD_e⁻¹Hᵀ，W=1/(|e|−1)），cluster 跟随独立开关，
      `macro_order.csv` 审计落盘。
      **阶段 1 在跑**：`config/order_sb4_*.yaml` 5 臂（w000/w050/w100/maskplace/random）× sb4 +
      ppr6（personalized pagerank，teleport ∝ area，d=0.60，3 seed 并行），
      `reward_weight_mode=fixed`；中期 ep≤1400 见 LEDGER R32。
      **⚠️ 标签更正**：`macro_order_score=[w_area, w_pr]`，w000=纯 pagerank、w100=纯 area；
      更正后中期信号：纯 pagerank −21.8M vs 对照、纯 area 有害（仅 n=1 不结论）。
      跑完后：补 seed 到 n=3；仅网格出现内点最优才开 `macro_order_adaptive`（双自适应永不同时开）。
- [x] ~~**WNS 专家 mask（动态版，门禁先行）**~~ —— **❌ 已关闭：S1 门禁否决（LEDGER R32）**。
      用归档布局复跑 OpenTimer（0 GPU，5 电路）：最差 20 条时序路径经过的 net 中
      **宏间 net 只占 0–2.1%**（sb18 0.81%、sb4 1.81%、sb1 0%、sb3 1.74%、sb10 2.07%），
      触及宏覆盖率 ≤9.8%。最差路径几乎全在 std cell 组合逻辑，宏只是端点 ⇒
      任何宏级几何 mask 都无法实质影响 WNS，§12.2/§12.6/§12.7 整条线关闭。
      时序杠杆在 DREAMPlace/std cell 阶段，不在 RL 宏放置。
- [ ] **开局预测 = 锚点库**（IDEA_LIBRARY §12.1）：不做在线预测（探针 2.0 已证伪），
      做「电路特征 → 验证过的锚点」的选择规则；0 GPU 部分（电路特征表）可先行，
      规则本身等 sb3/4/10 数据到位再定。
- [ ] **扩 benchmark 到 sb3/sb4/sb10**：方向库和「电路特征 → alpha」需要 ≥5 个电路；
      也是 related work 同口径对比的刚需。每电路 frozen 2–3 格 × 3 seed 即可起步。

## P1: 健壮性（本轮实测暴露）

- [ ] **NaN PPA 不应让任务崩溃**：`adaptive_reward.py:observe()` 在 `not np.all(np.isfinite(metrics))`
      时抛 `ValueError`，实测 `20261123_dfscan_040` seed7 因此整任务退出。
      应改为：记录该次评估为 invalid 并跳过更新，不中断训练。
- [ ] **OpenTimer flaky 崩溃自动重试**：`nlohmann::json parse_error`（exit 134）已多次出现
      （`20261121_dfheavy` s11、`20261122_ep10000` s7、`20261122_eval50` s7、`20261124_H2` s3）。
      可在 `run_experiment_matrix.sh` 加「同任务失败重试 N 次」。

## P2: 工具（支撑探针/方向库）

- [x] `script/probe_direction.py`：从探针 run 的 `reward_weights.csv` 提取方向并生成
      warm-start config（`--select last|best`）。
- [x] `script/surrogate_rank_analysis.py`（2026-12-01）：聚合全库 `surrogate_observations.csv`，
      留一 run CV 验证 proxy→PPA 排序可预测性（结论见 P2 surrogate 节）。
- [x] `script/early_stop_replay.py` / `early_stop_replay_evalbased.py`（2026-12-01）：
      早停规则离线回放（结论见 P1 早停节）。
- [ ] `config/directions.yaml`：方向库，记录每个 benchmark/seed 的收敛方向。
- [ ] `script/build_surrogate_dataset.py` 扩展：优先读 `surrogate_observations.csv`
      （对齐成本），回退到 `eval_metrics.csv`。
- [x] ~~`src/model/cnn.py` 加 SE block~~ —— 组会决定不做（A1 归档）。
- [ ] `place_env.get_dataflow_mask` 加 `df_mask_mode`（默认 `single`；`dasmp` 拆四类连接）。
      **先做 A3a 预研**（cell 级），宏簇路线已证伪。

## 暂不做

- [ ] 不在同一个 `ProblemInstance`/`PlaceDB` 对象上并发调用 DREAMPlace。
- [ ] 不把 cu118 PyTorch 与未经验证的 CUDA12 extension 当作正式性能基线。
- [ ] 不用 GP-HPWL 单独宣称 PPA 改善。
- [ ] 不把单 benchmark、3 seed 的结果写成统计显著或普适结论。
