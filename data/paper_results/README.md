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
├── paper_results.json     # ★ 唯一发布文件（由 script/collect_paper_results.py 生成）
└── sources/
    ├── explace2026.json   # 每篇论文一个文件：metrics / benchmarks / results / ranks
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
 "benchmark": "superblue18", "metric": "rWL", "value": 55.8, "unit": "m"}
```

- `metric` 是**论文里的指标名**，不是我们的 `GP-HPWL`。`rWL` 是 post-route 线长（m），
  `GP-HPWL` 是全局布局 HPWL（原始 fp），**两者不可混排比较**。
- `unit` 必须显式写出，因为同名指标单位可能不同（例如 WNS 在 EXPlace 是 `ns`，
  在 PPAPlace 是 `1e3 ps`）。
- `ranks` 记录论文报告的 average rank（方法 × 指标），便于复现“平均排名最好”的说法。

## 新增一篇论文

1. 在 `sources/<id>.json` 里按结构写：

   ```json
   {
     "paper": {"id": "...", "title": "...", "venue": "...", "year": 2026,
               "citation": "...", "url": "..."},
     "extraction": {"tool": "pdftotext -table (xpdf 4.06)", "table": "Table 2",
                    "page": 8, "date": "2026-12-10",
                    "verified": "抽 3 个格子与 PDF 对照：..."},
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
2. **不改单位、不做换算**：论文写 `1e3 ps` 就记 `unit: "1e3 ps"`。
3. **不确定的格留空**（`sources` 里不写），不要猜。
4. **标注表号与页码**；一处数字对应一个出处。
5. **不放进内部 run 的数字**——那些在 `.local/PlaceRank/data/`，页面上有「归档/账本」徽章。

## 引用

引用时请引原文（`papers[].citation`），不要引本仓库。
`paper_results.json` 的 `statistics`/`generated_at` 只是抽取时间，不代表论文版本。
