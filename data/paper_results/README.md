# 公开论文结果数据库

这里放**能从论文表格逐格核对**的公开结果：一格一个值，带单位、表号、抽取工具与复核方式。
它和 `.local/PlaceRank/data/` 里的内部实验数据**完全分开**：

| | 本目录（公开） | `.local/PlaceRank/data/`（私有） |
|---|---|---|
| 内容 | 论文正式发表的表格数字 | 我们自己的 run、逐 seed、注释 |
| 可发布 | ✅ 可随论文/仓库公开 | ❌ 只在本地 |
| 粒度 | 方法 × 设计 × 指标 | 臂 × seed |
| 数字来源 | PDF 表格 + 人工复核 | `per_seed_metrics.csv` |

## 文件

```
data/paper_results/
├── README.md              # 本文件
├── schema.json            # 合并后文件的 JSON Schema
├── units.json             # ★ 单位归一化表（value_norm = value × factor）
├── paper_results.json     # ★ 唯一发布文件（由 script/collect_paper_results.py 生成）
└── sources/
    ├── explace2026.json   # 每篇论文一个文件：methods / metrics / benchmarks / results / ranks
    ├── flowplace2026.json
    └── ppaplace2026.json
```

生成与校验：

```bash
python script/collect_paper_results.py --summary   # 校验 + 打印收录情况
python script/collect_paper_results.py             # 校验 + 写 paper_results.json
python script/collect_paper_results.py --check     # 只校验（CI 用）
```

## 一条结果长什么样

```json
{"paper": "explace2026", "table": "Table 2", "method": "EXPlace",
 "benchmark": "superblue18", "metric": "rWL", "value": 55.8, "unit": "m",
 "value_norm": 55.8, "unit_norm": "m"}
```

- `metric` 是**论文里的指标名**，不是我们的 `GP-HPWL`。`rWL` 是 post-route 线长（m），
  `GP-HPWL` 是全局布局 HPWL（原始 fp），**两者不可混排比较**。
- `unit` 必须显式写出；合并时会用 `units.json` 算 `value_norm`（规范单位），
  算不出来就拒绝。例：`1e3 ps → ns`、`1e4 ns / 1e5 ns / 1e5 ps → ns`、`1e6 um → m`。
  交叉核对：DREAMPlace 的 sb1 WNS 在 EXPlace 是 `-111`、FlowPlace 是 `-110.98`；
  sb18 TNS `-1.78e4 ns` vs `-1.8e4 ns`。
- `methods[].idea` 是一句“怎么做布局”的核实过的描述（带 `idea_source`）；
  `paper.baseline_method` 声明文献臂的 Δ% 参照（默认 DREAMPlace）。
- `ranks` 记录论文报告的 average rank（方法 × 指标），便于复现“平均排名最好”的说法。

## 新增一篇论文

1. 在 `sources/<id>.json` 里按结构写：

   ```json
   {
     "paper": {"id": "...", "title": "...", "venue": "...", "year": 2026,
               "citation": "...", "url": "...", "baseline_method": "DREAMPlace"},
     "extraction": {"tool": "pdftotext -table (xpdf 4.06)", "table": "Table 2",
                    "page": 8, "date": "2026-12-10",
                    "verified": "抽 3 个格子与 PDF 对照：..."},
     "methods": [{"name": "EXPlace", "idea": "专家 mask + step 奖励的 RL，再 DPO 微调",
                  "idea_source": "原文 §3/§4"}],
     "metrics": [{"id": "rWL", "label": "routed wirelength", "unit": "m", "direction": "min"}],
     "benchmarks": [{"id": "superblue18", "family": "ICCAD 2015", "label": "superblue18"}],
     "results": [{"method": "EXPlace", "benchmark": "superblue18",
                  "metric": "rWL", "value": 55.8, "unit": "m"}],
     "ranks": [{"method": "EXPlace", "metric": "rWL", "value": 1.38}]
   }
   ```

2. 跑 `python script/collect_paper_results.py --summary`。重复格、未声明的指标/设计、
   非数字值都会被拒绝。
3. 复核要求：至少抽 10%（且 ≥3 格）与 PDF 原文对照，把抽到的格子写进 `extraction.verified`。

## 收录纪律

1. **只收表格里印出来的数**：正文叙述里的“改善 3.41%”不是原始值，不进库。
2. **不改单位、不做换算**：论文写 `1e3 ps` 就记 `unit: "1e3 ps"`；
   换算只发生在合并阶段（`units.json` → `value_norm`），原始值永远保留。
3. **不确定的格留空**（`sources` 里不写），不要猜。
4. **思路必须有出处**：`idea_source` 指到原文段落；核实不了就写 `idea: null`。
5. **标注表号与页码**；一处数字对应一个出处。
6. **不放进内部 run 的数字**——那些在 `.local/PlaceRank/data/`，页面上有「归档/账本」徽章。

## 引用

引用时请引原文（`papers[].citation`），不要引本仓库。
`paper_results.json` 的 `statistics`/`generated_at` 只是抽取时间，不代表论文版本。
