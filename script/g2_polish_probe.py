#!/usr/bin/env python3
"""G2 探针：真 oracle（gp_hpwl）局部搜索的空间平不平。

回答的问题（RollPlace/C2FPlace 文献支持的「终局抛光」是否值得做）：
对一份归档 best 布局随机试 K 个单宏平移候选（合法性检查），每个候选直接跑
evaluate() 量真实 gp_hpwl，看 Δgp 的分布：
  * 全部 |Δ| < ~1M ⇒ best 布局在单宏平移 move class 下已平坦 ⇒ 关闭抛光线；
  * 出现 −5M 级的改进 ⇒ hill-climb 有肉 ⇒ 值得做完整 G2。

用法（服务器，~20 分钟/电路）：
    CUDA_VISIBLE_DEVICES=3 python3 script/g2_polish_probe.py \
        --benchmark superblue18 --candidates 10 --out /tmp/g2_probe
"""
import argparse
import glob
import json
import os
import sys
from types import SimpleNamespace

import numpy as np
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))


def build_args(cfg_path, benchmark, use_cuda=True):
    cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
    cfg.setdefault("use_timer_for_evaluation", True)
    cfg.setdefault("use_dmp_for_evaluation", True)
    cfg["benchmark"] = benchmark
    cfg["design_name"] = benchmark
    cfg["use_cuda"] = bool(use_cuda)
    cfg.setdefault("halo", 0)
    cfg.setdefault("log_dir", "/tmp")
    return SimpleNamespace(**cfg)


def find_layout(bench, tag="best_gp_hpwl"):
    pat = f"long_runs/*/*/{bench}/seed_*/*/rl_logs/{bench}/*/placement/{tag}_macro_pos.pt"
    hits = sorted(glob.glob(pat))
    if not hits:
        return None, None
    import torch as th
    return th.load(hits[0], map_location="cpu", weights_only=False), hits[0]


def legal(rects, m, nx, ny, grid):
    _, _, sx, sy = rects[m]
    if nx < 0 or ny < 0 or nx + sx > grid or ny + sy > grid:
        return False
    for mm, (ox, oy, osx, osy) in rects.items():
        if mm == m:
            continue
        if nx < ox + osx and ox < nx + sx and ny < oy + osy and oy < ny + sy:
            return False
    return True


def gen_candidates(pos, k, grid, lo=5, hi=15, seed=0):
    rng = np.random.default_rng(seed)
    rects = {m: tuple(float(v) for v in vals) for m, vals in pos.items()}
    names = list(rects)
    out = []
    tries = 0
    while len(out) < k and tries < 200:
        tries += 1
        m = names[rng.integers(len(names))]
        _, _, sx, sy = rects[m]
        dx = int(rng.integers(lo, hi + 1)) * (1 if rng.random() < 0.5 else -1)
        dy = int(rng.integers(lo, hi + 1)) * (1 if rng.random() < 0.5 else -1)
        x, y, _, _ = rects[m]
        nx, ny = round(x + dx), round(y + dy)
        if legal(rects, m, nx, ny, grid):
            trial = dict(rects)
            trial[m] = (float(nx), float(ny), sx, sy)
            out.append((m, dx, dy, trial))
    return rects, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/adaptive_global_uniform_ev100.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--layout-tag", default="best_gp_hpwl")
    ap.add_argument("--candidates", type=int, default=10)
    ap.add_argument("--grid", type=int, default=224)
    ap.add_argument("--out", default="/tmp/g2_probe")
    ap.add_argument("--cpu", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    import torch as th
    from problem_instance import ProblemInstance

    layout, path = find_layout(args.benchmark, args.layout_tag)
    if layout is None:
        raise SystemExit(f"no {args.layout_tag}_macro_pos.pt for {args.benchmark}")
    if isinstance(layout, dict) and "macro_pos" in layout:
        layout = layout["macro_pos"]
    env = th.load(os.path.join("preprocessed_data", f"{args.benchmark}.pt"),
                  map_location="cpu", weights_only=False)
    env_pos = env.get("macro_pos") or env.get("macro_pos_prototype") or {}
    pos = {m: tuple(float(v) for v in vals) for m, vals in layout.items() if m in env_pos}
    print(f"[g2] {args.benchmark}: {len(pos)} macros from {os.path.basename(path)}")

    base_rects, cands = gen_candidates(pos, args.candidates, args.grid)
    print(f"[g2] {len(cands)} 个合法候选（±5~15 格单宏平移）")

    a = build_args(args.config, args.benchmark, use_cuda=not args.cpu)
    problem = ProblemInstance(a, args.benchmark, init=True)
    gp0, tns0, wns0 = problem.evaluate(pos)
    print(f"[g2] baseline: gp_hpwl={gp0/1e6:.3f}M tns={tns0:.2f} wns={wns0:.2f}")

    rows = []
    for i, (m, dx, dy, trial) in enumerate(cands):
        gp, tns, wns = problem.evaluate(trial)
        d = gp - gp0
        rows.append({"i": i, "macro": m, "dx": dx, "dy": dy,
                     "gp_hpwl": gp, "delta": d, "tns": tns, "wns": wns})
        print(f"[g2] cand {i}: {m} ({dx:+d},{dy:+d}) gp={gp/1e6:.3f}M Δ={d/1e6:+.3f}M")

    deltas = [r["delta"] for r in rows]
    report = {
        "benchmark": args.benchmark, "layout": path,
        "baseline_gp": gp0, "candidates": rows,
        "delta_min": min(deltas) if deltas else None,
        "delta_max": max(deltas) if deltas else None,
        "delta_mean": float(np.mean(deltas)) if deltas else None,
    }
    out = os.path.join(args.out, f"{args.benchmark}_g2_probe.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"[g2] Δ 分布: min {min(deltas)/1e6:+.3f}M / mean {np.mean(deltas)/1e6:+.3f}M / "
          f"max {max(deltas)/1e6:+.3f}M")
    print(f"[g2] wrote {out}")


if __name__ == "__main__":
    main()
