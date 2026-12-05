#!/usr/bin/env python3
"""回放验证：surrogate 预测混进终局奖励，能否让 reward 的排序更接近真实 gp_hpwl。

回答的问题（B 方案门禁，0 GPU）：若终局奖励改为
    cost(β) = (1−β)·norm(proxy_weighted_sum) + β·norm(surrogate_pred)
则 cost 与真实 gp_hpwl 的 within-run Spearman 是否随 β 改善？
β=0 是现状（纯 proxy 加权和当 reward）。

细节：
  * surrogate_pred 用**留一 run**拟合（同 bench 其它 run 的 surrogate_observations
    训练线性模型 gp ~ proxies + episode_fraction），避免 in-sample 自嗨；
  * proxy_weighted_sum 用 reward_weights.csv 里该 episode 实际生效的权重（asof 对齐），
    fixed run 自然退化为常数权重；
  * norm = 在 run 内 min-max 归一化（模拟 reward_scaling）；
  * 观测点 = 物理评估点（每 run 15~30 个），排序只在评估点上算——这是可测样本，
    比全 episode 少，但 gp 真值只有这里有。

用法（服务器，0 GPU）：
    python3 script/surrogate_reward_mix_replay.py [long_runs]
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

PROXIES = ["reg", "hier", "df", "wire", "port"]
BETAS = [0.0, 0.1, 0.3, 0.5, 1.0]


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
    """reward_weights.csv -> [(episode, w4)]，只保留 updated=1 的行。"""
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


def fit_and_predict(train_runs, test_rows):
    """留一 run：用其它 run 拟合 gp ~ proxies + ep_frac，预测本 run 的 eval 点。"""
    eps_all = np.concatenate([[r[0] for r in rows] for rows, _ in train_runs])
    ep_max = max(eps_all.max(), 1.0)
    X, y = [], []
    for rows, _ in train_runs:
        for ep, prox, gp in rows:
            X.append(prox + [ep / ep_max, 1.0])
            y.append(gp)
    beta, *_ = np.linalg.lstsq(np.array(X), np.array(y), rcond=None)
    pred = []
    for ep, prox, _ in test_rows:
        pred.append(float(np.dot(beta, prox + [ep / ep_max, 1.0])))
    return np.array(pred)


def main(root):
    runs = collect(Path(root))
    for bench in sorted(runs):
        entries = list(runs[bench].items())
        if len(entries) < 3:
            continue
        beta_rhos = {b: [] for b in BETAS}
        for i, (key, (rows, sched)) in enumerate(entries):
            train = [v for j, (_, v) in enumerate(entries) if j != i]
            pred = fit_and_predict(train, rows)
            eps = np.array([r[0] for r in rows])
            prox = np.array([r[1] for r in rows])
            gp = np.array([r[2] for r in rows])
            w = np.array([weights_at(sched, e) for e in eps])
            proxy_sum = (prox[:, :4] * w).sum(axis=1) + prox[:, 4] * 0.05
            for b in BETAS:
                cost = (1 - b) * minmax(proxy_sum) + b * minmax(pred)
                beta_rhos[b].append(spearman(cost, gp))
        print(f"\n===== {bench}: n={len(entries)} runs =====")
        for b in BETAS:
            vals = beta_rhos[b]
            print(f"  β={b:.1f}: within-run Spearman(cost, gp) mean {np.mean(vals):+.3f}"
                  f"  sd {np.std(vals):.3f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "long_runs")
