# Research 层：实验的项目管理结构

> 目的：把「想法 → 待跑 → 跑完 → 结论」的生命周期分层，避免把所有东西塞进 TODO 或思路库。
> 建立：2026-11-24

## 分层与职责

| 目录/文件 | 装什么 | 判据（什么时候写进来） | 变化频率 |
|---|---|---|---|
| `.local/papers/notes/IDEA_LIBRARY.md` | 未验证的猜想、论文启发、组合创新点 | 「有想法但还没证据」 | 低 |
| `research/QUEUE.md` | 已设计、等着跑的实验 + 可直接粘贴的命令 | 「设计想清楚了，只差 GPU」 | 中（每天） |
| `research/DESIGNS/*.md` | 单个实验族的完整设计：假设、臂、配置、判读标准、风险 | 「要做一组有对照的实验」 | 低 |
| `research/LEDGER.md` | 每个已跑 run 一行：ID、假设、配置、状态、结果、结论 | 「有结果了」 | 高 |
| `.server/TODO.md` | 要改代码的事：bug、开关、迁移、健壮性 | 「需要写代码，且有 done 条件」 | 低 |
| `.server/experiment_records/<date>_<name>/` | 冷归档原始证据：CSV、plan、run_metadata | 「这批结果要长期保留」 | 只增 |

## 为什么这样分

- **TODO 不是实验队列**：TODO 的条目是「可完成」的（改完就勾掉）。实验是「假设→证据→可能被推翻→重跑」，永远清不完。混在一起会让 TODO 失去「剩余工作量」的含义。
- **思路库不装结论**：思路库回答「还能想到什么」；结论回答「已经证明什么」。混在一起就分不清哪些数字可信。
- **队列和账本必须分开**：队列是「将来的事」，会被删除/改期；账本是「已经发生的事」，不可改（只追加更正说明）。

## 状态机

一个实验从想法到结论的流转：

```
IDEA_LIBRARY (猜想)
      ↓ 设计成对照组
DESIGNS/<name>.md (设计)  →  QUEUE.md (排期)
      ↓ 启动
QUEUE.md 标记 RUNNING（写 RUN_ROOT + tmux 名）
      ↓ 跑完
LEDGER.md 追加一行（结果 + 结论）  →  experiment_records/ (冷归档证据)
      ↓ 结论稳定
IDEA_LIBRARY 更新「锚点」；若需改代码 → TODO
```

## 命名约定

- 实验族 ID：`<主题>_<变体>`，如 `probe_warmstart`、`heavy_direction`。
- run ID：`<YYYYMMDD>_<批次名>`，与云端 `long_runs/<同名>` 一致。
- 配置：`config/<实验族>_<变体>.yaml`，如 `adaptive_global_probe500.yaml`。

## 组会结论（2026-11-26）

| 项 | 结论 |
|---|---|
| A1（SE 通道注意力） | **不做** |
| A3（df 掩码细分） | 要做，先评估 A3a（抽标准单元 cluster）工程量 |
| heavy 方向策略 | 要完善 → 先冻结定方向、再 warm 精调 |
| 新增方向 | **适应性评估周期**（E8） |

完整优先级与命令骨架见 [`QUEUE.md`](QUEUE.md)。

## 实验记录索引（`.server/experiment_records/`）

| 目录 | 内容 | 对应 LEDGER |
|---|---|---|
| `20261119_rank_penalty_e200` | rank penalty + 四臂 4×3 矩阵（sb18） | R1 |
| `20261121_superblue1_repro` | 跨 benchmark 复现（sb1） | R2 |
| `20261121_dfheavy` | df-heavy 冻结（sb18） | R3 |
| `20261122_dfheavy_superblue1` | df-heavy 出样本验证（sb1） | R4 |
| `20261122_seeds172329` | 补 seed 17/23/29 | R5 |
| `20261122_superblue3` | 跨 benchmark（sb3） | R6 |
| `20261122_ep10000` | 长训练 10000 轮 | R7 |
| `20261122_eval50` / `_eval100` | 评估频率消融 | R8 / R9 |
| `20261122_warmstart` | warm-start ABCD（B/D 臂） | R11 / R12 |
| `20261123_dfscan_040` / `_050` | df 初始权重扫描 | R13 / R14 |
| `20261123_ep15000` | 长训练 15000 轮（收敛） | R15 |

| `20261124_probe_sb18` / `_probe_rest` | 探针（500 轮 ev50）8 个任务 | R16 |
| `20261124_P_superblue18_s*` | P 臂（探针 warm-start）sb18 × 3 | R19 |
| `20261124_B0_sb18` | B0（3500 轮，无探针）| R18 |
| `20261124_B0u_sb18` | uniform 起点（真·无方向）| R20 |
| `20261124_H1_hierheavy_adapt` | H1 hier-heavy | R17 |
| `20261124_H2_dfhierheavy_adapt` | H2 df+hier | R17 |

> 早前批次的归档（`20260920_*`、`20260924_*`、`202610_*`、`20261020_*`、`cuda12_*`、
> `20261108_*`、`20261116_*`、`20261117_*`、`20261118_*`）属于其他工作线（优化、合法化、
> Tier-2 标签、spread 采样等），未纳入本账本的 R 编号。

## 现用入口

- 待跑队列 → [`QUEUE.md`](QUEUE.md)
- 实验总账 → [`LEDGER.md`](LEDGER.md)
- 实验设计 → [`DESIGNS/`](DESIGNS/)
- 思路库 → [`../papers/notes/IDEA_LIBRARY.md`](../papers/notes/IDEA_LIBRARY.md)
- 工程任务 → [`../.server/TODO.md`](../.server/TODO.md)
