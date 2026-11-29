#!/usr/bin/env python3
"""Archive the 2026-11-26 queue batch into experiment_records/.

Batch content (see script/run_queue_20261126.sh):
    E10  frozen (df x hier) grid, seed 3 screening   -> 20261126_e10_grid
    E8   adaptive evaluation schedule (14 / 8 evals) -> 20261126_e8_eval_schedule
    E3   sb1 uniform control                         -> 20261126_e3_sb1_uniform

Every number written here is read from the run artifacts
(`physical_evaluations.csv`, `summary.csv`, `resolved_config.yaml`); nothing is
typed by hand, so the archive can be regenerated at any time.

Usage:
    python script/archive_queue_20261126.py [--root long_runs]
"""

import argparse
import csv
import glob
import os
import statistics
import sys
from dataclasses import asdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import importlib.util


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


se = _load("summarize_experiment", os.path.join(HERE, "summarize_experiment.py"))

ARCHIVE_ROOT = os.path.join(os.path.dirname(HERE), "experiment_records")

FAMILIES = [
    {
        "key": "e10_grid",
        "archive": "20261126_e10_grid",
        "title": "E10 — (df × hier) 冻结网格（seed 3 筛 + top-3 补 seed 7/11）",
        "run_glob": ("20261126_e10_*", "20261127_e10_*"),
        "baseline": ("20261119_174820", "fixed_global", "superblue18",
                     "fixed_global 原始权重，3 seed（R1）"),
        "why": (
            "为「heavy 方向策略 v2」的第一步：`reward_weight_mode: fixed` 冻结权重，"
            "只改 (df, hier) 剂量，得到**没有 corr 内生、没有起点漂移**的方向地形图。"
            "权重构造：`wire=0.15`、`port=0.05`、`reg = 0.95 - df - hier - 0.15`；"
            "因此 `df=0.50,hier=0.30` 会使 reg=0（退化）而被排除，网格是 11 格不是 12 格。"
        ),
    },
    {
        "key": "e8",
        "archive": "20261126_e8_eval_schedule",
        "title": "E8 — 评估调度（前重后轻 14 次 / 半预算 8 次 / 中段密 12 次）",
        "run_glob": ("20261126_e8_*", "20261127_e8b_*"),
        "baseline": ("20261119_174820", "adaptive_global", "superblue18",
                     "fixed-200 固定间隔 15 次评估（A 臂）"),
        "why": (
            "已有数据显示 best 的 90% 增益在 ep~2200 就拿到、eval=50 反而比 eval=100 差，"
            "所以「均匀撒 15 次」大概率不是最优排布。两臂与 fixed-200 控制臂同配置、同先验，"
            "只改 `evaluation_schedule`。"
        ),
    },
    {
        "key": "op",
        "archive": "20261128_opening_strategies",
        "title": "开局参数策略（初始点 x 评估次数 x 退火）",
        "run_glob": ("20261128_op*", "20261128_D*", "20261129_op*"),
        "baseline": ("20261124_B0_sb18", "adaptive_global", "superblue18",
                     "B0：EXPlace 原始 reg-heavy 先验 `[.45,.20,.15,.15]`、3500 轮、ev200（17 次）"),
        "why": (
            "把「初始点 / 评估次数 / 系数退火」当成开局策略的三个可调杠杆。"
            "核心对照：reg-heavy@17=268.86、uniform@17=264.63、reg-heavy@25=264.81 "
            "⇒ 换好先验与多 8 次评估等值（~4.2M），要判断二者是可加还是替代，"
            "以及好初始点下评估能省到几次（A=10 次、B=25 次、C=E10 方向@17、C25=方向@25）。"
        ),
    },
    {
        "key": "e1",
        "archive": "20261127_e1b_dense_early",
        "title": "E1-B — 前期密集评估、但不迁移方向（归因臂）",
        "run_glob": ("20261127_e1b_*",),
        "baseline": ("20261124_B0_sb18", "adaptive_global", "superblue18",
                     "B0：3500 轮、原始先验、ev200 均匀 17 次评估"),
        "why": (
            "P 臂（500 eps @ev50 探针 → 迁移方向 → 3000 eps @ev200）比 B0 好 1.4%（sb18）/ 6.0%（sb1），"
            "但分不清收益来自「前期评估密集」还是「方向迁移」。本臂把评估的**密度与位置**做成和 P 完全一致"
            "（前 500 eps 每 50 一次 = 10 次，之后每 200 一次 = 15 次，共 25 次；总轮数同为 3500），"
            "但**权重始终用原始先验、不做方向迁移**。P − 本臂 = 方向迁移的净效应；本臂 − B0 = 密度的净效应。"
        ),
    },
    {
        "key": "sb1_dir",
        "archive": "20261129_sb1_direction",
        "title": "方向 init 的跨电路检验（sb1，用 sb18 的 E10 冠军方向）",
        "run_glob": ("20261129_sb1_dir_*",),
        "baseline": ("20261124_B0_sb1", "adaptive_global", "superblue1",
                     "B0(sb1)：原始 reg-heavy 先验、3500 轮、ev200（17 次）"),
        "why": (
            "唯一大杠杆「起点方向」只在 sb18 上验证过。本族把 sb18 的 E10 冠军方向"
            "`[.10,.20,.50,.15,.05]` 直接搬到 sb1（同为 17 次评估、3500 轮），"
            "用来判断方向是**可跨电路迁移的配方**还是**电路特异的产物**。"
        ),
    },
    {
        "key": "e1_sb1",
        "archive": "20261129_e1b_sb1",
        "title": "E1-B 的 superblue1 版 — 密集评估、不迁移方向（归因臂）",
        "run_glob": ("20261129_e1b_sb1*",),
        "baseline": ("20261124_B0_sb1", "adaptive_global", "superblue1",
                     "B0(sb1)：原始先验、3500 轮、ev200（17 次）"),
        "why": (
            "sb18 上已证明 P 的收益几乎全部来自「多 8 次评估」（E1-B 264.81 vs P 265.06）。"
            "sb1 上 P 比 B0 好 5.96%（3/3 配对胜），但同样没做归因。本臂把 sb1 的评估密度"
            "与方向迁移拆开：P − 本臂 = 方向迁移净效应；本臂 − B0 = 密度净效应。"
        ),
    },
    {
        "key": "e3",
        "archive": "20261126_e3_sb1_uniform",
        "title": "E3 — superblue1 的 uniform 对照",
        "run_glob": ("20261126_sb1_unif_*", "20261129_sb1_unif_*"),
        "baseline": ("20261124_B0_sb1", "adaptive_global", "superblue1",
                     "B0 臂：原始先验、3500 轮、ev200（等预算对照）"),
        "why": (
            "sb18 上 P 臂(265.1) 与 uniform(264.6) 打平，说明 P 的收益可能只是「逃出 reg 主导」；"
            "sb1 当时缺 uniform 对照，无法消歧。本实验把这块补齐。"
        ),
    },
]


