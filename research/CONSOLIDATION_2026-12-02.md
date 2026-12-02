# 仓库三端合并与结构整理（2026-12-02）

> 本文记录：**合并前三端到底差在哪**、**冲突怎么判的**、**已做了什么**、**哪些文件不该进 GitHub**、
> **下一轮把仓库搬到项目根目录的具体步骤**。
> 相关文档：`AGENTS.md`（项目状态）、`LOCAL_REMOTE_MAP.md`（路径，2026-10-22 版，已过期）、
> `NEXT_AGENT.md`（交接）。

---

## 0. 一句话结论

- **"本地比远端领先"只对 3 个文件成立**（`TODO.md`、`src/main.py`、以及本地未跟踪的新 script/config）。
  其余 21 个"本地有改动"的文件，**本地反而是旧的**（OpenROAD-flow 设计配置、`src/agent.py`、
  `README.md`、`EXPERIMENT_ARCHIVE.md`、`.gitignore`）。
- 真正的分叉不在"谁的代码新"，而在**三端各自有一批未提交的东西**：
  本地 102 条未跟踪、云端 30 条未提交（含 `src/main.py` 的 surrogate 补丁与重新生成的实验档案）。
- 已合并为两个提交推到 GitHub：`208a68d`（内容合并）+ `47ace97`（停止跟踪 hcg/vcg、忽略队列 pid）。
  云端已 fast-forward 到 `47ace97`，`git status` 干净。
- 顺带清掉 **50MB 生成文件**（`hcg.lp`/`vcg.lp`）的跟踪，并给 `.local/` 加了 ignore（为根目录迁移铺路）。
- 第二轮（同一晚）：**`OpenROAD-flow/` 整棵 264MB 不再跟踪**（13 个 overlay 文件进 `patches/`，
  固定版本进 `vendor/openroad-flow` 分支）→ 仓库 267MB → **3.2MB / 501 文件**；
  `.local` 去重（5 份同名文档 + `research/` + 组会材料归档）；`.local/EXPlace` 1.2G → 28M。
- 第三轮：**仓库已搬到项目根目录**，`.server` 与 `.local/EXPlace` 退役，本地/云端/GitHub 同一棵树。

---

## 1. 合并前的三端状态

| | 位置 | 版本 | 未提交内容 |
|---|---|---|---|
| GitHub | `dark-but-spark/EXPlace` `cjy-test` | `c26ccf3`（比 `1e175b4` 多 **47 个提交**） | — |
| 云端 | `cjy_cxsj@172.18.36.140:/data0/cjy_cxsj/EXPlace-test/EXPlace`（137G） | `c26ccf3` | **13 个已跟踪文件被改 + 10 个未跟踪路径** |
| 本地 | `D:\project\PSS-MLOHI\EXPlace\.server`（266M，git worktree） | **detached 在 `1e175b4`**（落后 47 个提交） | **9 个已跟踪文件被改 + 102 条未跟踪**（展开 253 个文件） |

> 结构性根因：`.server` 是 `.local/EXPlace` 这个 git 仓库的一个 **detached worktree**，
> 而 `.local/EXPlace` 本身 checkout 在上游 `main@d5d534a`。也就是说
> **"工作分支 `cjy-test` 的代码"在本地从来没有真正的 checkout**，`.server` 一直停在 10-22 的快照上，
> 之后所有本地改动都堆在快照之上 → 看起来"本地很新"，实际 `git status` 全是未跟踪。

### 本地 vs GitHub（`c26ccf3`）逐文件结论

979 个候选文件中：**940 个完全相同 / 27 个本地独有 / 24 个内容不同**。

| 类别 | 文件 | 判定 | 处理 |
|---|---|---|---|
| 本地确实更新 | `TODO.md`（14445B vs 10966B） | **取本地** | 已提交 |
| 本地确实更新 | `src/main.py`（46249B，含 surrogate 触发补丁） | **取本地 = 取云端**（两端字节相同） | 已提交 |
| 本地独有、新工作 | 3 个 config + 8 个 script + `queue_20261202/tasks.tsv` | **取本地（= 云端未跟踪副本，字节相同）** | 已提交 |
| 本地是旧版（**不要覆盖**） | `OpenROAD-flow/**` 14 个文件、`src/agent.py`、`.gitignore`、`EXPERIMENT_ARCHIVE.md` | 保留 GitHub 版 | 丢弃本地版 |
| 本地是旧版 | `README.md`（10119B 的本地工作区说明 vs GitHub 4812B 精简版） | 保留 GitHub 版 | 丢弃本地版；迁移时重写 |
| 本地是旧版 | `experiment_records/{20261126_e3_sb1_uniform, 20261126_e8_eval_schedule, 20261127_e1b_dense_early, 20261128_opening_strategies}` | 云端已由数据重新生成（取云端） | 丢弃本地版 |
| 只是 ignore 产物 | `reports/*/*.png`（14 张）、旧位置 `fig_numbers.json`、`surrogate_dataset.csv` 快照 | 不进 git | 移到 `.local/archive/` |

