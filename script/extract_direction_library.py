#!/usr/bin/env python3
"""方向库提取：uniform 起点的自适应 run → 每电路的专家方向 + 早期策略。

从 reward_weights.csv 提取：
  * 终点方向（最后一次 updated=1 的权重向量）；
  * 早期策略（前 K 次更新的权重均值——开局库候选）；
  * 各专家的 corr 符号与均值（谁是该电路的主导方向）；
  * 方向轨迹总长（权重从起点到终点的 L1 距离）。
uniform 起点用首行权重 ≈ [0.2375×4, 0.05] 自动识别（容差 1e-3），
非 uniform 起点的 run 不参与聚合（避免先验污染）。

用法（0 GPU）：
    python3 script/extract_direction_library.py [long_runs] [--early-k 5]
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

MASKS = ["reg", "hier", "df", "wire"]
UNIFORM = [0.2375, 0.2375, 0.2375, 0.2375]


def load_weights(path):
    rows = []
    with path.open(newline="") as stream:
        for r in csv.DictReader(stream):
            try:
                ep = int(float(r["episode"]))
                updated = int(r.get("updated", 0) or 0)
                w = [float(r[f"weight_{m}"]) for m in MASKS]
                corr = []
                for m in MASKS:
                    v = r.get(f"corr_{m}", "")
                    corr.append(float(v) if v not in ("", None) else np.nan)
            except (TypeError, ValueError, KeyError):
                continue
            rows.append((ep, updated, w, corr))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="long_runs")
    ap.add_argument("--early-k", type=int, default=5)
    ap.add_argument("--output", default=None)
    args = ap.parse_args()

    per_bench = defaultdict(list)
    skipped = 0
    for path in sorted(Path(args.root).glob("*/*/*/seed_*/output/rl_logs/*/*/reward_weights.csv")):
        rows = load_weights(path)
        if not rows:
            continue
        w0 = rows[0][2]
        if any(abs(a - b) > 1e-3 for a, b in zip(w0, UNIFORM)):
            skipped += 1
            continue
        bench = path.relative_to(args.root).parts[2]
        upd = [r for r in rows if r[1] == 1]
        if len(upd) < 2:
            continue
        final_w = upd[-1][2]
        early_w = np.mean([r[2] for r in upd[:args.early_k]], axis=0).tolist()
        corr_mat = np.array([r[3] for r in upd], dtype=float)
        corr_mean = np.nanmean(corr_mat, axis=0).tolist()
        corr_last = upd[-1][3]
        l1 = float(np.sum(np.abs(np.array(final_w) - np.array(UNIFORM))))
        per_bench[bench].append({
            "run": str(path.relative_to(args.root)),
            "n_updates": len(upd),
            "final_w": final_w,
            "early_w": early_w,
            "corr_mean": corr_mean,
            "corr_last": corr_last,
            "traj_l1": l1,
        })

    report = {}
    print(f"skipped (非 uniform 起点): {skipped}")
    for bench in sorted(per_bench):
        runs = per_bench[bench]
        n = len(runs)
        fw = np.array([r["final_w"] for r in runs])
        ew = np.array([r["early_w"] for r in runs])
        cm = np.array([r["corr_mean"] for r in runs])
        report[bench] = {"n_runs": n, "runs": runs}
        print(f"\n===== {bench}: n={n} =====")
        print("           " + "".join(f"{m:>10}" for m in MASKS))
        print(f"  final : " + "".join(f"{v:10.3f}" for v in fw.mean(axis=0))
              + f"  (sd {fw.std(axis=0).max():.3f})")
        print(f"  early : " + "".join(f"{v:10.3f}" for v in ew.mean(axis=0)))
        print(f"  corr  : " + "".join(f"{v:10.3f}" for v in np.nanmean(cm, axis=0)))
        dominant = MASKS[int(np.argmax(np.nanmean(cm, axis=0)))]
        print(f"  主导专家（corr 均值最大）: {dominant} | "
              f"轨迹 L1 均值 {np.mean([r['traj_l1'] for r in runs]):.3f}")
        print(f"  per-run final: " + "; ".join(
            "/".join(f"{v:.2f}" for v in r["final_w"]) for r in runs))

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1)
        print(f"\nwrote {args.output}")


if __name__ == "__main__":
    main()
