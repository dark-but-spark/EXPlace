# 本地 / 云端 / GitHub：路径与同步规约

> 重写于 2026-12-02（旧版写于 2026-10-22，描述的是"根目录不是仓库、代码在 `.server/`"的旧结构）。
> 历史与合并过程：`research/CONSOLIDATION_2026-12-02.md`。

## 一句话

**三端是同一棵树、同一个分支**，同步只有一条方向：本地改 → push → 云端 pull。

| | 位置 | 定位 |
|---|---|---|
| GitHub | `https://github.com/dark-but-spark/EXPlace` 分支 `cjy-test`（默认分支） | **唯一权威**：代码 / 配置 / 脚本 / 实验档案 / 文档 |
| 云端 | `cjy_cxsj@172.18.36.140:/data0/cjy_cxsj/EXPlace-test/EXPlace`（~137G） | **执行环境 + 结果仓库**：跑实验、存 `long_runs/`；从 GitHub `pull --ff-only` |
| 本地 | `D:\project\PSS-MLOHI\EXPlace`（仓库根，107MB 含 `.local/`） | 读代码 / 写文档 / 画图；**不跑实验** |

- `origin` = 自己的 fork（可 push）；建议再加 `upstream` = `lamda-bbo/EXPlace`（只 fetch，看上游 `main`）。
- `.local/`（130MB）只在本机：`papers/`、`ppt_assets/`、`archive/`。已 ignore，永不推送。

## 云端目录：哪些入库、哪些只在云端

| 路径 | 大小 | 入库？ | 说明 |
|---|---|---|---|
| `src/` `config/` `script/` `tests/` `patches/` | 小 | ✅ | 代码与配置，从 GitHub 取 |
| `experiment_records/` | 19M | ✅ | 每组实验的 README + CSV（唯一允许在云端提交的东西） |
| `reports/` | 5.4M | ✅ | 图（SVG）与 `fig_numbers.json` |
| `research/` `*.md` | 小 | ✅ | 队列 / 账本 / 设计 / 交接 |
| `long_runs/` | **115G** | ❌ | 最新矩阵结果；只按需取小文件 |
| `optimization_runs/` `comparison_runs/` `rl_logs/` `results/` `cuda12_runs/` | 7.4G / 188M / 234M / 252K / 728M | ❌ | 历史与常规日志 |
| `benchmarks/` `preprocessed_data/` | 2.8G / 6.9M | ❌ | 可重建的基准与预处理数据 |
| `DREAMPlace/` `DREAMPlace-cuda12-src/` | 1.9G / 303M | ❌ | 编译环境 |
| `OpenROAD-flow/` | 2.7G（其中受控 264M） | ❌ **整树不入库** | 第三方插件树；13 个 overlay 在 `patches/openroad-flow/`，`script/setup_openroad_flow.sh restore` 可重建 |
| `hcg.lp` `vcg.lp` | 各 25M | ❌ | DREAMPlace 每次跑都重写 |
| `queue_*/`（日志、`*.pid`、`*.gpu`） | 小 | ❌ | 队列运行期簿记 |

## 单个 run 的结果在哪

```
long_runs/<RUN_ROOT>/<variant>/<design>/seed_<n>/output/rl_logs/<design>/<timestamp>/
  eval_metrics.csv            # 主指标（周期评估）
  physical_evaluations.csv    # 物理评估（PPA）；看 valid / failure_reason
  runtime.csv
  resolved_config.yaml        # 解析后的完整配置（复现用）
  model/                      # *.pt 每约 49MB      ← 不要拉
  placement/                  # *.def 每 56–131MB   ← 不要拉
```

只取结论时拉 `eval_metrics.csv` + `physical_evaluations.csv` + `resolved_config.yaml` 三件。

## 常用命令

```bash
# ---- 本地 → GitHub ----
git add -A && git commit -m "..." && git push origin cjy-test

# ---- 云端：只拉，不改代码 ----
ssh cjy_cxsj@172.18.36.140
cd /data0/cjy_cxsj/EXPlace-test/EXPlace && git pull --ff-only

# ---- 取结果（scp；rsk get 会静默挂起，不要用）----
scp -o ConnectTimeout=10 cjy_cxsj@172.18.36.140:\
  /data0/cjy_cxsj/EXPlace-test/EXPlace/long_runs/<run>/.../physical_evaluations.csv .
```

GPU 预算（硬规则）：同时最多 3 张卡，**禁止 `GPU_IDS=auto`**；起任务前 `bash script/gpu_budget_guard.sh 3`。

## 规约（避免再次分叉）

1. **代码只在一个地方改**：本地改 → push → 云端 pull。云端不写代码、不 `commit src/`。
2. 云端唯一允许的提交是实验档案，窄路径 `git add experiment_records/<批次> reports/`。
3. 开跑前云端的 `git status --porcelain` 必须为空（ignore 的除外）。
4. 不从云端整目录拷回本地；`.local/archive/incoming_*/` 里保留一次性取回的证据即可。
5. `hcg.lp` / `vcg.lp` / `OpenROAD-flow/` 不再跟踪，别 `git add -f`。
6. 本地文档只有一份（仓库根）；`.local/` 里不放 `AGENTS.md` 之类的副本。
