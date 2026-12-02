# NEXT_AGENT.md — 交接给下一个 agent

> 写于 2026-11-26（组会当天）。上一份交接是 `HANDOVER_2026-11-04.md`（已部分过期）。
> 状态速查请看 `AGENTS.md`；本文只讲**现在正在跑什么、接下来做什么、以及别踩哪些坑**。

---

## 0. 仓库拓扑（2026-12-02 已定型，先读这条）

三端现在是**同一棵树**：GitHub `dark-but-spark/EXPlace` 的 `cjy-test` = 云端
`/data0/cjy_cxsj/EXPlace-test/EXPlace` = 本地 `D:\project\PSS-MLOHI\EXPlace`（仓库根）。

- **本地 `.server` 与 `.local/EXPlace` 已退役**（前者是 detached 在 `1e175b4` 的旧 worktree，
  后者是上游 `main@d5d534a` 只读快照）；本地现在直接 `git status` 就能看到真实状态。
- 仓库瘦身：`hcg.lp`/`vcg.lp` 不再跟踪；**`OpenROAD-flow/` 整棵 264MB 也不进了**，
  13 个 overlay 文件在 `patches/openroad-flow/`，固定版本在 `vendor/openroad-flow` 分支，
  用 `script/setup_openroad_flow.sh restore|check|status` 管理。仓库从 267MB → **3.2MB / 501 文件**。
- 冲突判定、备份路径、为什么本地有些文件反而是旧的：`research/CONSOLIDATION_2026-12-02.md`。
- 新规约（避免再次分叉）：**云端只 pull、不写代码**；云端只允许窄路径提交实验档案
  （`experiment_records/<批次>/`、`reports/`），跑实验前的 `git status --porcelain` 必须为空。
- 云端 `queue_20261202` 共 **16 个任务**（TSV 含表头共 17 行）：前 8 个（e10 补 seed ×3、openA00_s7、
  openA05u ×3、trig_s17）已于 12-02 06:10 前跑完并入账 **LEDGER R29**；后 8 个
  （trig s23/s29、**surtrig s3/7/11 = B5 surrogate 触发器**、trig_sb1 s3/7/11）正在 8 张卡上跑
  （13 GiB/卡的是**我们自己的**训练进程，不是别人的）。无状态运行器
  `script/queue_runner_20261202.sh`（pid 3869966）每 60s 轮询；sb18 lane ETA ~13:00 UTC，
  sb1 lane 更慢（~ep240/3500 @ 07:35 UTC）。

---

## 1. 现在的状态（2026-11-27 晚）

| 批次 | 状态 |
|---|---|
| `20261126_*`（E10 11 格 seed 3 / E8 14+8 次 / E3 sb1 uniform） | 19/20 SUCCESS；s7 重跑途中被误杀 → **partial**（best 有效、final 无） |
| `20261127_*`（E10 补 seed 7/11；E8b 中段密 12 次） | C 6/6 完成；E8b s3/s7 完成、**s11 跑中**（等待器 `e8bfin` 会自动刷新归档/图） |

**最新一条（11-27 20:51 跑完的 E1-B，最重要）**：**P 的收益来自"多 8 次评估"，不是方向迁移**
（E1-B = 25 次评估、无迁移 → 264.81M，−1.51%；P − E1-B = +0.25M ≈ 0）。见 LEDGER **R25**。

**这一批得到的四条硬结论**（详见 `research/SESSION_2026-11-27.md` 与 LEDGER R21/R22/R24/R25）：

1. **frozen 追平 warm**：df50_hier20 frozen **260.28M（−4.50%，3 seed）** vs H2 warm 258.95M，
   差 1.3M < 摆幅 7–8M ⇒ **方向本身解释几乎全部收益**，自反馈没有可证明的贡献。