# ---------------------------------------------------------------- helpers
def read_rows(path):
    with open(path, newline="") as stream:
        return list(csv.DictReader(stream))


def run_root(root, run):
    return os.path.join(root, run)


def config_name(run_dir, variant, bench, seed):
    path = os.path.join(run_dir, variant, bench, f"seed_{seed}", "command.sh")
    if not os.path.isfile(path):
        return ""
    tokens = open(path, encoding="utf-8", errors="replace").read().split()
    for i, tok in enumerate(tokens):
        if tok == "--config" and i + 1 < len(tokens):
            return tokens[i + 1]
    return ""


def weights_of(run_dir, variant, bench, seed):
    """读 resolved_config.yaml 的 trade_off_coeff（顺序 reg,hier,df,wire,port）。"""
    path = glob.glob(os.path.join(
        run_dir, variant, bench, f"seed_{seed}", "output", "rl_logs", "*", "*",
        "resolved_config.yaml"))
    if not path:
        return None
    lines = open(path[0], encoding="utf-8", errors="replace").read().splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("trade_off_coeff"):
            continue
        body = line.split("trade_off_coeff:", 1)[-1].strip()
        if body.startswith("["):        # 单行列表
            values = body.strip("[] ").split(",")
        else:                            # 多行列表：后续每个 "- 0.1"
            values = []
            for follow in lines[index + 1:]:
                item = follow.strip()
                if not item.startswith("-"):
                    break
                values.append(item.lstrip("- ").split("#")[0].strip())
        try:
            return [float(x) for x in values if x]
        except ValueError:
            return None
    return None


