#!/usr/bin/env python3
"""G1 门禁（紧凑化/小范围重排后处理）：proxy 目标的紧凑化能否改善真实 gp_hpwl。

与 orientation_gate 同套路，回答的问题不同：
  逐宏把宏向其连通邻居的吸引质心平移（合法性检查后 keep-best，目标 = 宏间 HPWL），
  再用**含 std cell 的 evaluate()** 量真实 gp_hpwl / tns / wns / 合法性。
  先验（R33 机制）：只优化宏间几何，代价落在 macro→stdcell 引脚上，预期为负；
  判据照旧：gp_hpwl 改善 ≥1 sd 才放行，否则整条后处理线关闭。

小范围重排由平移覆盖；不做宏对交换（不同尺寸互换位置几何上几乎不可行）。

用法（服务器，CPU/GPU 均可，几分钟）：
    CUDA_VISIBLE_DEVICES=3 python3 script/compaction_gate.py \
        --config config/order_sb4_maskplace.yaml --benchmark superblue18 \
        --out /tmp/compact_gate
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from orientation_headroom import evaluate as macro_net_hpwl  # noqa: E402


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


def attraction_point(env, pos, m):
    """m 的连通邻居（宏）的加权质心，W = 1/(|e|-1)，用邻居中心近似。"""
    num = np.zeros(2)
    den = 0.0
    for net in env["node_to_net_dict"].get(m, []):
        info = env["net_info"].get(net)
        if not info:
            continue
        members = [mm for mm in info.get("nodes", {}) if mm in pos and mm != m]
        if not members:
            continue
        w = 1.0 / len(members)
        for mm in members:
            x, y, sx, sy = pos[mm]
            num += w * np.array([x + sx / 2.0, y + sy / 2.0])
            den += w
    return num / den if den > 0 else None


def legal(rects, m, nx, ny, grid):
    x, y, sx, sy = rects[m]
    if nx < 0 or ny < 0 or nx + sx > grid or ny + sy > grid:
        return False
    for mm, (ox, oy, osx, osy) in rects.items():
        if mm == m:
            continue
        if nx < ox + osx and ox < nx + sx and ny < oy + osy and oy < ny + sy:
            return False
    return True


def greedy_compact(env, pos, grid, passes=3, alphas=(1.0, 0.5)):
    """逐宏向吸引质心平移的贪心紧凑化。返回 (新 pos, 移动次数, 移动宏数)。"""
    rects = {m: tuple(float(v) for v in vals) for m, vals in pos.items()}
    cur, _ = macro_net_hpwl(env, rects, {m: 0 for m in rects})
    order = sorted(rects, key=lambda m: -(rects[m][2] * rects[m][3]))  # 大宏先动
    moved_macros = set()
    n_moves = 0
    for _ in range(passes):
        changed = 0
        for m in order:
            x, y, sx, sy = rects[m]
            attr = attraction_point(env, rects, m)
            if attr is None:
                continue
            cx, cy = x + sx / 2.0, y + sy / 2.0
            best = None
            for alpha in alphas:
                nx = round(cx + alpha * (attr[0] - cx) - sx / 2.0)
                ny = round(cy + alpha * (attr[1] - cy) - sy / 2.0)
                if (nx, ny) == (round(x), round(y)):
                    continue
                if not legal(rects, m, nx, ny, grid):
                    continue
                trial = dict(rects)
                trial[m] = (float(nx), float(ny), sx, sy)
                val, _ = macro_net_hpwl(env, trial, {mm: 0 for mm in trial})
                if val < cur - 1e-9 and (best is None or val < best[0]):
                    best = (val, float(nx), float(ny))
            if best is not None:
                val, nx, ny = best
                rects[m] = (nx, ny, sx, sy)
                cur = val
                changed += 1
                moved_macros.add(m)
        n_moves += changed
        if changed == 0:
            break
    return rects, n_moves, len(moved_macros), cur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/order_sb4_maskplace.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--layout-tag", default="best_gp_hpwl")
    ap.add_argument("--out", default="/tmp/compact_gate")
    ap.add_argument("--passes", type=int, default=3)
    ap.add_argument("--grid", type=int, default=224)
    ap.add_argument("--cpu", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    import torch as th
    from problem_instance import ProblemInstance

    env = th.load(os.path.join("preprocessed_data", f"{args.benchmark}.pt"),
                  map_location="cpu", weights_only=False)
    layout, path = find_layout(args.benchmark, args.layout_tag)
    if layout is None:
        raise SystemExit(f"no {args.layout_tag}_macro_pos.pt for {args.benchmark}")
    if isinstance(layout, dict) and "macro_pos" in layout:
        layout = layout["macro_pos"]
    env_pos = env.get("macro_pos") or env.get("macro_pos_prototype") or {}
    pos = {m: tuple(float(v) for v in vals) for m, vals in layout.items() if m in env_pos}
    print(f"[g1] {args.benchmark}: {len(pos)} macros from {os.path.basename(path)}")

    base_hpwl, _ = macro_net_hpwl(env, pos, {m: 0 for m in pos})
    compacted, n_moves, n_moved, comp_hpwl = greedy_compact(
        env, pos, args.grid, passes=args.passes)
    print(f"[g1] compact: 移动 {n_moves} 次 / {n_moved} 个宏，宏间 HPWL "
          f"{base_hpwl:.1f} -> {comp_hpwl:.1f} "
          f"({100*(comp_hpwl-base_hpwl)/base_hpwl:+.2f}%)")

    a = build_args(args.config, args.benchmark, use_cuda=not args.cpu)
    problem = ProblemInstance(a, args.benchmark, init=True)

    gp0, tns0, wns0 = problem.evaluate(pos)
    legal0 = bool(getattr(problem, "last_evaluation_valid", True))
    reason0 = getattr(problem, "last_evaluation_failure", "")
    print(f"[g1] baseline : gp_hpwl={gp0/1e6:.3f}M  tns={tns0:.2f}  wns={wns0:.2f}  "
          f"legal={legal0} {reason0}")

    gp1, tns1, wns1 = problem.evaluate(compacted)
    legal1 = bool(getattr(problem, "last_evaluation_valid", True))
    reason1 = getattr(problem, "last_evaluation_failure", "")
    print(f"[g1] compacted: gp_hpwl={gp1/1e6:.3f}M  tns={tns1:.2f}  wns={wns1:.2f}  "
          f"legal={legal1} {reason1}")

    delta = gp1 - gp0
    report = {
        "benchmark": args.benchmark,
        "layout": path,
        "macros": len(pos),
        "moves": n_moves,
        "moved_macros": n_moved,
        "macro_net_hpwl_base": base_hpwl,
        "macro_net_hpwl_compacted": comp_hpwl,
        "macro_net_gain_pct": 100 * (comp_hpwl - base_hpwl) / base_hpwl,
        "gp_hpwl_base": gp0, "gp_hpwl_compacted": gp1,
        "gp_hpwl_delta": delta, "gp_hpwl_delta_pct": 100 * delta / gp0,
        "tns_base": tns0, "tns_compacted": tns1,
        "wns_base": wns0, "wns_compacted": wns1,
        "legal_base": legal0, "legal_compacted": legal1,
        "reason_base": reason0, "reason_compacted": reason1,
    }
    out = os.path.join(args.out, f"{args.benchmark}_compaction_gate.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"[g1] delta = {delta/1e6:+.3f}M ({report['gp_hpwl_delta_pct']:+.3f}%)")
    print(f"[g1] wrote {out}")


if __name__ == "__main__":
    main()
