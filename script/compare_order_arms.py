#!/usr/bin/env python3
"""六臂对照表：sb4 上的宏顺序实验（maskplace / random / w000 / w050 / w100 / ppr6）。

口径
----
* 指标：**mean best gp_hpwl**（每个 run 取其物理评估里的最小值，只统计 valid 评估）。
* per-seed 明细、mean ± sd（跨 seed 的样本标准差）、物理评估次数。
* Δ vs `maskplace`（我们现状的固定顺序）与 Δ vs `random`。
* 判据：|Δ| > 1 sd，其中 sd 取 **maskplace 臂跨 seed 的 sd**（同配置的噪声底）。

⚠️ `random` 臂的 3 个 seed 用的是**同一个固定排列**（macro_order_seed=0），
所以它只能算「一个随机排列的噪声底」，不是「随机顺序的期望表现」——
写结论时必须注明这一点，不能把它的均值当作"随机基线"。

用法：
    /usr/bin/python3 script/compare_order_arms.py                     # 只统计已 SUCCESS
    /usr/bin/python3 script/compare_order_arms.py --partial           # 连未完成的也算（标注）
    /usr/bin/python3 script/compare_order_arms.py --pattern '20261203_order_sb4_*'
"""

import argparse
import csv
import glob
import os
import statistics as st

ARMS = [
    ("maskplace", "现在顺序（netlist 索引 + 簇跟随）"),
    ("random", "随机排列（**一个固定排列**，3 seed 共用）"),
    ("w000", "score w_area=0（= 纯 pagerank）"),
    ("w050", "score w_area=0.5"),
    ("w100", "score w_area=1（= 纯 area）"),
    ("ppr6", "融合轴（d=0.60 + teleport∝area，1 维）"),
]


def best_of(path):
    best, n, nvalid = None, 0, 0
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                v = float(row["gp_hpwl"])
            except (KeyError, TypeError, ValueError):
                continue
            n += 1
            if row.get("valid", "1") in ("0", "False", "false"):
                continue
            nvalid += 1
            best = v if best is None else min(best, v)
    return (best / 1e6 if best else None), n, nvalid


