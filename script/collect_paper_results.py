#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合并/校验公开的论文结果数据库（data/paper_results/）。

    python script/collect_paper_results.py            # 校验 + 写 paper_results.json
    python script/collect_paper_results.py --check    # 只校验
    python script/collect_paper_results.py --summary  # 打印摘要

数据源：data/paper_results/sources/<paper_id>.json（人工抽取，一格一条 result）。
输出：  data/paper_results/paper_results.json（唯一发布文件，前端/外部都读它）。

原则
----
* 一格一个结果，带 unit 与会带来歧义的指标名（rWL ≠ HPWL，WNS 单位可能是 1e3 ps）。
* 只收录能从 PDF 表格里逐格核对的值；不确定的就不录。
* 每个 source 必须写清抽取工具、表号、页码，便于别人复核。
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "data" / "paper_results"
SRC = PUB / "sources"
OUT = PUB / "paper_results.json"
UNITS = PUB / "units.json"
SCHEMA_VERSION = "paper_results/1.1"


def read_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def fail(msg: str) -> None:
    print(f"✗ {msg}", file=sys.stderr)
    raise SystemExit(1)


def validate(doc: dict, path: Path, units_cfg: dict) -> list[str]:
    errs: list[str] = []
    paper = doc.get("paper") or {}
    pid = paper.get("id")
    if not pid:
        errs.append("缺 paper.id")
    for k in ("title", "venue", "year", "citation"):
        if not paper.get(k):
            errs.append(f"缺 paper.{k}")
    if not doc.get("extraction") or not doc["extraction"].get("table"):
        errs.append("缺 extraction.table（表号）")

    metrics = {m["id"]: m for m in doc.get("metrics", [])}
    benchmarks = {b["id"] for b in doc.get("benchmarks", [])}
    if not metrics:
        errs.append("metrics 为空")
    if not benchmarks:
        errs.append("benchmarks 为空")
    for mid, m in metrics.items():
        if m.get("direction") not in ("min", "max"):
            errs.append(f"metrics[{mid}].direction 必须是 min/max")
        if not m.get("unit"):
            errs.append(f"metrics[{mid}] 缺 unit")

    seen = set()
    for i, r in enumerate(doc.get("results", [])):
        tag = f"results[{i}]"
        for k in ("method", "benchmark", "metric", "value", "unit"):
            if k not in r:
                errs.append(f"{tag} 缺 {k}")
        if r.get("metric") not in metrics:
            errs.append(f"{tag} metric={r.get('metric')!r} 未在 metrics 里声明")
        if r.get("benchmark") not in benchmarks:
            errs.append(f"{tag} benchmark={r.get('benchmark')!r} 未在 benchmarks 里声明")
        if not isinstance(r.get("value"), (int, float)):
            errs.append(f"{tag} value 不是数字：{r.get('value')!r}")
        conv = (units_cfg.get(r.get("metric")) or {}).get("map") or {}
        if r.get("unit") not in conv:
            errs.append(f"{tag} unit={r.get('unit')!r} 不在 units.json[{r.get('metric')}] 里（无法归一化）")
        key = (r.get("method"), r.get("benchmark"), r.get("metric"))
        if key in seen:
            errs.append(f"{tag} 重复：{key}")
        seen.add(key)

    rank_seen = set()
    for i, r in enumerate(doc.get("ranks", [])):
        tag = f"ranks[{i}]"
        if not isinstance(r.get("value"), (int, float)):
            errs.append(f"{tag} value 不是数字")
        if r.get("metric") not in metrics:
            errs.append(f"{tag} metric 未声明")
        key = (r.get("method"), r.get("metric"))
        if key in rank_seen:
            errs.append(f"{tag} 重复：{key}")
        rank_seen.add(key)

    bm = (doc.get("paper") or {}).get("baseline_method")
    declared = {m.get("name") for m in doc.get("methods", [])}
    if bm and bm not in declared:
        errs.append(f"baseline_method={bm!r} 不在 methods 里")
    for m in doc.get("methods", []):
        if not m.get("name"):
            errs.append("methods[] 缺 name")
    return errs


