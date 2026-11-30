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
- [ ] 评估是否可以直接更新 `dmp_placer.pos`，减少重复 PlaceDB/初始化开销。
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

- [ ] 增加 seed `17/23/29`（**未做**：这两组 seed 只在早期 halo 族用过；当前 adaptive 线全是 3/7/11。
      补 seed 是最便宜的降低不确定性手段，见 `research/SYNTHESIS_2026-11-28.md`）。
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
      脚本从 `reward_weights.csv` 自动写入。参考 TODO 下方「工具」节。
- [x] 固化方向为默认 `trade_off_coeff`：**暂不固化**。C 臂在 sb18 拿到 261.29M（−4.13%），
      但 sb1 上无同向证据，且方向跨电路会变（reg 的 corr 符号翻转）→ 方向应进方向库按电路选。
- [x] ~~A1: SE 通道注意力编码器~~ —— **组会决定不做**（只做通道重标定，不解决宏–宏长程依赖，预期 ≤1%）。
- [x] **E8 固定评估表**：`evaluation_schedule` 已实现并跑完三种形状（14/12/8 次），**全部输给均匀 15 次** → LEDGER R22/R24。
- [ ] **E8 触发式评估**（唯一没做的分支）：`|Δbest_proxy|/best_proxy > 阈值` 且间隔 ∈[100,600]。
- [x] **E10 heavy 策略 v2**：frozen (df × hier) 网格 11 格跑完，冠军 df=.50/hier=.20 = 260.28M（−4.50%，3 seed）→ R21。
- [x] **开局参数策略**：uniform@10 / uniform@25 / E10方向@17 / 先验衰减 / 温度退火 → R25/R26。
      **结论：起点方向是唯一大杠杆；评估次数是燃料；系数退火里"先验衰减"有害。**
- [ ] A3: df 掩码细分（DAS-MP 四种连接；开关 `df_mask_mode`）。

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
- [ ] `config/directions.yaml`：方向库，记录每个 benchmark/seed 的收敛方向。
- [ ] `script/build_surrogate_dataset.py` 扩展：优先读 `surrogate_observations.csv`
      （对齐成本），回退到 `eval_metrics.csv`。
- [ ] `src/model/cnn.py` 加 SE block，开关 `use_se_attention`（默认 False）。
- [ ] `place_env.get_dataflow_mask` 加 `df_mask_mode`（默认 `single`；`dasmp` 拆四类连接）。

## 暂不做

- [ ] 不在同一个 `ProblemInstance`/`PlaceDB` 对象上并发调用 DREAMPlace。
- [ ] 不把 cu118 PyTorch 与未经验证的 CUDA12 extension 当作正式性能基线。
- [ ] 不用 GP-HPWL 单独宣称 PPA 改善。
- [ ] 不把单 benchmark、3 seed 的结果写成统计显著或普适结论。

## P1: OpenTimer 段错误（2026-11-30 实测）

`opT010_s7`（T=0.10 + seed 7）连续两次 **exit 139 = SIGSEGV**，都挂在 `launch rc tree construction...`
（OpenTimer 构建 RC 树），崩溃前 legalization 位移 14.66、Greedy 2.45 s ⇒ **是"坏布局触发 OpenTimer
的 bug"，不是随机 flaky**，重试无效。

**已尝试且不可用**：把时序评估放到 fork 出来的子进程（`opentimer_isolated: True`）。
- 崩溃路径 OK：注入 `OPENTIMER_SIMULATE_CRASH=1` 后 run 继续跑，评估记成 `valid=0, opentimer_signal:11`。
- **正常路径不可用**：`fork()` 后子进程里的 OpenTimer 调用永不返回（每次评估 `opentimer_timeout:120s`），
  因为父进程已持有 CUDA context 与 OpenMP 线程 ⇒ 打开该开关会把**所有**评估变成 valid=0。
  已在 `main.py` 加启动警告，默认关闭。

**已实现的缓解（提交 `1b757a2`）**：`async_evaluation: 1` 时评估跑在 Ray actor 里，`main.py` 把所有
对该 actor 的 `ray.get` 包成 `async_get()`：worker 崩溃（`RayActorError`）时自动重建 actor、把这次评估
记成 `valid=0, failure_reason=evaluator_worker_crashed` 并继续训练；成功后的 `save_placement/plot`
也走同一包装。崩溃钩子：`EVALUATOR_SIMULATE_CRASH=1` 或 `/tmp/EVALUATOR_CRASH_TRIGGER` 存在时
actor 直接 `os._exit(9)`。

⚠️ **验收状态**：白天这台机器有 ~390 个 ray worker（别人的任务），evaluator actor 排不上、第一次
评估一直 pending，`evaluate()` 从没进入 ⇒ 崩溃路径**尚未在真实集群上验收**。已挂等待器
`script/wait_ray_quiet_and_test_async.sh`（tmux `asyncchk`）：等 ray worker < 50 时自动跑 3 次评估的
小验收，日志 `long_runs/async_crash_test.log`，脚本自己打 PASS/FAIL。

**其余可用做法（按代价）**
1. 把崩溃的 (config, seed) 对当作不可跑，换 seed（T=0.10 已换 seed 29）。
2. 用 `async_evaluation: 1`（见上）。
3. 长期：独立 evaluator 进程 + 重启/跳过策略。