def wall_seconds(run_dir):
    """(variant,bench,seed) -> duration_seconds，取最后一次出现的行。"""
    path = os.path.join(run_dir, "summary.csv")
    out = {}
    if not os.path.isfile(path):
        return out
    for row in read_rows(path):
        try:
            key = (row["variant"], row["benchmark"], int(row["seed"]))
        except (KeyError, ValueError):
            continue
        out[key] = (row.get("status", ""), int(float(row.get("duration_seconds") or 0)))
    return out


def baseline_best(root, spec):
    run, variant, bench, _label = spec
    runs = se.discover_runs(os.path.join(root, run))
    values = [r.best_gp_hpwl for r in runs
              if r.variant == variant and r.benchmark == bench]
    if not values:
        raise SystemExit(f"baseline {spec} not found under {root}/{run}")
    return statistics.mean(values), len(values)


# ---------------------------------------------------------------- collect
def collect(root, family):
    rows = []
    patterns = family["run_glob"]
    if isinstance(patterns, str):
        patterns = (patterns,)
    found = set()
    for pattern in patterns:
        found.update(glob.glob(os.path.join(root, pattern)))
    for name in sorted(os.path.basename(p) for p in found):
        run_dir = os.path.join(root, name)
        if not os.path.isdir(run_dir):
            continue
        walls = wall_seconds(run_dir)
        try:
            runs = se.discover_runs(run_dir)
        except ValueError as error:
            print(f"  WARN {name}: {error}", file=sys.stderr)
            continue
        for metrics in runs:
            key = (metrics.variant, metrics.benchmark, metrics.seed)
            status, wall = walls.get(key, ("", 0))
            cfg = config_name(run_dir, metrics.variant, metrics.benchmark, metrics.seed)
            task_dir = os.path.join(run_dir, metrics.variant, metrics.benchmark,
                                    f"seed_{metrics.seed}")
            complete = os.path.isfile(os.path.join(task_dir, "SUCCESS"))
            coeff = weights_of(run_dir, metrics.variant, metrics.benchmark, metrics.seed)
            rows.append({
                "run": name,
                "config": cfg,
                "variant": metrics.variant,
                "benchmark": metrics.benchmark,
                "seed": metrics.seed,
                "evals": metrics.physical_evaluations,
                "invalid_evals": metrics.invalid_evaluations,
                "best_gp_hpwl": metrics.best_gp_hpwl,
                "final_gp_hpwl": metrics.final_gp_hpwl,
                "gp_best_to_final_pct": metrics.gp_best_to_final_percent,
                "best_episode": metrics.best_gp_hpwl_episode,
                "wall_seconds": wall,
                "complete": int(complete),
                "status": status,
                "coeff": coeff,
            })
    return rows


def add_pct(rows, base_best):
    for row in rows:
        row["pct_vs_baseline"] = 100.0 * (row["best_gp_hpwl"] - base_best) / base_best


def dose(row, index):
    return row["coeff"][index] if row["coeff"] else ""


# ---------------------------------------------------------------- write
PER_SEED_FIELDS = [
    "run", "config", "variant", "benchmark", "seed", "complete", "evals",
    "invalid_evals", "best_gp_hpwl", "final_gp_hpwl", "pct_vs_baseline",
    "gp_best_to_final_pct", "best_episode", "wall_seconds",
]