2. **单 seed 冠军不可信**：seed 3 里 df50_hier20 只排第 3（264.08），补 seed 后它才是第一（260.28）。
3. **中段密 12 次也不行**（272.31M，+1.28%）→ 主导因素是评估**次数**不是位置（R24）。
4. **省评估彻底不成立**：14 次 +2.04% / 12 次（中段密）+1.82% / 8 次 +4.80%，
   全部输给均匀 15 次；机制是"观测越少 → 越留在 reg-heavy 先验"。

## 2. 接下来该做什么（按优先级）

| # | 任务 | 成本 | 为什么 |
|---|---|---|---|
| 1 | **E1-B 干净臂**：3500 eps 总预算，`500@ev50 + 3000@ev200`，**全程原始先验、不迁移方向** | 3 seed ≈ 10–11 GPU·h | 这是唯一能把「P 的收益来自前期评估密度 / 方向迁移」拆开的实验，目前完全没做 |
| 2 | **warm 精调**：用 df50_hier20 当 warm 起点 | 4–5 seed | 要赢 258.95M 必须靠更多 seed，1.3M 的差在噪声内 |
| 3 | **正交小网格**：固定 `reg=.10`，扫 df×hier | 9 格 × 3 seed ≈ 46 GPU·h | 现在 df 与 reg 混淆（reg 是残差），这是唯一能分离两者的设计 |
| 4 | **`blend_direction()` 离线回放** | 0 GPU（读 reward_weights.csv） | 见 SESSION §7；先看 k 的敏感性再决定是否上机 |
| 5 | A3a 工程量（verilog 层次信息） | 30 min | 老任务，仍没做 |

⚠️ 别提「E10 最优点是 df=.40/hier=.30」——补 seed 后冠军是 df=.50/hier=.20，
且单格名次都在 seed 噪声内，只能说"低 reg + 高 df 的一带"。

## 2. 接下来该做什么（按优先级）

| # | 任务 | 前置 | 备注 |
|---|---|---|---|
| 1 | **E10 补 seed 7/11**：top-3 组合（df=.40×hier=.30 / .40×.20 / .50×.20）| 无 | 6 个任务，3 卡两轮 ≈ 3.5h；没这个 R21 只能算「描述性单点」|
| 2 | **warm 精调**：地形图最优 (df=.40, hier=.30) 当 warm 起点 | 任务 1 | 看能否超过 H2 的 259.1M；同时报 weight 与 corr 两套方向 |
| 3 | **重设探针问题的问法**：做「uniform → warm 精调」 | 任务 2 经验 | R23 说明 sb1 上 uniform > P，不能再拿 P vs B0 当方向证据 |
| 4 | **A3a 工程量评估**：查 verilog 有无层次信息 | 无 | 30 min 就能决定是「几天」还是「两周」|
| 5 | E1 三臂归因（评估密度 vs 方向迁移）| 可选 | 优先级已降：E8 显示加密评估无益 |

## 3. 必读的坑（我这次踩过，别再踩）

### 3.1 `rsk get` 会静默挂起（最坑）

- **症状**：下载 200KB 文件卡 48 分钟；`ps` 看进程还在，但没输出。
- **原因**：`rsk` 的 SSH 传输在这条链路上会挂，且没有外层超时。
- **解法**：**文件传输一律用 `scp -o ConnectTimeout=10 -o BatchMode=yes -i ~/.ssh/SUSTechCSE`**；
  `rsk exec` 一律加 `--timeout`（注意格式是 `--timeout 120s`，纯数字会报 `parse error`）。

### 3.2 同一个 config 单独调用矩阵 → 只用了 1 张卡

- **症状**：给了 `GPU_IDS='5 6 7'`，但只有 1 个任务在跑。
- **原因**：矩阵脚本在一个调用里只跑 `tasks / workers`；单 config + 单 seed 就 1 个任务。
- **解法**：**一个 GPU 一条 lane**，每 lane 一个独立矩阵调用（`GPU_IDS=<单卡>`），
  lane 之间用 `&` + `wait` 并发。见 `run_queue_20261126.sh` 的 `run_batch`。

### 3.3 失败 run 残留半成品 CSV，会污染汇总