### 云端 vs GitHub：云端多出来的东西

| 文件 | 性质 | 处理 |
|---|---|---|
| `experiment_records/20261129_sb1_direction/` | **新实验档案**（GitHub 上没有） | 已提交 |
| `experiment_records/{20261126_e3_sb1_uniform,20261128_opening_strategies}/*.csv,README` | 数据重新生成后的数字 | 已提交 |
| `reports/fig_numbers/fig_numbers.json` + `group_meeting_2026-12-03/fig1–5.svg` | 由数据重生成的图/数字 | 已提交 |
| `src/main.py`（40 行） | surrogate 触发评估（`evaluation_trigger.surrogate`） | 已提交 |
| `script/run_queue_20261129r.sh` | 唯一只在云端的新脚本 | 已提交 |
| `queue_20261202/*.{log,pid,gpu}` | 队列运行期簿记 | **不进 git**（已加 ignore） |
| `src/adaptive_reward.py`、`src/timing_isolate.py`（仓库根 `src/` 下） | **陈旧重复副本**（11-28 / 11-30 12:22，真正的在 `src/experiments/`、`src/utils/`，11-30~12-01 更新；没有任何代码 import 它们） | 已移到 `_pre_sync_20261202/stale_src/`，**未提交** |

---

## 2. 已执行的操作（可回滚）

### 2.1 提交（GitHub `cjy-test`）

| 提交 | 内容 |
|---|---|
| `208a68d` | 合并三端：`src/main.py` surrogate 触发、`TODO.md`、3 config、8 script、`queue_20261202/tasks.tsv`、`experiment_records` 3 组、`reports` 图与 `fig_numbers.json`；`.gitignore` 加 `.local/`（31 个文件 +2037/−835） |
| `47ace97` | `git rm --cached hcg.lp vcg.lp`（25MB/26MB 生成文件，跑实验就改一次）+ ignore `queue_*/*.pid`、`queue_*/*.gpu` |

验证：改动/新增的 Python 文件 `py_compile` 通过，新增 shell 脚本 `bash -n` 通过；
云端 `/usr/bin/python3` 没装 pytest，所以单测只能在有环境的机器上跑（不影响今天的合并）。

### 2.2 云端（`/data0/cjy_cxsj/EXPlace-test/EXPlace`）

- 备份目录：`/data0/cjy_cxsj/EXPlace-test/_pre_sync_20261202/`
  - `tracked_dirty.tar.gz`（云端 13 个改动文件的原始版本）
  - `untracked_new_work.tar.gz`（云端全部未跟踪新工作）
  - `stale_src/`（两个陈旧 `src/*.py` 副本）
  - `hcg.lp`、`vcg.lp`（停止跟踪前的当前版本）
- 备份之后才 `git checkout --` 丢弃本地改动、`rm` 掉将被提交覆盖的未跟踪文件，然后 `git pull --ff-only`。
- 结果：`HEAD = 47ace97`，`git status --porcelain` 为空；`hcg.lp`/`vcg.lp` 仍在盘上（已 ignore）。
- **同步时没有正在训练的任务**：`queue_20261202` 的 8 个 `queue_runner_20261202.sh` 都在等 GPU 预算
  （`sleep 60` 轮询，日志停在 `START`），所以覆盖文本文件没有影响任何在跑的训练。
  ⚠️ 但这 8 个 runner 仍然是**从云端工作区**启动的，它们后续会重新写脏 `experiment_records/`
  （归档脚本产出）——见 §5 的规约。

### 2.3 本地

- 移到 `.local/archive/`：
  - `reports_2026-11-27/`（10 张 PNG + 旧位置 `fig_numbers.json`）
  - `experiment_records_snapshots/surrogate_dataset_20261119.csv`（与 `surrogate_data/` 重复）
  - `incoming_20261202/`（本轮从云端取回的 tar/patch，含 `cloud_dirty.patch`，可复现云端改动）
- 删掉了临时 worktree `.local/consolidate`（内容已在 GitHub；分支 `consolidate-20261202` 已删）。
- `.server` **保持原样未动**（仍 detached 在 `1e175b4`），它的独有内容已经全部进 GitHub 或 archve；
  下一步迁移时才会退役。

---

## 3. 现在三端是否一致