def final_str(value):
    """final 只在 run 真正跑完（有 SUCCESS）时才有意义。"""
    return "—（未跑完）" if value is None else f"{value/1e6:.2f}M"


def fmt(value, digits=1):
    return f"{value:,.{digits}f}"


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def machine_block(rows):
    lines = ["variant,benchmark,seeds,runs,evals,best,final,vs_baseline"]
    for row in rows:
        lines.append(",".join("" if row[k] is None else str(row[k]) for k in (
            "variant", "benchmark", "seeds", "run_count", "evals",
            "best", "final", "pct")))
    return "\n".join(lines)


def summarize_group(rows, base_best):
    # 未跑完的 run，其 best 只是"到目前为止的最小值"（只会偏高），不能和完整 run 平均。
    # 有完整 run 时就只用完整 run；全都还在跑时才退回全部（并由 n_complete 标出）。
    complete = [r for r in rows if r["complete"]]
    usable = complete or rows
    bests = [r["best_gp_hpwl"] for r in usable]
    finals = [r["final_gp_hpwl"] for r in complete]
    walls = [r["wall_seconds"] for r in rows if r["wall_seconds"]]
    return {
        "seeds": " ".join(str(r["seed"]) for r in sorted(rows, key=lambda x: x["seed"])),
        "run_count": len(rows),
        "n_complete": len(complete),
        "evals": ";".join(str(r["evals"]) for r in sorted(rows, key=lambda x: x["seed"])),
        "invalid": ";".join(str(r["invalid_evals"]) for r in sorted(rows, key=lambda x: x["seed"])),
        "best": round(statistics.mean(bests)),
        # 未跑完的 run 没有 final（best 仍然有效，因为 best 是被杀前已观测到的最小值）
        "final": round(statistics.mean(finals)) if finals else None,
        "pct": round(100.0 * (statistics.mean(bests) - base_best) / base_best, 2),
        "gap": round(statistics.mean(r["gp_best_to_final_pct"] for r in complete), 2)
               if complete else None,
        "wall": round(statistics.mean(walls)) if walls else None,
    }


def write_e10(outdir, rows, base_best, base_label, family):
    grid = {}
    for row in rows:
        grid.setdefault((dose(row, 2), dose(row, 1)), []).append(row)
    table = []
    for (df, hier), group in grid.items():
        s = summarize_group(group, base_best)
        table.append({"df": df, "hier": hier, "reg": dose(group[0], 0),
                      "wire": dose(group[0], 3), "port": dose(group[0], 4),
                      "seeds": s["seeds"], "evals": s["evals"],
                      "best_gp_hpwl": s["best"], "final_gp_hpwl": s["final"],
                      "pct_vs_baseline": s["pct"], "gap_pct": s["gap"],
                      "wall_seconds": s["wall"], "config": group[0]["config"]})
    table.sort(key=lambda r: r["best_gp_hpwl"])
    write_csv(os.path.join(outdir, "grid_summary.csv"),
              ["df", "hier", "reg", "wire", "port", "config", "seeds", "evals",
               "best_gp_hpwl", "final_gp_hpwl", "pct_vs_baseline", "gap_pct",
               "wall_seconds"], table)

    lines = ["| df | hier | reg | seeds | best | final | vs 基线 | gap |",
             "|---|---|---|---|---|---|---|---|"]
    for r in table:
        gap = "—" if r["gap_pct"] is None else f"{r['gap_pct']:+.1f}%"
        lines.append(
            f"| {r['df']:.2f} | {r['hier']:.2f} | {r['reg']:.2f} | {r['seeds']} | "
            f"**{r['best_gp_hpwl']/1e6:.2f}M** | {final_str(r['final_gp_hpwl'])} | "
            f"{r['pct_vs_baseline']:+.2f}% | {gap} |")
    return table, "\n".join(lines)


