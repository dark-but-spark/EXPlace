#!/usr/bin/env python3
"""Offline replay of proxy-patience early stopping on completed runs.

Rule under test: track the running best of ``scaled_reward`` (the proxy the
triggered-evaluation arm already watches); if it fails to improve by more than
``tol`` (relative) for ``patience`` consecutive episodes, stop training.

For every completed run we then ask:
  - at which episode would the rule have stopped?
  - was the run's true best GP-HPWL (from physical_evaluations.csv) already
    observed by then?  if not, how much best do we lose?
  - how much wall clock would have been saved (duration x episode fraction)?

Sweep patience over {100, 200, 300, 400} episodes.  No third-party deps.
"""

import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

TOL = 1e-3          # relative improvement required to reset patience
PATIENCES = [100, 200, 300, 400]
CHECK_EVERY = 10    # eval_metrics.csv granularity


def load_csv(path, cols):
    rows = []
    try:
        with open(path, newline="") as stream:
            for r in csv.DictReader(stream):
                try:
                    rows.append({c: float(r[c]) for c in cols})
                except (TypeError, ValueError, KeyError):
                    continue
    except FileNotFoundError:
        pass
    return rows


def find_runs(long_runs: Path):
    runs = []
    for marker in sorted(long_runs.glob("*/*/*/seed_*/SUCCESS")):
        task = marker.parent
        out = list(task.glob("output/rl_logs/*/*/"))
        if not out:
            continue
        logdir = out[0]
        metrics = load_csv(logdir / "eval_metrics.csv", ["episode", "scaled_reward"])
        phys = load_csv(logdir / "physical_evaluations.csv", ["episode", "gp_hpwl", "valid"])
        phys = [p for p in phys if p["valid"] == 1 and p["gp_hpwl"] > 0]
        if len(metrics) < 20 or len(phys) < 3:
            continue
        parts = task.relative_to(long_runs).parts
        runs.append({
            "run": parts[0], "bench": parts[2], "seed": parts[3],
            "metrics": metrics, "phys": phys,
        })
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


def replay(metrics, patience, total_ep):
    best = -math.inf
    last_improve = 0
    for row in metrics:
        ep = row["episode"]
        r = row["scaled_reward"]
        if r > best + TOL * max(abs(best), 1e-9):
            best = r
            last_improve = ep
        if ep - last_improve >= patience and ep >= 2 * patience:
            return ep
    return total_ep


def main(long_runs: Path):
    runs = find_runs(long_runs)
    durations = load_durations(long_runs)
    print(f"completed runs with metrics+phys: {len(runs)}")

    by_bench = defaultdict(list)
    for r in runs:
        by_bench[r["bench"]].append(r)

    for bench in sorted(by_bench):
        bruns = by_bench[bench]
        print(f"\n{'=' * 78}\nBENCHMARK {bench} ({len(bruns)} runs)\n{'=' * 78}")
        print(f"{'patience':>9} {'stop@med':>9} {'saved%':>7} {'hours':>6} "
              f"{'best kept':>10} {'lose>0.5%':>10} {'lose>1%':>8} {'deg med':>8}")
        for patience in PATIENCES:
            stops, saved_pct, saved_hours = [], [], []
            kept, deg = [], []
            for r in bruns:
                total_ep = max(m["episode"] for m in r["metrics"])
                stop = replay(r["metrics"], patience, total_ep)
                full_best = min(p["gp_hpwl"] for p in r["phys"])
                before = [p["gp_hpwl"] for p in r["phys"] if p["episode"] <= stop]
                if not before:
                    continue
                best_at_stop = min(before)
                degradation = best_at_stop / full_best - 1.0
                dur = durations.get((r["run"], r["bench"], r["seed"]))
                frac = 1 - stop / total_ep
                stops.append(stop)
                saved_pct.append(100 * frac)
                if dur and dur == dur:
                    saved_hours.append(dur * frac / 3600)
                kept.append(degradation <= 5e-4)
                deg.append(degradation)
            if not deg:
                continue
            deg_sorted = sorted(deg)
            med = deg_sorted[len(deg_sorted) // 2]
            stops_s = sorted(stops)
            print(f"{patience:>9} {stops_s[len(stops_s)//2]:>9.0f} "
                  f"{sum(saved_pct)/len(saved_pct):6.1f}% "
                  f"{sum(saved_hours):6.1f} "
                  f"{sum(kept)}/{len(kept):<8} "
                  f"{sum(d > 0.005 for d in deg):>10} "
                  f"{sum(d > 0.01 for d in deg):>8} "
                  f"{100*med:7.2f}%")

        # detail for the reference patience
        ref = 300
        print(f"\nper-run detail (patience={ref}):")
        print(f"{'run':38} {'stop':>6} {'best_ep':>8} {'deg%':>7}")
        for r in bruns:
            total_ep = max(m["episode"] for m in r["metrics"])
            stop = replay(r["metrics"], ref, total_ep)
            full_best = min(p["gp_hpwl"] for p in r["phys"])
            best_ep = min(r["phys"], key=lambda p: p["gp_hpwl"])["episode"]
            before = [p["gp_hpwl"] for p in r["phys"] if p["episode"] <= stop]
            deg = (min(before) / full_best - 1.0) * 100 if before else float("nan")
            if deg == deg and deg > 0.2:
                print(f"{r['run'] + '/' + r['seed']:38} {stop:6.0f} {best_ep:8.0f} {deg:6.2f}%")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("long_runs"))