| 检查 | 结果 |
|---|---|
| GitHub `cjy-test` HEAD | `47ace97` |
| 云端 HEAD / 工作区 | `47ace97` / 干净（仅 ignore 的 lp、queue 日志/pid） |
| 本地 `.server` vs GitHub | 950 个文件相同；**剩余差异全部是"本地旧"**：OpenROAD-flow 15、`agent.py`、`.gitignore`、`EXPERIMENT_ARCHIVE.md`、`README.md`、4 个 `experiment_records` README/CSV（云端重算过） |
| 本地 `.server` 独有 | 只有 `hcg.lp`/`vcg.lp`（已不该进 git）和 4 张 `reports/summary_2026-11-28/*.png`（已 ignore） |

⇒ **代码侧三端已经一致；`.server` 现在只是一个"旧镜像"，不再有独有内容。**

---

## 4. 结构迁移（2026-12-02 已完成）

迁移前的问题：**项目根目录不是仓库**——根下只有 `.gitignore` + `.local/` + `.server/`，
真正的 git 仓库藏在 `.local/EXPlace`（checkout 在上游 `main`），代码在 `.server`（detached）。

迁移后（现在的样子）：

```
D:\project\PSS-MLOHI\EXPlace\        ← 仓库根 = git clone 自 fork:cjy-test（origin）
├─ .git/  .gitignore                 ← .gitignore 已含 .local/、nul、*.bak
├─ src/ config/ script/ tests/       ← 代码
├─ experiment_records/ reports/      ← 实验档案与图
├─ research/ patches/ surrogate_data/← 文档、overlay、拟合数据
├─ *.md（AGENTS/README/NEXT_AGENT/DIRECTORY_INDEX/LOCAL_REMOTE_MAP/TODO…）
└─ .local/                           ← 只在本机：papers/ ppt_assets/ archive/
```

实际执行（0 GPU，比预计还快，clone 只有 3.2MB）：

```bash
git -C .local/EXPlace worktree remove --force .server   # 已确认无独有内容
rm -rf .local/EXPlace                                    # 上游快照，无未推送提交
git -c http.version=HTTP/1.1 clone -b cjy-test https://github.com/dark-but-spark/EXPlace.git _repo
mv _repo/.git . && mv _repo/* _repo/.gitignore . && rmdir _repo
```

- 克隆必须加 `-c http.version=HTTP/1.1`：默认 HTTP/2 会 `RPC failed ... early EOF`。
- Windows 上**没有**恢复 `OpenROAD-flow/`（126MB，只能跑 Tier-2 时用）；
  需要时 `script/setup_openroad_flow.sh restore`。
- `.local/` 保持 ignore；本地只做"读代码 + 写文档 + 看图"，**不再持有代码副本**。
- 与仓库同名的 5 份 `.local` 文档已归档（见 §7.2），仓库根是唯一真相。

---

## 5. 以后怎么同步才不会再分叉

1. **单一写入方向**：本地/云端都不直接"互拷目录"，一律 `commit → push → pull --ff-only`。
2. 云端只在需要时**从 GitHub 拉**；跑实验产生的 `long_runs/`、`rl_logs/` 永远 ignore。
3. 云端**唯一允许的提交**是实验档案（`experiment_records/<批次>/`、`reports/`），
   用窄路径提交：`git add experiment_records/<批次> reports/fig_numbers/fig_numbers.json`，
   提交前先 `git status` 确认没有 `src/`、`config/` 混进来。其余一律回本地改。
4. 本地改代码后：`git pull --rebase` → 改 → `commit` → `push`；云端 `git pull --ff-only`
   （**不要**在云端改代码，否则又一次双向分叉）。
5. 每次矩阵开跑前在云端 `git status --porcelain` 必须为空（ignore 除外）。
6. `hcg.lp`/`vcg.lp` 已不再跟踪；**别再 `git add -f`**。

---

## 6. 待决策（不影响今天的一致性）

| # | 事项 | 建议 |
|---|---|---|
| A | ~~`OpenROAD-flow/results/**/1_synth.v` 4 个文件共 **≈122MB**~~ | **已做（12-02 第二轮，见 §7）**：整棵 OpenROAD-flow 264MB 都不再跟踪 |
| B | 仓库根与 `.local/` 的 4 份同名文档 | **已做**：仓库根为权威，`.local` 副本移入 `.local/archive/docs_duplicates_20261202/` |
| C | `experiment_records/` 现在有 190+ 目录、每批 4–7 个文件 | 保留（这是论文证据），但新批次一律走 `archive_queue_*.py` 生成，别手写 |
| D | 云端 `experiment_records` 后续会被归档脚本重新写脏 | 按 §5.3 窄路径提交；或把归档直接写在云端并只在发版时提交 |

---

## 7. 第二轮（2026-12-02 晚）：OpenROAD-flow 与 `.local` 整理

### 7.1 OpenROAD-flow：从 264MB 跟踪 → 固定版本分支 + overlay

**结论：整个插件树都不该跟踪**（不只是 `results/`）。依据（实测对比 `lamda-bbo/EXPlace@d5d534a:OpenROAD-flow`）：