def write_e8(outdir, rows, base_best, base_label, family):
    arms = {}
    for row in rows:
        arms.setdefault(row["config"], []).append(row)
    table = []
    for config, group in sorted(arms.items()):
        s = summarize_group(group, base_best)
        table.append({"config": config, **s,
                      "best_gp_hpwl": s["best"], "final_gp_hpwl": s["final"],
                      "pct_vs_baseline": s["pct"]})
    table.sort(key=lambda r: r["best_gp_hpwl"])
    write_csv(os.path.join(outdir, "arm_summary.csv"),
              ["config", "seeds", "run_count", "evals", "invalid", "best_gp_hpwl",
               "final_gp_hpwl", "pct_vs_baseline", "gap", "wall"], table)
    lines = ["| config | 评估次数 | 完整 run | mean best | mean final | vs 基线 | 墙钟 |",
             "|---|---|---|---|---|---|---|"]
    for r in table:
        wall = "—" if r["wall"] is None else f"{r['wall']} s"
        lines.append(
            f"| `{r['config']}` | {r['evals']} | {r['n_complete']}/{r['run_count']} | "
            f"**{r['best_gp_hpwl']/1e6:.2f}M** | {final_str(r['final_gp_hpwl'])} | "
            f"{r['pct_vs_baseline']:+.2f}% | {wall} |")
    return table, "\n".join(lines)


def write_e3(outdir, rows, base_best, base_label, family):
    grouped = {}
    for row in rows:
        grouped.setdefault(row["run"], []).append(row)
    table = []
    for run, group in sorted(grouped.items()):
        s = summarize_group(group, base_best)
        table.append({"run": run, "config": group[0]["config"], **s,
                      "best_gp_hpwl": s["best"], "final_gp_hpwl": s["final"],
                      "pct_vs_baseline": s["pct"]})
    table.sort(key=lambda r: r["best_gp_hpwl"])
    write_csv(os.path.join(outdir, "arm_summary.csv"),
              ["run", "config", "seeds", "run_count", "n_complete", "evals", "invalid",
               "best_gp_hpwl", "final_gp_hpwl", "pct_vs_baseline", "gap", "wall"], table)
    lines = ["| run | seeds | best | final | vs B0 | 完整 |", "|---|---|---|---|---|---|"]
    agg = summarize_group(rows, base_best)
    lines.append(
        f"| **合计** | {agg['seeds']} | **{agg['best']/1e6:.2f}M** | "
        f"{final_str(agg['final'])} | {agg['pct']:+.2f}% | {agg['n_complete']}/{agg['run_count']} 完整 |")
    for r in table:
        flag = "✅" if r["n_complete"] else "⚠️ partial"
        lines.append(f"| `{r['run']}` | {r['seeds'] or '—'} | "
                     f"**{r['best_gp_hpwl']/1e6:.2f}M** | {final_str(r['final_gp_hpwl'])} | "
                     f"{r['pct_vs_baseline']:+.2f}% | {flag} |")
    return table, "\n".join(lines)


WRITERS = {"e10_grid": write_e10, "e8": write_e8, "e3": write_e3, "e1": write_e8,
           "e1_sb1": write_e8, "sb1_dir": write_e8, "op": write_e8}
EXTRA_FILES = {
    "e10_grid": ("grid_summary.csv",),
    "e8": ("arm_summary.csv",),
    "e3": ("arm_summary.csv",),
    "e1": ("arm_summary.csv",),
    "op": ("arm_summary.csv",),
    "e1_sb1": ("arm_summary.csv",),
    "sb1_dir": ("arm_summary.csv",),
}


def machine_rows(table, key):
    out = []
    for r in table:
        out.append({
            "variant": r.get("config", ""),
            "benchmark": "superblue18" if key != "e3" else "superblue1",
            "seeds": r.get("seeds", ""),
            "run_count": r.get("run_count", 1),
            "evals": r.get("evals", ""),
            "best": r.get("best_gp_hpwl", ""),
            "final": r.get("final_gp_hpwl", ""),
            "pct": r.get("pct_vs_baseline", ""),
        })
    return out


