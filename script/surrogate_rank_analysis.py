#!/usr/bin/env python3
"""Validate whether proxy costs can predict PPA *ranking* (surrogate-lite).

Aggregates every ``surrogate_observations.csv`` under long_runs/ (each row:
episode, reg, hier, df, wire, port, gp_hpwl, tns, wns), then:

1. Univariate Spearman per proxy vs each PPA (pooled per benchmark) -- baseline.
2. Leave-one-run-out CV for three predictors:
     M0: single proxy (df)                     -- the current best heuristic
     M1: OLS on raw proxy features
     M2: OLS on rank-transformed features + episode (fraction of run)
   Metrics:
     - within-run Spearman (the checkpoint-ranking use case)
     - pooled CV Spearman per benchmark (cross-run comparison use case)

No pandas/sklearn: csv + numpy + scipy only.
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

PROXIES = ["reg", "hier", "df", "wire", "port"]
PPAS = ["gp_hpwl", "tns", "wns"]


def load_rows(long_runs: Path):
    runs = {}
    for path in sorted(long_runs.glob("*/*/*/seed_*/output/rl_logs/*/*/surrogate_observations.csv")):
        rel = path.relative_to(long_runs).parts
        run_root = rel[0]
        benchmark = rel[2]
        seed = rel[3].removeprefix("seed_")
        rows = []
        with path.open(newline="") as stream:
            for r in csv.DictReader(stream):
                try:
                    row = {k: float(r[k]) for k in ["episode"] + PROXIES + PPAS}
                except (TypeError, ValueError):
                    continue
                if row["gp_hpwl"] <= 0 or not np.isfinite(row["gp_hpwl"]):
                    continue
                rows.append(row)
        if len(rows) >= 3:
            runs[(run_root, benchmark, seed)] = rows
    return runs


def rank(x):
    return stats.rankdata(x) / len(x)


def fit_ols(X, y):
    X1 = np.column_stack([X, np.ones(len(X))])
    beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
    return beta


def predict_ols(beta, X):
    X1 = np.column_stack([X, np.ones(len(X))])
    return X1 @ beta


def features(rows, mode):
    ep = np.array([r["episode"] for r in rows], dtype=float)
    ep_frac = ep / max(ep.max(), 1.0)
    X = np.column_stack([[r[p] for r in rows] for p in PROXIES])
    if mode == "raw":
        return np.column_stack([X, ep_frac])
    if mode == "rank":
        cols = [rank(X[:, i]) for i in range(X.shape[1])]
        return np.column_stack(cols + [ep_frac])
    raise ValueError(mode)


def spearman(a, b):
    if len(a) < 3 or np.ptp(a) <= 1e-12 or np.ptp(b) <= 1e-12:
        return float("nan")
    return stats.spearmanr(a, b).statistic


def main(long_runs: Path):
    runs = load_rows(long_runs)
    n_rows = sum(len(v) for v in runs.values())
    benches = defaultdict(int)
    for (_, b, _), rows in runs.items():
        benches[b] += len(rows)
    print(f"runs={len(runs)}  rows={n_rows}  per-benchmark={dict(benches)}")

    for bench in sorted(benches):
        keys = [k for k in runs if k[1] == bench]
        if len(keys) < 5:
            continue
        print(f"\n{'=' * 70}\nBENCHMARK {bench}  ({len(keys)} runs)\n{'=' * 70}")

        all_rows = [r for k in keys for r in runs[k]]
        print("\n-- univariate Spearman (pooled) --")
        print(f"{'proxy':6} " + " ".join(f"{p:>10}" for p in PPAS))
        for p in PROXIES:
            x = np.array([r[p] for r in all_rows])
            vals = []
            for ppa in PPAS:
                y = np.array([r[ppa] for r in all_rows])
                vals.append(spearman(x, y))
            print(f"{p:6} " + " ".join(f"{v:10.3f}" for v in vals))

        for target in PPAS:
            print(f"\n-- leave-one-run-out CV, target={target} --")
            results = defaultdict(lambda: {"within": [], "pred": [], "true": []})
            for held in keys:
                train_keys = [k for k in keys if k != held]
                tr = [r for k in train_keys for r in runs[k]]
                te = runs[held]
                ytr = np.array([r[target] for r in tr])
                yte = np.array([r[target] for r in te])

                preds = {}
                preds["M0_df"] = np.array([r["df"] for r in te])
                for name, mode in [("M1_rawOLS", "raw"), ("M2_rankOLS", "rank")]:
                    beta = fit_ols(features(tr, mode), ytr)
                    preds[name] = predict_ols(beta, features(te, mode))

                for name, p in preds.items():
                    results[name]["within"].append(spearman(p, yte))
                    results[name]["pred"].extend(p)
                    results[name]["true"].extend(yte)

            print(f"{'model':10} {'within-run median':>18} {'within-run mean':>16} {'pooled CV':>10}")
            for name, res in results.items():
                w = np.array(res["within"])
                w = w[~np.isnan(w)]
                pooled = spearman(np.array(res["pred"]), np.array(res["true"]))
                print(f"{name:10} {np.median(w):18.3f} {np.mean(w):16.3f} {pooled:10.3f}")

        # best-checkpoint identification: does argmin(pred) capture the true best?
        print("\n-- best-checkpoint recall (rank model M2, target=gp_hpwl) --")
        hits = []
        for held in keys:
            train_keys = [k for k in keys if k != held]
            tr = [r for k in train_keys for r in runs[k]]
            te = runs[held]
            ytr = np.array([r["gp_hpwl"] for r in tr])
            yte = np.array([r["gp_hpwl"] for r in te])
            beta = fit_ols(features(tr, "rank"), ytr)
            p = predict_ols(beta, features(te, "rank"))
            order = np.argsort(p)
            true_best = float(np.min(yte))
            hits.append(min(float(yte[i]) for i in order[:3]) / true_best)
        hits = np.array(hits)
        print(f"best among predicted-top3 / true best: median={np.median(hits):.4f} "
              f"mean={np.mean(hits):.4f}  (1.000 = perfect)")


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("long_runs")
    main(root)
