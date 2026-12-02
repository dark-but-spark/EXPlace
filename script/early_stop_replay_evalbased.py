#!/usr/bin/env python3
"""Replay of *evaluation-based* early stopping (the viable variant).

Proxy patience is dead (scaled_reward plateaus by ep400-800 while the true
best lands at median ep1800).  This variant stops only on *physical* evidence:
if the running best GP-HPWL has not improved for K consecutive physical
evaluations, stop.

Cost accounting: each physical evaluation costs eval_seconds (default 250s
for superblue1, measured ~30-60s for superblue18; passed as arg), plus the
training time of the skipped episodes (duration x fraction).
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

KS = [2, 3, 4, 5]


def load_runs(long_runs: Path):
    runs = []
    for marker in sorted(long_runs.glob("*/*/*/seed_*/SUCCESS")):
        task = marker.parent
        out = list(task.glob("output/rl_logs/*/*/"))
        if not out:
            continue
        phys_path = out[0] / "physical_evaluations.csv"
        rows = []
        try:
            with open(phys_path, newline="") as stream:
                for r in csv.DictReader(stream):
                    try:
                        if r.get("valid", "1") == "1" and float(r["gp_hpwl"]) > 0:
                            rows.append((int(float(r["episode"])), float(r["gp_hpwl"])))
                    except (TypeError, ValueError, KeyError):
                        continue
        except FileNotFoundError:
            continue
        if len(rows) >= 5:
            parts = task.relative_to(long_runs).parts
            runs.append({"run": parts[0], "bench": parts[2], "seed": parts[3], "phys": rows})
    return runs


def load_durations(long_runs: Path):
    dur = {}
    for summary in long_runs.glob("*/summary.csv"):
        try:
            with open(summary, newline="") as stream:
                for r in csv.DictReader(stream):
                    key = (summary.parent.name, r.get("benchmark", ""),
                           "seed_" + r.get("seed", "").replace("seed_", ""))
                    try:
                        dur[key] = float(r.get("duration_seconds", "nan"))
                    except ValueError:
                        pass
        except Exception:
            continue
    return dur


def main(long_runs: Path, eval_seconds: float):
    runs = load_runs(long_runs)
    durations = load_durations(long_runs)
    print(f"runs: {len(runs)}   (eval cost model: {eval_seconds:.0f}s/eval)")
    by_bench = defaultdict(list)
    for r in runs:
        by_bench[r["bench"]].append(r)

    for bench in sorted(by_bench):
        bruns = by_bench[bench]
        print(f"\n{'=' * 76}\nBENCHMARK {bench} ({len(bruns)} runs)\n{'=' * 76}")
        print(f"{'K':>3} {'stop@med':>9} {'train saved%':>13} {'best kept':>10} "
              f"{'lose>0.5%':>10} {'deg med%':>9} {'deg max%':>9}")
        for K in KS:
            stops, saved, kept, degs = [], [], [], []
            for r in bruns:
                phys = r["phys"]
                total_ep = phys[-1][0]
                best = float("inf")
                best_seen_at = 0
                stop = total_ep
                for ep, hp in phys:
                    if hp < best - 1e-6:
                        best = hp
                        best_seen_at = ep
                    if ep - best_seen_at >= K * (phys[1][0] - phys[0][0] if len(phys) > 1 else 200):
                        stop = ep
                        break
                full_best = min(h for _, h in phys)
                best_at_stop = min(h for e, h in phys if e <= stop)
                deg = best_at_stop / full_best - 1
                dur = durations.get((r["run"], r["bench"], r["seed"]))
                frac = 1 - stop / total_ep
                stops.append(stop)
                if dur and dur == dur:
                    saved.append(100 * frac)
                kept.append(deg <= 5e-4)
                degs.append(deg)
            degs_s = sorted(degs)
            med = degs_s[len(degs_s) // 2]
            stops_s = sorted(stops)
            print(f"{K:>3} {stops_s[len(stops_s)//2]:>9.0f} "
                  f"{(sum(saved)/len(saved) if saved else float('nan')):12.1f}% "
                  f"{sum(kept)}/{len(kept):<8} {sum(d > 0.005 for d in degs):>10} "
                  f"{100*med:8.2f}% {100*max(degs):8.2f}%")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("long_runs"),
         float(sys.argv[2]) if len(sys.argv) > 2 else 60.0)