- 639 个文件 / **264.0MB**，其中 `results/` 12 个文件 137.8MB 是 `make` 产物；
- 除 **13 个文件（≈18KB）** 外，其余与上游 vendored 副本**逐字节相同**；
- 那 13 个就是我们的全部工作：6 个设计的 `config_EXPlace.mk` + `own_pdn.tcl`，加 `scripts/write_ref_sdc.tcl`。

已执行：

| 提交 | 内容 |
|---|---|
| `026baed` | 去掉 `OpenROAD-flow/results/`（138MB 生成的 netlist） |
| `8557df3` | 整树 `git rm --cached` + ignore `/OpenROAD-flow/`；新增 `patches/openroad-flow/`（13 个文件 + README）与 `script/setup_openroad_flow.sh` |
| `e92e65b`（新分支 **`vendor/openroad-flow`**） | `git subtree split -P OpenROAD-flow`：固定版本的 vendored 树（**已含 overlay、已剔 results**，627 文件 126MB），恢复用 `git clone -b vendor/openroad-flow` |

效果：仓库受控文件 **1125 → 501 个**，体积 **267MB → 3.2MB**。

> 为什么不用 submodule：上游把 `OpenROAD-flow/` 当**普通目录**塞在 `lamda-bbo/EXPlace` 里，没有独立
> 仓库可指；自己 fork 一个再挂 submodule，会把我们那 13 个改动变成"子模块内有未提交改动"——正是要消灭的漂移。
> 分支方案同样钉住版本，但机器上不需要任何额外状态（详见 `patches/openroad-flow/README.md`）。

日常三条命令：`script/setup_openroad_flow.sh status|restore|check`（`check` 校验 13 个 overlay 文件有没有漂移）。

**云端已对齐并校验**：`git archive 47ace97 OpenROAD-flow` 先备份成
`_pre_sync_20261202/OpenROAD_flow_tracked.tar.gz`，pull 后原位恢复；
`OpenROAD-flow/` 仍是 **2.7G / 886 文件**（构建产物本来就不在 git 里，一个没少），
`setup_openroad_flow.sh check` → `overlay OK: 13 files match`，`git status` 干净。

> 云端恢复时特意连 `results/` 一起还原：OpenROAD-flow 的 make 靠文件存在性跳过已完成阶段，
> 删掉 `1_synth.v` 会让 Tier-2 重跑 synth（每设计 30–60 分钟）。

### 7.2 文档与 `.local` 去重

| 处理 | 内容 |
|---|---|
| 推到仓库（`6278832`） | `research/LEDGER.md`（**新增 R29**：E10 冠军格点在 seed {29,31,37} 上不复现，frozen 结论反转）、`research/QUEUE.md`（20261202 批次）、`NEXT_AGENT.md` §0、`LOCAL_REMOTE_MAP.md` 过期警告、`AGENTS.md`（OpenROAD-flow 不再跟踪 + 文档地图修正） |
| 移入 `.local/archive/docs_duplicates_20261202/` | 与仓库**同名同内容**的 `AGENTS.md`、`README.md`、`DIRECTORY_INDEX.md`、`NEXT_AGENT.md`、`LOCAL_REMOTE_MAP.md`，以及整个 `research/` 副本（14 个文件，已与仓库一致） |
| 移入 `.local/archive/group_meetings/` | `2026-11-19`（172 文件，pptx v9 + 图表脚本）、`2026-11-26`（15 文件，pptx + PROGRESS）、`2026-12-03_pre_refresh`（13 文件：12-01 刷新前的旧渲染，与 `reports/group_meeting_2026-12-03/` 不同） |
| 移入 `.local/archive/unrelated_repo_difftest/` | `.local/repo/difftest`（Verilog CPU difftest，与本项目无关） |
| 删除 | `.local/nul`（Windows `> nul` 误产生的文件） |

`.local/` 现在只剩：`papers/`、`ppt_assets/`、`archive/`、`EXPlace/`、`HANDOVER_2026-11-04.md`、
`README.md`（新写的索引）；本文已移入仓库 `research/CONSOLIDATION_2026-12-02.md`。

### 7.3 `.local/EXPlace`（上游快照）瘦身

`1.2G → 28M`：删掉 `DREAMPlace/`（862MB，untracked 的 Windows 无用环境副本）与
`OpenROAD-flow/`（273MB，tracked，可用 `git checkout` 恢复）。`src/ config/ script/` 与 `.git` 保留。

它现在只承担两件事：上游 `main@d5d534a` 的只读参考、以及 `.server` 旧 worktree 的 git 宿主。
**根目录迁移那一轮可以直接 `rm -rf .local/EXPlace`**（历史已在 GitHub，`.server` 同时退役）。
