#!/usr/bin/env python3
"""候选 mask 的正交性门禁（0 GPU）：新候选与现有 6 个 mask 是否信息重复。

对 sb18 做随机合法 rollout，在若干 step 同时计算现有 reward mask
（reg/hier/df/wire/port）与候选 mask（congestion/iopull/lookahead），
像素级 Spearman 矩阵。判据沿用规则：max|ρ| < 0.8 ⇒ 候选携带新信息，可开臂；
ρ > 0.8 ⇒ 与某现有 mask 重复，淘汰或合并。

用法：
    PYTHONPATH=DREAMPlace/install /usr/bin/python3 script/mask_orthogonality_diag.py \
        --config config/adaptive_global_uniform_ev100.yaml --benchmark superblue18 --steps 40
"""
import argparse
import os
import sys
from types import SimpleNamespace

import numpy as np
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

EXISTING = ["reg", "hier", "df", "wire", "port"]
CANDIDATES = ["congestion", "iopull", "lookahead"]


def rankdata(v):
    order = np.argsort(v, kind="mergesort")
    ranks = np.empty(len(v), dtype=np.float64)
    ranks[order] = np.arange(len(v), dtype=np.float64)
    return ranks


def spearman(a, b):
    ra, rb = rankdata(a) - rankdata(a).mean(), rankdata(b) - rankdata(b).mean()
    denom = np.sqrt((ra * ra).sum() * (rb * rb).sum())
    return float((ra * rb).sum() / denom) if denom > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/adaptive_global_uniform_ev100.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    from problem_instance import ProblemInstance
    from env_utils import create_single_env

    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    cfg["benchmark"] = args.benchmark
    cfg["design_name"] = args.benchmark
    ns = SimpleNamespace(**cfg)
    problem = ProblemInstance(ns, ns.design_name, init=False)
    env = create_single_env(ns, problem)
    rng = np.random.default_rng(args.seed)

    env.reset()
    records = {c: {e: [] for e in EXISTING} for c in CANDIDATES}
    checkpoints = {5, 15, 25, 35, min(args.steps - 1, 55)}
    for t in range(args.steps):
        macro = env.macro_to_place[env.place_idx]
        if t in checkpoints:
            cand_maps = {c: env.mask_functions[c](macro) for c in CANDIDATES}
            exist_maps = {e: env.mask_functions[e](macro) for e in EXISTING}
            for c in CANDIDATES:
                for e in EXISTING:
                    records[c][e].append(
                        spearman(cand_maps[c].reshape(-1), exist_maps[e].reshape(-1)))
        legal = np.flatnonzero(env.masks["pos"] == 0)
        _, _, done, _ = env.step(int(rng.choice(legal)))
        if done:
            break

    print(f"=== {args.benchmark}: {len(checkpoints)} 个 checkpoint 的像素 Spearman（均值）===")
    header = "candidate".ljust(12) + "".join(f"{e:>10}" for e in EXISTING)
    print(header)
    for c in CANDIDATES:
        row = c.ljust(12)
        worst = 0.0
        for e in EXISTING:
            v = float(np.mean(records[c][e])) if records[c][e] else float("nan")
            worst = max(worst, abs(v))
            row += f"{v:>+10.3f}"
        verdict = "PASS (ρ<0.8)" if worst < 0.8 else "FAIL (ρ≥0.8)"
        print(f"{row}   {verdict}")


if __name__ == "__main__":
    main()