def write_readme(outdir, family, rows, table, table_md, base_best, base_label):
    os.makedirs(outdir, exist_ok=True)
    title = family["title"]
    run_names = sorted({r["run"] for r in rows})
    partial = [r for r in rows if not r["complete"]]
    body = [
        f"# {title}",
        "",
        f"> 归档：`experiment_records/{family['archive']}`　"
        f"run 数：{len(run_names)}　逐 seed 行：{len(rows)}",
        "",
        f"> 基线：**{fmt(base_best)}**（{base_label}）",
        "",
        "## 目的",
        "",
        family["why"],
        "",
        "## 结果",
        "",
        table_md,
        "",
        "## 本目录文件",
        "- `per_seed_metrics.csv` — 每个 (run, seed) 一行，含评估次数、非法评估数、墙钟",
        f"- `{EXTRA_FILES[family['key']][0]}` — 本族汇总表（见上表）",
        "- `run_metadata.txt` — 归档时的工具链 / git 快照",
        "",
        "## 机器可读汇总",
        "```",
        machine_block(machine_rows(table, family["key"])),
        "```",
        "",
        "## 完整性",
    ]
    if partial:
        body += [
            "⚠️ 下列 run **没有 SUCCESS**（崩溃/被中断），因此 **final 不可用**；"
            "它们的 `best` 仍然有效（best 是中断前已观测到的最小值，只会偏大不会偏小）：",
            "",
        ]
        body += [f"- `{r['run']}` seed {r['seed']}：只跑到 {r['evals']} 次评估"
                 f"（best 在 ep{r['best_episode']}），缺尾部评估" for r in partial]
        body.append("")
    else:
        body += ["全部 run 都有 SUCCESS 标记，final 有效。", ""]
    body += [
        "## run 清单",
    ]
    body += [f"- `long_runs/{name}`" for name in run_names]
    body.append("")
    path = os.path.join(outdir, "README.md")
    open(path, "w", encoding="utf-8").write("\n".join(body))

    meta_src = os.path.join(family["_root"], run_names[0], "run_metadata.txt")
    if os.path.isfile(meta_src):
        text = open(meta_src, encoding="utf-8", errors="replace").read()
        open(os.path.join(outdir, "run_metadata.txt"), "w", encoding="utf-8").write(text)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="long_runs")
    parser.add_argument("--archive-root", default=ARCHIVE_ROOT)
    parser.add_argument("--only", nargs="*", default=None,
                        help="只归档这些 family key（e10_grid / e8 / e3）")
    args = parser.parse_args(argv)

    for family in FAMILIES:
        if args.only and family["key"] not in args.only:
            continue
        family["_root"] = args.root
        print(f"== {family['key']} ({family['run_glob']})")
        rows = collect(args.root, family)
        if not rows:
            print("   no rows, skipped")
            continue
        base_best, n_base = baseline_best(args.root, family["baseline"])
        print(f"   baseline {family['baseline'][0]} {family['baseline'][1]} "
              f"{family['baseline'][2]}: {fmt(base_best)} (n={n_base})")
        add_pct(rows, base_best)
        outdir = os.path.join(args.archive_root, family["archive"])
        os.makedirs(outdir, exist_ok=True)
        write_csv(os.path.join(outdir, "per_seed_metrics.csv"),
                  PER_SEED_FIELDS, rows)
        table, table_md = WRITERS[family["key"]](
            outdir, rows, base_best, family["baseline"][3], family)
        path = write_readme(outdir, family, rows, table, table_md,
                            base_best, family["baseline"][3])
        print(f"   wrote {path} (+{len(rows)} per-seed rows)")
        for r in table:
            key = (f"df={r['df']:.2f} hier={r['hier']:.2f}" if "df" in r
                   else r.get("config") or r.get("run"))
            print(f"     {key:38} best={fmt(r['best_gp_hpwl']):>12} "
                  f"pct={r['pct_vs_baseline']:+6.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
