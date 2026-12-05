#!/usr/bin/env python3
"""离线拟合：内层 PPO 信号能否增强 surrogate 触发器的 proxy→gp_hpwl 预测。

背景：触发式评估的 surrogate 目前是纯线性模型
（gp_hpwl ~ reg + hier + df + wire + port + episode_fraction，
`script/fit_surrogate_coef.py`）。ppo_stats.csv 落地后，每个物理评估点都能
对齐到它之前最近一次 PPO 更新（episode ≤ 评估点），于是可以问：
加入内层特征（entropy / kl_abs / clip_frac / adv_std / adv_absmean / critic_ev /
action_loss / value_loss）后，留一 run 交叉验证的排序能力是升是降？

用法（服务器，0 GPU）：
    python3 script/fit_surrogate_inner.py [long_runs]
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

PROXIES = ["reg", "hier", "df", "wire", "port"]
INNER = ["entropy", "kl_abs", "clip_frac", "adv_std", "adv_absmean",
         "critic_ev", "action_loss", "value_loss"]


def rankdata(values):
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=np.float64)
    ranks[order] = np.arange(len(values), dtype=np.float64)
    return ranks


def spearman(a, b):
    ra, rb = rankdata(np.asarray(a)), rankdata(np.asarray(b))
    ra, rb = ra - ra.mean(), rb - rb.mean()
    denom = np.sqrt((ra * ra).sum() * (rb * rb).sum())
    return float((ra * rb).sum() / denom) if denom > 0 else 0.0


def load_ppo_stats(path):
    rows = []
    with path.open(newline="") as stream:
        for r in csv.DictReader(stream):
            try:
                rows.append((float(r["episode"]),
                             [float(r[k]) for k in INNER]))
            except (TypeError, ValueError, KeyError):
                continue
    rows.sort()
    return rows


def asof(stats, episode):
    """最近一次 episode <= 评估点 的 PPO 更新特征。"""
    best = None
    for ep, feats in stats:
        if ep <= episode:
            best = feats
        else:
            break
    return best


def collect(long_runs):
    """返回 {bench: [(run_key, episodes, X_proxy, X_inner, y_gp)]}"""
    runs = defaultdict(list)
    for surr in sorted(long_runs.glob("*/*/*/seed_*/output/rl_logs/*/*/surrogate_observations.csv")):
        ts_dir = surr.parent
        ppo = ts_dir / "ppo_stats.csv"
        if not ppo.exists():
            continue
        stats = load_ppo_stats(ppo)
        if not stats:
            continue
        bench = surr.relative_to(long_runs).parts[2]
        run_key = str(surr.relative_to(long_runs))
        eps, xp, xi, y = [], [], [], []
        with surr.open(newline="") as stream:
            for r in csv.DictReader(stream):
                try:
                    ep = float(r["episode"])
                    prox = [float(r[k]) for k in PROXIES]
                    gp = float(r["gp_hpwl"])
                except (TypeError, ValueError, KeyError):
                    continue
                if gp <= 0:
                    continue
                inner = asof(stats, ep)
                if inner is None:
                    continue
                eps.append(ep)
                xp.append(prox)
                xi.append(inner)
                y.append(gp)
        if len(y) >= 4:
            runs[bench].append((run_key, np.array(eps), np.array(xp),
                                np.array(xi), np.array(y)))
    return runs


def loo_spearman(entries, use_inner):
    """留一 run CV：拟合其它 run、预测被留 run 的 gp_hpwl，算 within-run Spearman。"""
    rhos = []
    for i in range(len(entries)):
        test = entries[i]
        train = [e for j, e in enumerate(entries) if j != i]
        if not train:
            continue
        def build(eps, xp, xi):
            frac = eps / max(eps.max(), 1.0)
            feats = [xp, frac[:, None]]
            if use_inner:
                feats.append(xi)
            feats.append(np.ones((len(eps), 1)))
            return np.column_stack(feats)
        F_tr = np.row_stack([build(e[1], e[2], e[3]) for e in train])
        y_tr = np.concatenate([e[4] for e in train])
        beta, *_ = np.linalg.lstsq(F_tr, y_tr, rcond=None)
        F_te = build(test[1], test[2], test[3])
        pred = F_te @ beta
        rhos.append(spearman(pred, test[4]))
    return rhos


def delta_spearman(entries, use_inner):
    """预测 run 内相邻评估点的 Δgp（触发器真正要判的"是否改善"）。"""
    rhos = []
    for entry in entries:
        _, eps, xp, xi, y = entry
        if len(y) < 5:
            continue
        frac = eps[1:] / max(eps.max(), 1.0)
        feats = [xp[1:], frac[:, None]]
        if use_inner:
            feats.append(xi[1:])
        feats.append(np.ones((len(eps) - 1, 1)))
        F = np.column_stack(feats)
        dy = np.diff(y)
        beta, *_ = np.linalg.lstsq(F, dy, rcond=None)
        rhos.append(spearman(F @ beta, dy))
    return rhos


def main(long_runs):
    runs = collect(long_runs)
    for bench in sorted(runs):
        entries = runs[bench]
        print(f"\n===== {bench}: {len(entries)} runs with ppo_stats =====")
        base_rhos = loo_spearman(entries, use_inner=False)
        aug_rhos = loo_spearman(entries, use_inner=True)
        print(f"  leave-one-run-out within-run Spearman (gp_hpwl 排序):")
        print(f"    baseline (proxies+frac): mean {np.mean(base_rhos):+.3f}  "
              f"per-run {['%+.2f' % r for r in base_rhos]}")
        print(f"    +inner  (8 PPO 特征):    mean {np.mean(aug_rhos):+.3f}  "
              f"per-run {['%+.2f' % r for r in aug_rhos]}")
        base_d = delta_spearman(entries, use_inner=False)
        aug_d = delta_spearman(entries, use_inner=True)
        if base_d:
            print(f"  in-sample Δgp 排序 (参考，触发判据的代理):")
            print(f"    baseline: mean {np.mean(base_d):+.3f} | +inner: mean {np.mean(aug_d):+.3f}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("long_runs"))