def collect():
    units_cfg = read_json(UNITS) if UNITS.exists() else {}
    docs = []
    problems = []
    for path in sorted(SRC.glob("*.json")):
        doc = read_json(path)
        errs = validate(doc, path, units_cfg)
        if errs:
            problems += [f"{path.name}: {e}" for e in errs]
        docs.append((path, doc))
    if problems:
        print("✗ 数据有问题：", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        raise SystemExit(1)

    papers, benchmarks, metrics, methods_idx = [], {}, {}, {}
    results, ranks = [], []
    for path, doc in docs:
        pid = doc["paper"]["id"]
        papers.append({**doc["paper"], "source_file": f"sources/{path.name}",
                       "extraction": doc.get("extraction", {}),
                       "methods": [m["name"] for m in doc.get("methods", [])]})
        for m in doc.get("methods", []):
            cur = methods_idx.setdefault(m["name"], {
                "name": m["name"], "idea": None, "idea_source": None, "papers": []})
            if m.get("idea"):
                cur["idea"] = m["idea"]
                cur["idea_source"] = m.get("idea_source")
            if pid not in cur["papers"]:
                cur["papers"].append(pid)
        for b in doc["benchmarks"]:
            cur = benchmarks.setdefault(b["id"], {"id": b["id"],
                                                 "family": b.get("family", ""),
                                                 "label": b.get("label", b["id"])})
            if b.get("family") and cur["family"] != b["family"]:
                print(f"[warn] benchmark {b['id']} family 冲突："
                      f"{cur['family']} vs {b['family']}", file=sys.stderr)
        for m in doc["metrics"]:
            cur = metrics.setdefault(m["id"], {"id": m["id"],
                                              "label": m.get("label", m["id"]),
                                              "direction": m["direction"],
                                              "units": []})
            if cur["direction"] != m["direction"]:
                print(f"[warn] metric {m['id']} direction 冲突", file=sys.stderr)
            if m["unit"] not in cur["units"]:
                cur["units"].append(m["unit"])
        for r in doc["results"]:
            conv = units_cfg[r["metric"]]["map"][r["unit"]]
            results.append({"paper": pid, "table": doc["extraction"].get("table", ""),
                            "method": r["method"], "benchmark": r["benchmark"],
                            "metric": r["metric"], "value": r["value"],
                            "unit": r["unit"],
                            "value_norm": r["value"] * conv,
                            "unit_norm": units_cfg[r["metric"]]["canonical"],
                            "note": r.get("note", "")})
        for r in doc.get("ranks", []):
            ranks.append({"paper": pid, "table": doc["extraction"].get("table", ""),
                          "method": r["method"], "metric": r["metric"],
                          "value": r["value"]})

    payload = {
        "schema": SCHEMA_VERSION,
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "note": ("公开的论文结果数据库：一格一个值，带单位与表号。"
                 "rWL 与 GP-HPWL 不是同一口径，不要混排比较。"),
        "papers": papers,
        # 保留来源文件里的声明顺序（ICCAD 设计按 1/3/4/5/7/10/16/18，不是字典序）
        "benchmarks": list(benchmarks.values()),
        "metrics": list(metrics.values()),
        "methods": list(methods_idx.values()),
        "results": results,
        "ranks": ranks,
        "stats": {"papers": len(papers), "results": len(results), "ranks": len(ranks),
                  "benchmarks": len(benchmarks), "metrics": len(metrics),
                  "methods": len({r["method"] for r in results})},
    }
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    ap.add_argument("--summary", action="store_true", help="打印每个论文的收录情况")
    args = ap.parse_args()

    payload = collect()
    if args.summary or args.check:
        st = payload["stats"]
        print(f"{st['papers']} 篇论文 · {st['methods']} 个方法 · {st['benchmarks']} 个设计 · "
              f"{st['metrics']} 个指标 · {st['results']} 条结果 · {st['ranks']} 条平均排名")
        for p in payload["papers"]:
            n = sum(1 for r in payload["results"] if r["paper"] == p["id"])
            print(f"  {p['id']:<18} {p['venue']:<10} {n:>4} 条  "
                  f"{(p.get('extraction') or {}).get('table', '')}")
    if args.check:
        return 0
    PUB.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} "
          f"({OUT.stat().st_size/1024:.0f} KB, {payload['stats']['results']} results)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
