#!/usr/bin/env python3
"""Fit per-benchmark raw-OLS surrogate coefficients for the triggered
evaluation surrogate mode (gp_hpwl ~ intercept + sum coef_i * feature_i).

Features: [reg, hier, df, wire, port, episode_fraction].
Prints YAML-ready coefficient blocks per benchmark.
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

PROXIES = ["reg", "hier", "df", "wire", "port"]


def main(long_runs: Path):
    rows_by_bench = defaultdict(list)
    for path in sorted(long_runs.glob("*/*/*/seed_*/output/rl_logs/*/*/surrogate_observations.csv")):
        bench = path.relative_to(long_runs).parts[2]
        with path.open(newline="") as stream:
            for r in csv.DictReader(stream):
                try:
                    vals = [float(r[k]) for k in ["episode"] + PROXIES + ["gp_hpwl"]]
                except (TypeError, ValueError, KeyError):
                    continue
                if vals[-1] <= 0:
                    continue
                rows_by_bench[bench].append(vals)

    for bench in sorted(rows_by_bench):
        rows = rows_by_bench[bench]
        if len(rows) < 50:
            continue
        ep = np.array([r[0] for r in rows])
        X = np.array([r[1:6] for r in rows])
        ep_frac = ep / max(ep.max(), 1.0)
        F = np.column_stack([X, ep_frac, np.ones(len(rows))])
        y = np.array([r[6] for r in rows])
        beta, *_ = np.linalg.lstsq(F, y, rcond=None)
        pred = F @ beta
        ss = 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)
        print(f"benchmark: {bench}   n={len(rows)}  R2={ss:.3f}")
        print("  coef: [" + ", ".join(f"{b:.6e}" for b in beta[:6]) + "]")
        print(f"  intercept: {beta[6]:.6e}")
        # reward_surrogate_mix 用的无 ep_frac 版本（5 proxies + intercept，同一行打印）
        F2 = np.column_stack([X, np.ones(len(rows))])
        beta2, *_ = np.linalg.lstsq(F2, y, rcond=None)
        pred2 = F2 @ beta2
        ss2 = 1 - np.sum((y - pred2) ** 2) / np.sum((y - y.mean()) ** 2)
        print(f"  no-ep-frac R2={ss2:.3f}")
        print("  reward_surrogate_coef: [" + ", ".join(f"{b:.6e}" for b in beta2) + "]")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("long_runs"))
