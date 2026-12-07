#!/usr/bin/env python3
"""Warm-start 评估松弛的等效验证（三层协议第 ② 层：pointwise）。

链式场景（模拟抛光/周期评估）：v0 = 归档 best 布局，v_i = v_{i-1} + 1 个随机合法平移。
  * 链 A（cold）：每个 v_i 都从 _initialize_position 冷启动评估；
  * 链 B（warm）：v0 冷启动，v_i 从上一次解 warm-start 评估。
判定：逐变体 Δgp(warm−cold) 的分布；|Δ| ≤ ~0.1M（同进程噪声底 0.036M 的数倍内）
⇒ warm 评估与 cold 等效，可用于抛光/周期评估；同时报告两链的耗时比。

用法（服务器，~15 分钟）：
    PYTHONPATH=DREAMPlace/install CUDA_VISIBLE_DEVICES=3 \
      python3 script/warm_eval_check.py --benchmark superblue18 --variants 8
"""
import argparse
import glob
import json
import os
import sys
import time
from types import SimpleNamespace

import numpy as np
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))


def build_args(cfg_path, benchmark):
    cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
    cfg.setdefault("use_timer_for_evaluation", False)
    cfg.setdefault("use_dmp_for_evaluation", True)
    cfg["benchmark"] = benchmark
    cfg["design_name"] = benchmark
    cfg["use_cuda"] = True
    cfg.setdefault("halo", 0)
    cfg.setdefault("log_dir", "/tmp")
    return SimpleNamespace(**cfg)


def find_layout(bench, tag="best_gp_hpwl"):
    pat = f"long_runs/*/*/{bench}/seed_*/*/rl_logs/{bench}/*/placement/{tag}_macro_pos.pt"
    hits = sorted(glob.glob(pat))
    import torch as th
    return th.load(hits[0], map_location="cpu", weights_only=False), hits[0]


def legal(rects, m, nx, ny, grid):
    _, _, sx, sy = rects[m]
    sx, sy = int(round(sx)), int(round(sy))
    if nx < 0 or ny < 0 or nx + sx > grid or ny + sy > grid:
        return False
    for mm, (ox, oy, osx, osy) in rects.items():
        if mm == m:
            continue
        ox, oy, osx, osy = int(round(ox)), int(round(oy)), int(round(osx)), int(round(osy))
        if nx < ox + osx and ox < nx + sx and ny < oy + osy and oy < ny + sy:
            return False
    return True


def make_variants(pos, k, grid, seed=0):
    rng = np.random.default_rng(seed)
    rects = {m: tuple(float(v) for v in vals) for m, vals in pos.items()}
    names = list(rects)
    variants = [dict(rects)]
    cur = dict(rects)
    for _ in range(k):
        for _try in range(200):
            m = names[rng.integers(len(names))]
            x, y, sx, sy = cur[m]
            dx = int(rng.integers(5, 16)) * (1 if rng.random() < 0.5 else -1)
            dy = int(rng.integers(5, 16)) * (1 if rng.random() < 0.5 else -1)
            nx, ny = round(x + dx), round(y + dy)
            if legal(cur, m, nx, ny, grid):
                cur = dict(cur)
                cur[m] = (float(nx), float(ny), sx, sy)
                break
        variants.append(dict(cur))
    return variants


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/adaptive_global_uniform_ev100.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--variants", type=int, default=8)
    ap.add_argument("--grid", type=int, default=224)
    ap.add_argument("--out", default="/tmp/warm_eval")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    import torch as th
    from problem_instance import ProblemInstance

    layout, path = find_layout(args.benchmark)
    if isinstance(layout, dict) and "macro_pos" in layout:
        layout = layout["macro_pos"]
    env = th.load(os.path.join("preprocessed_data", f"{args.benchmark}.pt"),
                  map_location="cpu", weights_only=False)
    env_pos = env.get("macro_pos") or env.get("macro_pos_prototype") or {}
    pos = {m: tuple(float(v) for v in vals) for m, vals in layout.items() if m in env_pos}
    variants = make_variants(pos, args.variants, args.grid)
    print(f"[warm] {args.benchmark}: {len(pos)} macros, {len(variants)} 个链式变体", flush=True)

    a = build_args(args.config, args.benchmark)
    problem = ProblemInstance(a, args.benchmark, init=True)

    cold, warm = [], []
    for i, v in enumerate(variants):
        t0 = time.perf_counter()
        gp, _, _ = problem.evaluate(v, warm=False)
        dt = time.perf_counter() - t0
        cold.append({"i": i, "gp": gp, "time": dt})
        print(f"[warm] cold  v{i}: gp={gp/1e6:.3f}M  {dt:.1f}s", flush=True)
    for i, v in enumerate(variants):
        t0 = time.perf_counter()
        gp, _, _ = problem.evaluate(v, warm=(i > 0))
        dt = time.perf_counter() - t0
        warm.append({"i": i, "gp": gp, "time": dt})
        print(f"[warm] warm  v{i}: gp={gp/1e6:.3f}M  {dt:.1f}s", flush=True)

    rows = []
    for c, w in zip(cold, warm):
        rows.append({"i": c["i"], "gp_cold": c["gp"], "gp_warm": w["gp"],
                     "delta": w["gp"] - c["gp"], "t_cold": c["time"], "t_warm": w["time"]})
    deltas = [r["delta"] for r in rows[1:]]
    t_cold = sum(r["t_cold"] for r in rows)
    t_warm = sum(r["t_warm"] for r in rows)
    print(f"[warm] Δgp 分布: min {min(deltas)/1e6:+.3f}M / mean {np.mean(deltas)/1e6:+.3f}M / "
          f"max {max(deltas)/1e6:+.3f}M", flush=True)
    print(f"[warm] 总耗时: cold {t_cold:.1f}s vs warm {t_warm:.1f}s "
          f"(×{t_cold/max(t_warm,1e-9):.2f})", flush=True)
    out = os.path.join(args.out, f"{args.benchmark}_warm_eval_check.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"benchmark": args.benchmark, "layout": path, "rows": rows,
                   "delta_min": min(deltas), "delta_max": max(deltas),
                   "delta_mean": float(np.mean(deltas)),
                   "time_cold": t_cold, "time_warm": t_warm},
                  fh, ensure_ascii=False, indent=1)
    print(f"[warm] wrote {out}", flush=True)


if __name__ == "__main__":
    main()