def collect(pattern, partial):
    rows = []
    for run in sorted(glob.glob(f"long_runs/{pattern}")):
        name = os.path.basename(run)
        arm = next((a for a, _ in ARMS if a in name), None)
        if arm is None:
            continue
        run_success = os.path.exists(os.path.join(run, "SUCCESS"))
        if not run_success and not partial:
            # 没有 run 级标记时，先看有没有任何 seed 级 SUCCESS（正常走下面逐行判断）
            if not glob.glob(os.path.join(run, "**", "SUCCESS"), recursive=True):
                continue
        for pe in glob.glob(os.path.join(run, "**", "physical_evaluations.csv"), recursive=True):
            best, n, nvalid = best_of(pe)
            if best is None:
                continue
            import re as _re
            _norm = pe.replace("\\", "/")
            _m = _re.search(r"/seed_(\d+)/", _norm)
            seed = _m.group(1) if _m else "?"
            _seed_dir = _re.match(r"(.*/seed_\d+)/", _norm)
            success = run_success or bool(
                _seed_dir and os.path.exists(os.path.join(_seed_dir.group(1), "SUCCESS")))
            if not success and not partial:
                continue
            rows.append({"arm": arm, "seed": seed, "best": best, "evals": n,
                         "evals_valid": nvalid, "success": success, "dir": name})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pattern", default="2026120*_order_sb4_*")
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--evals-expected", type=int, default=15)
    args = ap.parse_args()

    rows = collect(args.pattern, args.partial)
    if not rows:
        raise SystemExit("没有找到匹配的 run（先确认 RUN_ROOT 命名）")

    by_arm = {}
    for r in rows:
        by_arm.setdefault(r["arm"], []).append(r)
    for arm in by_arm:
        by_arm[arm].sort(key=lambda r: r["seed"])

    print(f"{'arm':10s} {'seed':>4s}  {'best(M)':>8s} {'evals':>6s} {'ok':>3s}")
    print("-" * 44)
    for arm, _ in ARMS:
        for r in by_arm.get(arm, []):
            print(f"{arm:10s} {r['seed']:>4s}  {r['best']:8.3f} {r['evals']:6d} "
                  f"{'Y' if r['success'] else 'n':>3s}")

    stats = {}
    for arm, _ in ARMS:
        vals = [r["best"] for r in by_arm.get(arm, [])]
        if not vals:
            continue
        stats[arm] = {"n": len(vals), "mean": st.mean(vals),
                      "sd": st.stdev(vals) if len(vals) > 1 else float("nan"),
                      "min": min(vals), "max": max(vals),
                      "evals": st.mean([r["evals"] for r in by_arm[arm]])}

    base = stats.get("maskplace")
    rnd = stats.get("random")
    noise = base["sd"] if base else float("nan")
    print()
    print(f"{'arm':10s} {'n':>2s} {'mean(M)':>9s} {'sd':>6s} {'range':>15s} "
          f"{'evals':>6s} {'Δmask':>9s} {'Δrand':>9s} 结论")
    print("-" * 96)
    for arm, _ in ARMS:
        s = stats.get(arm)
        if not s:
            continue
        dm = (s["mean"] - base["mean"]) if base else float("nan")
        dr = (s["mean"] - rnd["mean"]) if rnd else float("nan")
        if arm == "maskplace":
            verdict = "基线"
        elif noise != noise:                      # nan
            verdict = "sd 不足"
        elif abs(dm) > noise:
            verdict = "**有信号**" + ("（更好）" if dm < 0 else "（更差）")
        else:
            verdict = "噪声内"
        print(f"{arm:10s} {s['n']:>2d} {s['mean']:9.3f} "
              f"{s['sd']:6.3f} {s['min']:6.1f}–{s['max']:6.1f} {s['evals']:6.1f} "
              f"{dm:+9.3f} {dr:+9.3f} {verdict}")

    print()
    print(f"噪声底（maskplace 跨 seed sd）= {noise:.3f}M；"
          f"判据 |Δ vs maskplace| > {noise:.3f}M 才算有信号")
    print("⚠️ random 臂的 3 个 seed 用同一排列 ⇒ 它只是「一个随机排列」的噪声底，"
          "不是随机顺序的期望值")
    # ---- 顺序重合度：各臂 macro_order.csv 的 rank 列 Spearman ----
    import glob as _glob
    import re as _re
    orders = {}
    for arm, _ in ARMS:
        for csvp in _glob.glob(f"long_runs/{args.pattern}/**/macro_order.csv", recursive=True):
            if arm not in csvp.replace("\\", "/"):
                continue
            key = _re.search(r"/(seed_\d+)/", csvp.replace("\\", "/"))
            key = key.group(1) if key else "?"
            ranks = {}
            with open(csvp, newline="") as fh:
                for row in csv.DictReader(fh):
                    try:
                        ranks[str(row["macro"])] = float(row["rank"])
                    except (KeyError, ValueError):
                        continue
            if ranks:
                orders.setdefault(arm, {})[key] = ranks
    if len(orders) >= 2:
        print()
        print("顺序重合度（rank 列 Spearman；>0.9 ⇒ 该臂与对照顺序几乎相同）")
        try:
            from scipy.stats import spearmanr
        except ImportError:
            spearmanr = None
        if spearmanr:
            base_arm = "maskplace" if "maskplace" in orders else next(iter(orders))
            for arm in orders:
                for ref in ("maskplace", "w000"):
                    if arm == ref or ref not in orders:
                        continue
                    a = orders[arm].get("seed_3") or next(iter(orders[arm].values()))
                    b = orders[ref].get("seed_3") or next(iter(orders[ref].values()))
                    common = sorted(set(a) & set(b))
                    if len(common) < 10:
                        continue
                    rho = spearmanr([a[m] for m in common], [b[m] for m in common]).statistic
                    flag = "**重复**" if rho > 0.9 else ("接近" if rho > 0.8 else "不同")
                    print(f"  {arm:10s} vs {ref:10s}: rho={rho:+.3f}  ({flag})")

    missing = [a for a, _ in ARMS if a not in stats]
    if missing:
        print(f"⚠️ 还没结果（未 SUCCESS）：{', '.join(missing)}；"
              f"加 --partial 可以看到进行中的数")


if __name__ == "__main__":
    main()
