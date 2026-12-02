# 本地 / 云端 / GitHub 工作区对照表

> ⚠️ **2026-12-02 起部分内容过期**：三端已经合并过一次（GitHub `cjy-test` = `47ace97`，
> 云端已同步，`.server` 只剩"旧镜像"作用），且仓库即将搬到项目根目录。
> **先读 `REPO_CONSOLIDATION_2026-12-02.md`**，本文只作历史参考。

> 目标：分清"哪里是权威代码、哪里是最新结果、哪些东西不要来回同步"。
> 更新时间：2026-10-22（GitHub 仓库已建立）

## 一句话结论

| | 位置 | 定位 |
|---|---|---|
| GitHub | `https://github.com/dark-but-spark/EXPlace`（`cjy-test`） | **代码/配置/文档的权威版本**（公开） |
| 云端 | `cjy_cxsj@172.18.36.140:/data0/cjy_cxsj/EXPlace-test/EXPlace` | **执行环境与结果仓库**：跑实验、存最新结果（约 55G） |
| 本地 | `D:\project\PSS-MLOHI\EXPlace` | 阅读/设计/笔记 + 上游代码快照（Windows，轻量） |

- 代码改动走 GitHub；实验只能在云端跑；本地只看代码/写笔记。
- 最新结果只在云端，**不要整目录拉回本地**；只按需取 `eval_metrics.csv`、日志、图片。
- 本地 `EXPlace/` 仍指向旧的上游快照 `main@d5d534a`，不是当前工作分支 `cjy-test`，不能拿来覆盖云端。

## 0. GitHub 代码仓

- 仓库：`https://github.com/dark-but-spark/EXPlace`（Public，默认分支 `cjy-test`）
- 当前 HEAD：`1e175b4` — "Archive optimization and reward experiment results"（2026-10-22）
- 已入库：`src/`、`config/`、`script/`、`tests/`、`patches/`、`cuda12_compat/`、`experiment_records/`、全部项目文档
- `.gitignore` 已排除：`rl_logs/`、`long_runs/`、`optimization_runs/`、`results/`、`comparison_runs/`、`benchmarks/`、`DREAMPlace*/`、`preprocessed_data/`、`*.log`
- 注意：`hcg.lp` / `vcg.lp` 虽然写进了 `.gitignore`，但**在加规则前已被跟踪**，所以仍随仓库发布（每个 25MB 左右），跑实验后会显示为已修改。

云端仓库已改成指向该 GitHub（`origin`），工作区目前只剩 `hcg.lp`、`vcg.lp` 两处生成文件改动。

## 1. 云端目录（执行 + 结果）

根目录：`/data0/cjy_cxsj/EXPlace-test/EXPlace`（外层 `EXPlace-test/` 只是 wrapper，命令必须在 `EXPlace/` 下执行）

| 路径 | 大小 | 作用 | 是否同步到本地 |
|---|---|---|---|
| `src/` | 676K | 训练/环境/模型代码（已提交到 GitHub） | 从 GitHub 取，不要从云端反向同步 |
| `script/` | 140K | 启动、矩阵实验、分析脚本 | 按需 |
| `config/` | 52K | 配置（含新增 `adaptive_*`/`compare_*`/`optimization_*`） | 按需 |
| `tests/` | 168K | 单元测试 | 按需 |
| `long_runs/` | 37G | **最新实验矩阵结果** | ✗ 只取小文件 |
| `optimization_runs/` | 7.4G | 优化实验历史结果 | ✗ |
| `rl_logs/` | 234M | 常规训练日志 | ✗ 只取 CSV/图片 |
| `results/` | 252K | 早期结果 | 可整取 |
| `comparison_runs/` | 188M | 对比实验 | ✗ |
| `experiment_records/` | 36K | 实验索引/元数据 | 可整取 |
| `benchmarks/` | 2.8G | 基准数据（可重建） | ✗ |
| `preprocessed_data/` | 6.9M | 预处理数据 | ✗ |
| `DREAMPlace/` | 1.2G | 已编译环境 | ✗ |
| `DREAMPlace-cuda12-src/` | 303M | CUDA12 源码副本 | ✗ |
| `OpenROAD-flow/` | 254M | OpenROAD 流程 | ✗ |
| `cuda12_compat/`、`cuda12_runs/` | 12K/728K | CUDA12 迁移补丁与试跑 | 按需 |
| `patches/` | 20K | DREAMPlace 补丁 | 建议取 |
| `hcg.lp` / `vcg.lp` | 25M/26M | 生成的布局文件（虽被 ignore 但仍被跟踪） | ✗ |
| `*.md`（README/TODO/OPTIMIZATION_LOG/EXPERIMENT_ARCHIVE…） | 小 | 实验记录与决策 | 建议取 |

## 2. 本地目录

