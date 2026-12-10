#!/usr/bin/env python3
"""G2 完整版：真 oracle（gp_hpwl）hill-climb 终局抛光。

R43 探针证明：归档 best 布局在单宏平移 move class 下有 ~1M/宏 的残余误差。
本脚本执行完整抛光：2–3 passes，每 pass 对每个宏试 8 个方向
（±5/±10/±15 格，轴 + 对角），keep-best，直到无改进。
每次 evaluate() 都跑真实 DREAMPlace + OpenTimer（oracle = 报告指标本身，
keep-best 保证输出不差于输入）。

产物（抛光前后 gp/tns/wns + 移动日志）是 artifact 侧改进：
报告时必须与学习方法结论分开标注（polished 口径）。

用法（服务器，sb18 ~1–3h/布局，sb4/sb1 更长）：
    CUDA_VISIBLE_DEVICES=3 python3 script/g2_polish.py \
        --benchmark superblue18 --passes 2 --out /tmp/g2_polish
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

DIRS = [(d, 0) for d in (5, 10, 15)] + [(0, d) for d in (5, 10, 15)] + \
       [(d, d) for d in (5, 10)] + [(d, -d) for d in (5, 10)]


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


def find_best_layout(bench, tag="best_gp_hpwl"):
    """批量抛光用：按各 run 的 physical_evaluations.csv 选 best gp_hpwl 最优的布局。"""
    import csv
    pat = f"long_runs/*/*/{bench}/seed_*/*/rl_logs/{bench}/*/placement/{tag}_macro_pos.pt"
    best_gp, best_path = None, None
    for path in sorted(glob.glob(pat)):
        csv_path = os.path.join(os.path.dirname(os.path.dirname(path)),
                                "physical_evaluations.csv")
        if not os.path.exists(csv_path):
            continue
        gp = None
        with open(csv_path, encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                try:
                    valid = int(row.get("valid", 1))
                except ValueError:
                    valid = 1
                if not valid:
                    continue
                try:
                    v = float(row["gp_hpwl"])
                except (KeyError, ValueError):
                    continue
                if v > 0:
                    gp = v if gp is None else min(gp, v)
        if gp is not None and (best_gp is None or gp < best_gp):
            best_gp, best_path = gp, path
    if best_path is None:
        return None, None
    import torch as th
    return th.load(best_path, map_location="cpu", weights_only=False), best_path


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/adaptive_global_uniform_ev100.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--layout-tag", default="best_gp_hpwl")
    ap.add_argument("--passes", type=int, default=2)
    ap.add_argument("--grid", type=int, default=224)
    ap.add_argument("--out", default="/tmp/g2_polish")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--max-evals", type=int, default=0,
                    help="评估预算上限（0 = 不限）")
    ap.add_argument("--compact-first", action="store_true",
                    help="两段式：先 proxy 大移动（紧凑化），再 oracle hill-climb")
    ap.add_argument("--layout-pick", choices=["first", "best"], default="first",
                    help="first=字母序第一个布局；best=全库 best gp_hpwl 最优布局")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    import torch as th
    from problem_instance import ProblemInstance

    if args.layout_pick == "best":
        layout, path = find_best_layout(args.benchmark, args.layout_tag)
    else:
        layout, path = find_layout(args.benchmark, args.layout_tag)
    if layout is None:
        raise SystemExit(f"no {args.layout_tag}_macro_pos.pt for {args.benchmark}")
    if isinstance(layout, dict) and "macro_pos" in layout:
        layout = layout["macro_pos"]
    env = th.load(os.path.join("preprocessed_data", f"{args.benchmark}.pt"),
                  map_location="cpu", weights_only=False)
    env_pos = env.get("macro_pos") or env.get("macro_pos_prototype") or {}
    rects = {m: tuple(float(v) for v in vals) for m, vals in layout.items() if m in env_pos}
    print(f"[g2] {args.benchmark}: {len(rects)} macros from {os.path.basename(path)}", flush=True)

    a = build_args(args.config, args.benchmark, use_cuda=not args.cpu)
    problem = ProblemInstance(a, args.benchmark, init=True)
    orig_rects = dict(rects)
    orig_gp, _, _ = problem.evaluate(orig_rects)
    print(f"[g2] original: gp={orig_gp/1e6:.3f}M", flush=True)

    compact_info = None
    if args.compact_first:
        from compaction_gate import greedy_compact
        rects, n_moves, n_moved, comp_hpwl = greedy_compact(env, rects, args.grid)
        comp_gp, _, _ = problem.evaluate(rects)
        compact_info = {"moves": n_moves, "moved_macros": n_moved,
                        "gp_compacted": comp_gp}
        print(f"[g2] compact-first: {n_moves} 次移动/{n_moved} 宏, "
              f"gp={comp_gp/1e6:.3f}M ({(comp_gp-orig_gp)/1e6:+.3f}M)", flush=True)

    start_gp, tns0, wns0 = problem.evaluate(rects)
    cur_gp = start_gp
    print(f"[g2] baseline: gp={cur_gp/1e6:.3f}M tns={tns0:.2f} wns={wns0:.2f}", flush=True)

    gp_end_timer = getattr(problem.args, 'use_timer_for_evaluation', False)
    try:
        problem.args.use_timer_for_evaluation = False  # 候选轮跳过 OpenTimer，只比 gp_hpwl
        order = sorted(rects, key=lambda m: -(rects[m][2] * rects[m][3]))
        moves = []
        evals = 1
        for p in range(args.passes):
            changed = 0
            for m in order:
                if args.max_evals and evals >= args.max_evals:
                    break
                x, y, sx, sy = rects[m]
                best = None
                for dx, dy in DIRS:
                    for sxn, syn in ((dx, dy), (-dx, -dy)):
                        nx, ny = round(x + sxn), round(y + syn)
                        if (nx, ny) == (round(x), round(y)) or not legal(rects, m, nx, ny, args.grid):
                            continue
                        trial = dict(rects)
                        trial[m] = (float(nx), float(ny), sx, sy)
                        gp, _, _ = problem.evaluate(trial)
                        evals += 1
                        if gp < cur_gp and (best is None or gp < best[0]):
                            best = (gp, float(nx), float(ny))
                        if args.max_evals and evals >= args.max_evals:
                            break
                    if args.max_evals and evals >= args.max_evals:
                        break
                if best is not None:
                    gp, nx, ny = best
                    rects[m] = (nx, ny, sx, sy)
                    cur_gp = gp
                    changed += 1
                    moves.append({"pass": p, "macro": m, "to": [nx, ny], "gp": gp})
                    print(f"[g2] pass {p} move {m} -> ({nx},{ny}) gp={gp/1e6:.3f}M "
                          f"({len(moves)} 次移动)", flush=True)
                if args.max_evals and evals >= args.max_evals:
                    break
            print(f"[g2] pass {p}: {changed} 次改进, gp={cur_gp/1e6:.3f}M, evals={evals}", flush=True)
            if changed == 0 or (args.max_evals and evals >= args.max_evals):
                break
    finally:
        problem.args.use_timer_for_evaluation = gp_end_timer

    gp_end, tns_end, wns_end = problem.evaluate(rects)
    report = {
        "benchmark": args.benchmark, "layout": path, "macros": len(rects),
        "evals": evals,
        "gp_original": orig_gp,
        "gp_start": start_gp, "gp_end": gp_end,
        "gp_delta": gp_end - start_gp,
        "gp_total_delta": gp_end - orig_gp,
        "compact_first": compact_info,
        "tns_start": tns0, "tns_end": tns_end,
        "wns_start": wns0, "wns_end": wns_end,
        "moves": moves,
        "polished_macro_pos": {m: list(v) for m, v in rects.items()},
    }
    out = os.path.join(args.out, f"{args.benchmark}_g2_polish.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    import torch as th2
    th2.save({m: list(v) for m, v in rects.items()},
             os.path.join(args.out, f"{args.benchmark}_polished_macro_pos.pt"))
    delta = (gp_end - start_gp) / 1e6
    print(f"[g2] done: gp {start_gp/1e6:.3f} -> {gp_end/1e6:.3f}M ({delta:+.3f}M), "
          f"evals={evals}, moves={len(moves)}, wrote {out}", flush=True)


if __name__ == "__main__":
    main()
