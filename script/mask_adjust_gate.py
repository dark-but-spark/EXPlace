#!/usr/bin/env python3
"""门禁：按 mask 分数做终局调整（WireMask-BBO 的 proxy 变体）有多少余量。

回答两个问题：
  1. RL 逐步构造的最终布局，在「联合 mask 目标」（每个宏的掩码值、其余宏固定）
     下还有多少余量？（若 ≈0，说明逐步构造已逼近该目标的最优，调整无肉）
  2. 这点余量传到 gp_hpwl（含 std cell）是多少？（proxy→真值传导的第 N 次检验）

方法：
  * 用归档 best 布局重建放置状态（pin 表、占用图）；
  * 逐宏：把其余宏视为已放，算该宏的加权掩码图（reg/hier/df/wire/port，
    系数 = 方向库 sb18 收敛方向 [.165/.189/.394/.201] + port .05），
    在合法位置里找掩码值更低的候选，keep-best；
  * 报告掩码目标 Δ（余量）与原布局/调整后布局的 evaluate()（gp_hpwl 真值 Δ）。

用法（服务器，~20 分钟）：
    PYTHONPATH=DREAMPlace/install CUDA_VISIBLE_DEVICES=3 \
      python3 script/mask_adjust_gate.py --benchmark superblue18 --out /tmp/mask_adjust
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

DEFAULT_WEIGHTS = {"reg": 0.165, "hier": 0.189, "df": 0.394, "wire": 0.201, "port": 0.05}


def build_args(cfg_path, benchmark, use_cuda=True):
    cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
    cfg.setdefault("use_timer_for_evaluation", False)
    cfg.setdefault("use_dmp_for_evaluation", True)
    cfg["benchmark"] = benchmark
    cfg["design_name"] = benchmark
    cfg["use_cuda"] = bool(use_cuda)
    cfg.setdefault("halo", 0)
    cfg.setdefault("log_dir", "/tmp")
    cfg.setdefault("regularity_sign", 1.0)
    return SimpleNamespace(**cfg)


def find_layout(bench, tag="best_gp_hpwl"):
    pat = f"long_runs/*/*/{bench}/seed_*/*/rl_logs/{bench}/*/placement/{tag}_macro_pos.pt"
    hits = sorted(glob.glob(pat))
    if not hits:
        return None, None
    import torch as th
    return th.load(hits[0], map_location="cpu", weights_only=False), hits[0]


def legal_at(rects, m, nx, ny, grid):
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


def weighted_mask(env, macro, weights):
    """其余宏固定，对 macro 计算加权掩码图（联合目标的分量）。"""
    total = None
    for name in ("reg", "hier", "df", "wire", "port"):
        m = env.mask_functions[name](macro)
        mx = float(np.abs(m).max())
        if mx > 0:
            m = m / mx
        total = weights[name] * m if total is None else total + weights[name] * m
    return total


def set_placed_env(env, rects, skip=None):
    """把除 skip 外的宏按 rects 重建为已放集合（占用 + 引脚表）。"""
    env.macro_placed = [m for m in rects if m != skip]
    env._occupied.fill(False)
    env.reset_net_to_macro()
    for m in env.macro_placed:
        x, y, sx, sy = rects[m]
        x, y, sx, sy = int(round(x)), int(round(y)), int(round(sx)), int(round(sy))
        env._occupied[x:x + sx, y:y + sy] = True
        for net_name in env.node_to_net_dict.get(m, []):
            if net_name in env.net_to_macro:
                pin_x = round((x * env.ratio_x + env.node_info[m]['x'] / 2 +
                               env.net_info[net_name]['nodes'][m]['x_offset']) / env.ratio_x)
                pin_y = round((y * env.ratio_y + env.node_info[m]['y'] / 2 +
                               env.net_info[net_name]['nodes'][m]['y_offset']) / env.ratio_y)
                env.net_to_macro[net_name][m] = (pin_x, pin_y)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/adaptive_global_uniform_ev100.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--layout-tag", default="best_gp_hpwl")
    ap.add_argument("--candidates-per-macro", type=int, default=16)
    ap.add_argument("--grid", type=int, default=224)
    ap.add_argument("--out", default="/tmp/mask_adjust")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    import torch as th
    from problem_instance import ProblemInstance
    from env_utils import create_single_env

    env_data = th.load(os.path.join("preprocessed_data", f"{args.benchmark}.pt"),
                       map_location="cpu", weights_only=False)
    layout, path = find_layout(args.benchmark, args.layout_tag)
    if layout is None:
        raise SystemExit(f"no {args.layout_tag}_macro_pos.pt for {args.benchmark}")
    if isinstance(layout, dict) and "macro_pos" in layout:
        layout = layout["macro_pos"]
    env_pos = env_data.get("macro_pos") or env_data.get("macro_pos_prototype") or {}
    rects = {m: tuple(float(v) for v in vals) for m, vals in layout.items() if m in env_pos}
    print(f"[gate] {args.benchmark}: {len(rects)} macros from {os.path.basename(path)}", flush=True)

    a = build_args(args.config, args.benchmark)
    problem = ProblemInstance(a, args.benchmark, init=False)
    env = create_single_env(a, problem)
    env.macro_pos = {m: (int(round(v[0])), int(round(v[1])),
                         int(round(v[2])), int(round(v[3])))
                     for m, v in rects.items()}
    env.macro_to_place = list(rects.keys())

    weights = DEFAULT_WEIGHTS
    total_before = 0.0
    total_after = 0.0
    moved = 0
    rng = np.random.default_rng(0)
    for m in rects:
        set_placed_env(env, rects, skip=m)
        wm = weighted_mask(env, m, weights)
        x, y, sx, sy = rects[m]
        base_val = float(wm[min(round(x), args.grid - 1), min(round(y), args.grid - 1)])
        total_before += base_val
        best = (base_val, x, y)
        # 候选：附近随机合法点 + 当前点
        for _ in range(args.candidates_per_macro):
            nx = round(x + rng.integers(-15, 16))
            ny = round(y + rng.integers(-15, 16))
            if not legal_at(rects, m, nx, ny, args.grid):
                continue
            v = float(wm[min(nx, args.grid - 1), min(ny, args.grid - 1)])
            if v < best[0]:
                best = (v, float(nx), float(ny))
        total_after += best[0]
        if (round(best[1]), round(best[2])) != (round(x), round(y)):
            rects[m] = (best[1], best[2], sx, sy)
            moved += 1
    mask_gain = total_before - total_after
    print(f"[gate] mask 目标 {total_before:.3f} -> {total_after:.3f} "
          f"(Δ={mask_gain:.3f}, {100*mask_gain/max(total_before,1e-9):+.2f}%), "
          f"移动 {moved}/{len(rects)} 个宏", flush=True)

    # 真值对照（含 std cell）
    a2 = build_args(args.config, args.benchmark)
    problem2 = ProblemInstance(a2, args.benchmark, init=True)
    layout0 = {m: tuple(float(v) for v in vals) for m, vals in layout.items() if m in env_pos}
    gp0, tns0, wns0 = problem2.evaluate(layout0)
    gp1, tns1, wns1 = problem2.evaluate(rects)
    print(f"[gate] gp_hpwl {gp0/1e6:.3f} -> {gp1/1e6:.3f}M ({(gp1-gp0)/1e6:+.3f}M)  "
          f"tns {tns0:.2f}->{tns1:.2f}  wns {wns0:.2f}->{wns1:.2f}", flush=True)

    report = {
        "benchmark": args.benchmark, "layout": path,
        "mask_before": total_before, "mask_after": total_after,
        "mask_gain": mask_gain, "moved": moved,
        "gp_base": gp0, "gp_adjusted": gp1, "gp_delta": gp1 - gp0,
        "tns_base": tns0, "tns_adjusted": tns1,
        "wns_base": wns0, "wns_adjusted": wns1,
        "weights": weights,
    }
    out = os.path.join(args.out, f"{args.benchmark}_mask_adjust_gate.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(f"[gate] wrote {out}", flush=True)


if __name__ == "__main__":
    main()