| 路径 | 作用 | 说明 |
|---|---|---|
| `README.md` | 项目总览（本轮重写） | 本地文档 |
| `PROJECT_SUMMARY.md`、`QUICK_START.md`、`AGENT.md` | 方案/上手/协作说明（已归档 `.local/archive/docs_2026-09/`） | 本地文档 |
| `*_Reading_Summary.md`、`EXPlace_Annotation_Plan.md` | 论文阅读与标注计划（已归档 `.local/archive/docs_2026-09/`） | 本地文档 |
| `.local/papers/` | 论文 PDF、中文导读/全文翻译、阅读笔记 | 只存本地 |
| `MCP_*.md`、`claude_mcp_config.json` | Zotero/PDF 工具链配置（已归档 `.local/archive/docs_2026-09/`） | 只存本地 |
| `EXPlace/` | 上游仓库快照 `main@d5d534a`（662 个受控文件） | **只读参考**，不要往云端覆盖 |
| `EXPlace/src` | 上游原始代码 | 云端已大幅修改，本地是旧版 |
| `EXPlace/DREAMPlace`(862M)、`EXPlace/OpenROAD-flow`(273M) | 上游附带环境副本 | 本地实验用不到，可删 |

## 3. 最新结果在哪

最近的正式矩阵：`long_runs/legalization_matrix_20261020_100329/`

```
fixed_global/ 或 fixed_step/
  superblue1|4|10/
    seed_3|7|11/
      command.sh          # 当时实际命令
      stdout.log          # 训练/评估日志
      SUCCESS 或 RUNNING
      output/rl_logs/<design>/<timestamp>/
        eval_metrics.csv            # 主指标
        physical_evaluations.csv    # 物理评估(PPA)
        runtime.csv
        resolved_config.yaml        # 解析后的完整配置
        model/          # *.pt, 每个约 49MB
        placement/      # *.def, 每个 56–131MB
        visualization/  # png/jpg, 几百 KB
```

- 截至 2026-10-20 15:09，`superblue10` 的两个 `seed_7` 仍是 `RUNNING`（`fixed_global` 与 `fixed_step` 各一个），后续需要确认是否已完成。
- 只想看结论时，只取 `eval_metrics.csv` + `physical_evaluations.csv` + `resolved_config.yaml`。

## 4. 常用命令（rsk）

```powershell
# 列目录 / 看单个文件
rsk ls   172.18.36.140 /data0/cjy_cxsj/EXPlace-test/EXPlace/long_runs
rsk read 172.18.36.140 /data0/cjy_cxsj/EXPlace-test/EXPlace/long_runs/legalization_matrix_20261020_100329/fixed_global/superblue1/seed_3/output/rl_logs/superblue1/20261020_100337/eval_metrics.csv

# 单条命令（务必用绝对路径）
rsk exec 172.18.36.140 -- git -C /data0/cjy_cxsj/EXPlace-test/EXPlace status --short --branch
rsk exec 172.18.36.140 -- du -sh /data0/cjy_cxsj/EXPlace-test/EXPlace/long_runs

# 只下载小结果（不要拉 model/placement）
rsk get 172.18.36.140 /data0/cjy_cxsj/EXPlace-test/EXPlace/experiment_records .\remote_records --recursive

# 只上传代码/配置（先确认本地不是旧版！）
rsk sync 172.18.36.140 .\EXPlace\src /data0/cjy_cxsj/EXPlace-test/EXPlace/src --exclude __pycache__ --dry-run
```

**rsk exec 的坑**：远端不会保留 `cd`，`;`、`&&`、多行脚本会被拆开执行。一次调用只给一条命令，全部用绝对路径；复杂逻辑先 `rsk write` 成远端脚本再执行。

## 5. 现状风险

1. 云端工作区只剩 `hcg.lp`、`vcg.lp` 的改动（跑实验自动重写）。不要提交这两个生成文件；需要的话在云端执行一次 `git rm --cached hcg.lp vcg.lp` 再提交，可阻止后续继续入库。
2. 本地 `EXPlace/` 仍是上游 `main`，不要 `rsk sync` 覆盖云端；要改代码请基于 GitHub 的 `cjy-test`。
3. 仓库是 **Public**：确认 `benchmarks/`、实验日志、配置里没有不宜公开的数据、绝对路径或凭据。
4. `long_runs/` 等大结果只在云端磁盘，GitHub 不做备份；重要结论应写进 `EXPERIMENT_ARCHIVE.md` / `experiment_records/`。

## 6. 推荐的协作流（GitHub 为中心）

本地 `EXPlace/` 已配置 `fork` remote 并完成 fetch：`main` 落后 `fork/cjy-test` **28 个提交**，共 88 个文件有差异（其中 `src/config/script/tests` 42 个）。

```powershell
# 本地：切到工作分支（会覆盖本地 EXPlace/src）
git -C EXPlace checkout -b cjy-test fork/cjy-test

# 日常：本地改 -> push；云端 pull 后再跑
git -C EXPlace push fork cjy-test
rsk exec 172.18.36.140 -- git -C /data0/cjy_cxsj/EXPlace-test/EXPlace pull --ff-only
```

注意：切到 `cjy-test` 会用仓库版本覆盖本地 `EXPlace/src`，并拉下 25MB 级的 `hcg.lp`/`vcg.lp`；`DREAMPlace/`、`OpenROAD-flow/` 未被跟踪，不受影响。切之前如果只是想看 diff，直接用 `git -C EXPlace diff main...fork/cjy-test -- src config script tests`。

**临时调试**仍可用 `rsk read` / `rsk write` 直接改云端，但改完要 commit + push，否则下一次 `pull` 会冲突；结果只按文件 `rsk get` 取。
