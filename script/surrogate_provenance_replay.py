#!/usr/bin/env python3
"""系数来源审查回放：surrogate 的先验污染有多大？无拟合综合值能不能替代？

三个候选「价值函数」在同一份归档数据上对比（within-run Spearman vs 真实 gp_hpwl）：
  1. LOO surrogate   — 留一 run 拟合（= 现行 A/B 的系数来源方式：含本电路历史）；
  2. LOBO surrogate  — 留一**电路**拟合（sb18 的预测只用其它电路的数据：
                       目标做 per-circuit z-score 消尺度差）⇒ 测「迁移缺口」，
                       若与 LOO 打平 ⇒ 系数不依赖测试电路历史，无作弊成分；
  3. rank 综合值      — 零拟合：每 episode 的 5 个 proxy 各自 run 内取 rank 后平均
                       ⇒ 测「拟合本身值不值」；若打平 ⇒ 用综合值，无任何系数。

每个候选同时报 β=1（纯值）与 β=0.3（混入现行 reward，对照 β=0 基线）。

用法（0 GPU）：
    python3 script/surrogate_provenance_replay.py [long_runs]
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

PROXIES = ["reg", "hier", "df", "wire", "port"]
BETA = 0.3


def rankdata(values):
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=np.float64)
    ranks[order] = np.arange(len(values), dtype=np.float64)
    return ranks


def spearman(a, b):
    ra, rb = rankdata(np.asarray(a, dtype=float)), rankdata(np.asarray(b, dtype=float))
    ra, rb = ra - ra.mean(), rb - rb.mean()
    denom = np.sqrt((ra * ra).sum() * (rb * rb).sum())
    return float((ra * rb).sum() / denom) if denom > 0 else 0.0


def minmax(v):
    v = np.asarray(v, dtype=float)
    lo, hi = v.min(), v.max()
    return (v - lo) / (hi - lo) if hi > lo else v * 0.0


def load_surrogate_rows(path):
    rows = []
    with path.open(newline="") as stream:
        for r in csv.DictReader(stream):
            try:
                ep = float(r["episode"])
                prox = [float(r[k]) for k in PROXIES]
                gp = float(r["gp_hpwl"])
            except (TypeError, ValueError, KeyError):
                continue
            if gp > 0:
                rows.append((ep, prox, gp))
    rows.sort()
    return rows


def load_weight_schedule(path):
    sched = []
    if not path.exists():
        return sched
    with path.open(newline="") as stream:
        for r in csv.DictReader(stream):
            try:
                ep = float(r["episode"])
                w = [float(r[f"weight_{m}"]) for m in PROXIES[:4]]
            except (TypeError, ValueError, KeyError):
                continue
            if int(r.get("updated", 0) or 0) == 1 or not sched:
                sched.append((ep, w))
    sched.sort()
    return sched


def weights_at(sched, ep):
    w = sched[0][1] if sched else [0.45, 0.2, 0.15, 0.15]
    for e, ww in sched:
        if e <= ep:
            w = ww
        else:
            break
    return w


def collect(long_runs):
    runs = defaultdict(dict)
    for surr in sorted(long_runs.glob("*/*/*/seed_*/output/rl_logs/*/*/surrogate_observations.csv")):
        bench = surr.relative_to(long_runs).parts[2]
        key = str(surr.relative_to(long_runs))
        rows = load_surrogate_rows(surr)
        if len(rows) >= 6:
            sched = load_weight_schedule(surr.parent / "reward_weights.csv")
            runs[bench][key] = (rows, sched)
    return runs


def fit_lstsq(entries, zscore_y=False):
    """entries: [(rows, sched)]；返回 (coef5, intercept, y_mean, y_sd)。"""
    X, y = [], []
    for rows, _ in entries:
        for ep, prox, gp in rows:
            X.append(prox)
            y.append(gp)
    X = np.array(X)
    y = np.array(y)
    ym, ys = (float(y.mean()), float(y.std())) if zscore_y else (0.0, 1.0)
    yz = (y - ym) / (ys if ys > 0 else 1.0)
    F = np.column_stack([X, np.ones(len(X))])
    beta, *_ = np.linalg.lstsq(F, yz, rcond=None)
    return beta[:-1], beta[-1], ym, ys


def main(root):
    runs = collect(Path(root))
    benches = sorted(runs)
    for bench in benches:
        entries = list(runs[bench].items())
        if len(entries) < 3:
            continue
        others = [v for b in benches if b != bench for v in runs[b].values()]
        res = {"loo": [], "lobo": [], "comp": [],
               "loo_mix": [], "lobo_mix": [], "comp_mix": [], "base": []}
        for i, (key, (rows, sched)) in enumerate(entries):
            train = [v for j, (_, v) in enumerate(entries) if j != i]
            c5, ci, _, _ = fit_lstsq(train)
            loo = np.array([np.dot(c5, p) + ci for _, p, _ in rows])
            if len(others) >= 1:
                c5b, cib, ym, ys = fit_lstsq(others, zscore_y=True)
                lobo = np.array([np.dot(c5b, p) + cib for _, p, _ in rows])
            else:
                lobo = None
            prox = np.array([p for _, p, _ in rows])
            comp = np.mean([rankdata(prox[:, k]) for k in range(len(PROXIES))], axis=0)
            eps = np.array([e for e, _, _ in rows])
            gp = np.array([g for _, _, g in rows])
            w = np.array([weights_at(sched, e) for e in eps])
            proxy_sum = (prox[:, :4] * w).sum(axis=1) + prox[:, 4] * 0.05
            res["base"].append(spearman(proxy_sum, gp))
            res["loo"].append(spearman(loo, gp))
            res["comp"].append(spearman(comp, gp))
            res["loo_mix"].append(spearman(0.7 * minmax(proxy_sum) + BETA * minmax(loo), gp))
            res["comp_mix"].append(spearman(0.7 * minmax(proxy_sum) + BETA * minmax(comp), gp))
            if lobo is not None:
                res["lobo"].append(spearman(lobo, gp))
                res["lobo_mix"].append(spearman(0.7 * minmax(proxy_sum) + BETA * minmax(lobo), gp))
        print(f"\n===== {bench}: n={len(entries)} runs =====")
        print(f"  现行 reward (β=0 基线):              {np.mean(res['base']):+.3f}")
        for name, label in (("loo", "LOO surrogate"), ("lobo", "LOBO surrogate"),
                            ("comp", "rank 综合值")):
            if res[name]:
                mix = res[f"{name}_mix"]
                print(f"  {label:18s}: 纯值 {np.mean(res[name]):+.3f} | "
                      f"β=0.3 混合 {np.mean(mix):+.3f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "long_runs")