- **症状**：`summarize_experiment.py` 报 `multiple eval_metrics.csv files for (...)`。
- **原因**：崩溃/重跑会在 `rl_logs/<bench>/` 下留两个时间戳目录，其中一个是坏的。
- **解法**：先确认哪个目录**没有** `physical_evaluations.csv`，把它移走再汇总。
  （这次 `20261124_P_superblue18_s3` 就有一份，直接导致 df=.40 曾被误判。）

### 3.4 OpenTimer flaky 崩溃（exit 134）

- `nlohmann::json parse_error` + core dumped。**与配置无关**，`RESUME=1` 重跑即可。
- 已出现过的：`20261121_dfheavy` s11、`20261122_ep10000` s7、`20261122_eval50` s7、
  `20261124_H2` s3（**这条仍挂在队列里等重跑**）。

### 3.5 `log()` 写到 stdout 会污染 `$(...)`

- **症状**：配置名里混进时间戳 → 矩阵脚本 `Config not found` → rc=2。
- **解法**：脚本里所有日志一律 `echo ... >&2`；stdout 只留返回值。

### 3.6 别在脚本运行中覆盖它

bash 按字节偏移继续读文件，运行中改写会读到错位。
**做法**：上传成 `xxx.sh.fixed`，等旧实例结束后再替换。

### 3.7 幻灯片/文档里的数字不许手写

一律从 `script/export_fig_numbers.py` 导出的 `chart_data/fig_numbers.json` 取。
这条已经救过一次：`df=.40` 的 266.05M 是**坏数据**，真值是 259.50M。

---

## 4. 语义陷阱（最容易讲错的地方）

| 说法 | 正确表述 |
|---|---|
| 「df=.50 warm 那组训练时 df=0.50」 | ❌ 那是**起点**。实测终点 0.417 / 0.542 / **0.260**（.33/.40/.50），排序还反了 |
| 「df 权重越高越差」 | ❌ 不成立。那组根本没在高 df 下训练够久；真正现象是**高起点把 corr(df) 从 +0.64 压到 +0.16** |
| 「自适应学到了好权重」 | ⚠️ weight 里混着起点先验（hier 被高估 +0.099）；要报告**两套**：`weight` 与 `corr` 派生 |
| 「uniform 无方向所以很弱」 | ❌ 恰恰相反：uniform 自己漂到 df=0.493，best 264.6M（−2.91%） |
| 「评估越密越好」 | ❌ eval=50（60 次）比 eval=100（30 次）差，且墙钟翻倍 |

---

## 5. 当前文档地图

| 想做什么 | 看哪里 |
|---|---|
| 状态 / 机制 / 坑 / 硬规则 | **`AGENTS.md`**（接手先读）|
| 要跑什么、优先级 | `research/QUEUE.md`（组会结论 + E1~E10）|
| 已跑完的结论 + 证据编号 | `research/LEDGER.md`（R1~R20 + 修正警示）|
| 机制缺陷 D1–D6、待验证假设 | `.local/papers/notes/IDEA_LIBRARY.md` §10 |
| 组会材料 / 图 | `group_meeting_2026-11-26/` |
| 原始数据 | `experiment_records/`（27 个目录）|

---

## 6. 一句话总结现状

> 「mask 权重该不该手工固定」这个问题现在有两半答案：
> **方向确实有效**（frozen 网格里 df=.40–.50 × hier=.20–.30 是一条 −3% 级的脊，H2 正落在上面），
> **但大部分增益只是「别让 reg 主导」** —— sb1 上 uniform（无方向）比探针 warm-start 还好 −3.38%，
> sb18 上 uniform 也有 −2.91%。
> 同时**省评估不成立**：14 次/8 次评估都比固定 15 次差，评估太稀还会产生非法布局。
> 所以下一步不是"再省一点"，而是：把脊上的最优点拿去做 warm 精调，并用「uniform → warm」
> 来验证方向到底还剩多少净增益。
