#!/usr/bin/env python3
"""方向 0（朝向门禁）：把贪心朝向接进 replay，在**含 std cell 的 evaluate()** 上量真实收益。

为什么必须做这一步：`orientation_headroom.py` 只量了"宏间引脚 HPWL"（sb18 只有 61 条
宏间 net），而 gp_hpwl 里绝大多数是 macro→stdcell 与 stdcell 之间的 net。−12~−18% 落
在小分母上，折到 gp_hpwl 可能 <1%；但也可能更大（旋转同时改变了所有 incident net 的
引脚位置）。只有直接跑 evaluate() 才能定论。

做法：对归档的 best 布局，
  1) 用宏间 HPWL 做逐宏贪心，得到每个宏的朝向 ∈ {0,90,180,270}；
  2) 按朝向**绕宏中心**旋转引脚、交换 size_x/size_y（写进 dmp_placedb，重建 placer）；
  3) 同一份宏坐标分别跑 evaluate()，比较 gp_hpwl / 合法性 / TNS / WNS。

输出四个数（缺一个就不算做完门禁）：
  * gp_hpwl 的真实 delta（go/no-go：≥1 sd ≈ 2.6–7.5M 才算有信号）
  * 合法化结果（rotated 是否仍 legal；90°/270° 换 footprint 的代价在这里显形）
  * tns / wns（顺手收——端点距离变了，时序可能跟着动）
  * 宏间 HPWL 占 gp_hpwl 的比例（解释"分母有多小"）

用法（服务器，单卡，几分钟）：
    CUDA_VISIBLE_DEVICES=3 python3 script/orientation_gate.py \
        --config config/order_sb4_maskplace.yaml --benchmark superblue18 \
        --out /tmp/orient_gate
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


def greedy_orientations(env, pos, passes=3):
    """用宏间 HPWL 做逐宏贪心朝向（与 orientation_headroom 同一准则）。"""
    orient = {m: 0 for m in pos}
    cur, _ = macro_net_hpwl(env, pos, orient)
    for _ in range(passes):
        changed = 0
        for m in pos:
            best_deg, best_val = orient[m], cur
            for deg in (90, 180, 270):
                trial = dict(orient)
                trial[m] = deg
                val, _ = macro_net_hpwl(env, pos, trial)
                if val < best_val - 1e-9:
                    best_deg, best_val = deg, val
            if best_deg != orient[m]:
                orient[m] = best_deg
                cur = best_val
                changed += 1
        if changed == 0:
            break
    return orient, cur


def rotate_placedb(problem, orient):
    """按朝向绕宏中心旋转引脚、交换 size（原地修改 dmp_placedb）。"""
    import torch as th
    db = problem.dmp_placedb
    node2pin = db.node2pin_map
    idx = {int(n): n for n in range(len(db.node_names))}
    rotated = 0
    for m, deg in orient.items():
        if deg == 0:
            continue
        node_id = int(m)
        if node_id < 0 or node_id >= len(db.node_size_x):
            continue
        w = float(db.node_size_x[node_id]); h = float(db.node_size_y[node_id])
        if w <= 0 or h <= 0:
            continue
        pins = node2pin[node_id]
        for pid in pins:
            pid = int(pid)
            ox = float(db.pin_offset_x[pid]) - w / 2.0
            oy = float(db.pin_offset_y[pid]) - h / 2.0
            if deg == 90:
                rx, ry = -oy, ox
            elif deg == 180:
                rx, ry = -ox, -oy
            elif deg == 270:
                rx, ry = oy, -ox
            else:
                rx, ry = ox, oy
            db.pin_offset_x[pid] = rx + h / 2.0     # 新尺寸 (h, w)
            db.pin_offset_y[pid] = ry + w / 2.0
        db.node_size_x[node_id] = h
        db.node_size_y[node_id] = w
        # 保持中心不动：调整左下角
        db.node_x[node_id] = float(db.node_x[node_id]) + (w - h) / 2.0
        db.node_y[node_id] = float(db.node_y[node_id]) + (h - w) / 2.0
        rotated += 1
    return rotated


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/order_sb4_maskplace.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--layout-tag", default="best_gp_hpwl")
    ap.add_argument("--out", default="/tmp/orient_gate")
    ap.add_argument("--passes", type=int, default=3)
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
    pos = {m: tuple(float(v) for v in vals) for m, vals in layout.items()}
    env_pos = env.get("macro_pos") or env.get("macro_pos_prototype") or {}
    pos = {m: v for m, v in pos.items() if m in env_pos}
    print(f"[gate] {args.benchmark}: {len(pos)} macros from {os.path.basename(path)}")

    orient, greedy_macro_hpwl = greedy_orientations(env, pos, args.passes)
    n_rot = sum(1 for v in orient.values() if v)
    base_macro_hpwl, _ = macro_net_hpwl(env, pos, {m: 0 for m in pos})
    print(f"[gate] greedy: 翻 {n_rot}/{len(pos)} 个宏，宏间 HPWL "
          f"{base_macro_hpwl:.1f} -> {greedy_macro_hpwl:.1f} "
          f"({100*(greedy_macro_hpwl-base_macro_hpwl)/base_macro_hpwl:+.2f}%)")

    a = build_args(args.config, args.benchmark, use_cuda=not args.cpu)
    problem = ProblemInstance(a, args.benchmark, init=True)

    gp0, tns0, wns0 = problem.evaluate(pos)
    legal0 = bool(getattr(problem, "last_evaluation_valid", True))
    reason0 = getattr(problem, "last_evaluation_failure", "")
    print(f"[gate] baseline : gp_hpwl={gp0/1e6:.3f}M  tns={tns0:.2f}  wns={wns0:.2f}  "
          f"legal={legal0} {reason0}")

    # 旋转 + 重建 placer（尺寸/引脚都变了，必须让 placer 重新读）
    rotated = rotate_placedb(problem, orient)
    print(f"[gate] rotated {rotated} macros in placedb")
    try:
        from dreamplace.NonLinearPlace import NonLinearPlace
        problem.dmp_placer = NonLinearPlace(problem.dmp_params, problem.dmp_placedb,
                                            timer=problem.timer)
        print("[gate] placer rebuilt")
    except Exception as error:
        print(f"[gate] WARNING placer rebuild failed ({error}); reusing the old one")

    gp1, tns1, wns1 = problem.evaluate(pos)
    legal1 = bool(getattr(problem, "last_evaluation_valid", True))
    reason1 = getattr(problem, "last_evaluation_failure", "")
    print(f"[gate] rotated  : gp_hpwl={gp1/1e6:.3f}M  tns={tns1:.2f}  wns={wns1:.2f}  "
          f"legal={legal1} {reason1}")

    delta = gp1 - gp0
    report = {
        "benchmark": args.benchmark,
        "layout": path,
        "macros": len(pos),
        "rotated_macros": n_rot,
        "orient_hist": {d: sum(1 for v in orient.values() if v == d) for d in (0, 90, 180, 270)},
        "macro_net_hpwl_base": base_macro_hpwl,
        "macro_net_hpwl_greedy": greedy_macro_hpwl,
        "macro_net_gain_pct": 100 * (greedy_macro_hpwl - base_macro_hpwl) / base_macro_hpwl,
        "gp_hpwl_base": gp0, "gp_hpwl_rotated": gp1,
        "gp_hpwl_delta": delta, "gp_hpwl_delta_pct": 100 * delta / gp0,
        "tns_base": tns0, "tns_rotated": tns1,
        "wns_base": wns0, "wns_rotated": wns1,
        "legal_base": legal0, "legal_rotated": legal1,
        "reason_base": reason0, "reason_rotated": reason1,
        "macro_net_share_of_gp": None,
    }
    # 宏观分母：宏间 HPWL（真实单位）相对 gp_hpwl
    try:
        rx, ry = env["ratio_x"], env["ratio_y"]
        real_macro_hpwl = base_macro_hpwl * (rx + ry) / 2.0
        report["macro_net_share_of_gp"] = real_macro_hpwl / gp0
    except Exception:
        pass

    out = os.path.join(args.out, f"{args.benchmark}_orientation_gate.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"[gate] delta = {delta/1e6:+.3f}M ({report['gp_hpwl_delta_pct']:+.3f}%)  "
          f"| 宏间 HPWL 占 gp 比例 ≈ "
          f"{'%.2f%%' % (100*report['macro_net_share_of_gp']) if report['macro_net_share_of_gp'] else 'n/a'}")
    print(f"[gate] wrote {out}")


if __name__ == "__main__":
    main()
