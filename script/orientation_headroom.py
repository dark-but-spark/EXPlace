#!/usr/bin/env python3
"""朝向（orientation）的 headroom 诊断：值不值得为宏加"旋转"这一维。

背景：我们的管线**完全没有建模朝向**——`problem_instance.get_net_info()` 里
`x_offset = pin_offset_x − size_x/2` 是静态的，`place_env` 的状态只有
`(x, y, size_x, size_y)`，动作空间是 224×224 的格子。也就是说所有实验都隐含
"每个宏用 LEF/DEF 里的原始朝向"。

要判断"加朝向"值不值，先量三件事（0 GPU，纯 CPU）：
  1. 固定朝向下 HPWL 随 0/90/180/270 的变化（整体一起转）；
  2. **逐宏贪心选朝向**（每个宏独立挑使自身 net HPWL 最小的那个）相对原始朝向的收益
     —— 这是"完美朝向"的上界，实现成本却只要一个 O(nets) 的规则；
  3. 随机朝向作为噪声底（如果随机和中位数差不多，说明朝向几乎无所谓）。

注意 90°/270° 会交换 size_x/size_y，真实流程里还牵连合法化、reg 掩码对齐、
以及 PDN/well 的朝向约束（Tier-2 OpenROAD 会做 DR 检查），所以这里只量"线长上界"。

用法（服务器，CPU）：
    /usr/bin/python3 script/orientation_headroom.py \
        --benchmarks superblue18 superblue4 superblue1 \
        --layout-tag best_gp_hpwl
"""

import argparse
import glob
import math
import os

import numpy as np


def load_pt(bench):
    import torch as th
    return th.load(os.path.join("preprocessed_data", f"{bench}.pt"),
                   map_location="cpu", weights_only=False)


def find_layout(bench, tag):
    pat = f"long_runs/*/*/{bench}/seed_*/*/rl_logs/{bench}/*/placement/{tag}_macro_pos.pt"
    hits = sorted(glob.glob(pat))
    if not hits:
        return None
    import torch as th
    mp = th.load(hits[0], map_location="cpu", weights_only=False)
    return mp, hits[0]


def rotate(dx, dy, deg, sx, sy):
    """把引脚相对中心的偏移按 deg 旋转；90/270 时宏尺寸交换（调用方负责）。"""
    if deg == 0:
        return dx, dy
    if deg == 90:
        return -dy, dx
    if deg == 180:
        return -dx, -dy
    if deg == 270:
        return dy, -dx
    raise ValueError(deg)


def net_hpwl(pins):
    """pins: list of (x, y) in grid units."""
    if len(pins) < 2:
        return None
    xs = [p[0] for p in pins]
    ys = [p[1] for p in pins]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def evaluate(env, pos, orient):
    """pos: macro -> (x, y, sx, sy) in grid units；orient: macro -> deg。

    返回 (total_hpwl, per_macro_contrib)。
    """
    ratio_x, ratio_y = env["ratio_x"], env["ratio_y"]
    total = 0.0
    contrib = {m: 0.0 for m in pos}
    for net, info in env["net_info"].items():
        nodes = info.get("nodes") or {}
        members = [m for m in nodes if m in pos]
        if len(members) < 2:
            continue
        pins = []
        for m in members:
            x, y, sx, sy = pos[m]
            deg = orient.get(m, 0)
            ox = nodes[m].get("x_offset", 0.0) / ratio_x
            oy = nodes[m].get("y_offset", 0.0) / ratio_y
            if deg in (90, 270):        # 旋转 90° 时宏尺寸交换
                sx, sy = sy, sx
                # 旋转后中心仍在同一处，但偏移按新坐标轴表达
            dx, dy = rotate(ox, oy, deg, sx, sy)
            pins.append((x + sx / 2.0 + dx, y + sy / 2.0 + dy))
        h = net_hpwl(pins)
        if h is None:
            continue
        total += h
        for m in members:               # 粗粒度归因：整条 net 平摊给成员
            contrib[m] += h / len(members)
    return total, contrib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmarks", nargs="+",
                    default=["superblue18", "superblue4", "superblue1"])
    ap.add_argument("--layout-tag", default="best_gp_hpwl")
    ap.add_argument("--passes", type=int, default=3, help="贪心逐宏翻转的轮数")
    args = ap.parse_args()

    for bench in args.benchmarks:
        env = load_pt(bench)
        found = find_layout(bench, args.layout_tag)
        if found is None:
            print(f"\n===== {bench}: 找不到 {args.layout_tag}_macro_pos.pt，跳过")
            continue
        layout, path = found
        if isinstance(layout, dict) and "macro_pos" in layout:
            layout = layout["macro_pos"]
        pos = {m: tuple(float(v) for v in vals) for m, vals in layout.items()}
        pos = {m: v for m, v in pos.items() if m in env["macro_pos"]}
        if not pos:
            print(f"\n===== {bench}: 布局里的宏名与 preprocessed 对不上，跳过")
            continue

        base_total, _ = evaluate(env, pos, {m: 0 for m in pos})
        results = {}
        for deg in (90, 180, 270):
            t, _ = evaluate(env, pos, {m: deg for m in pos})
            results[deg] = t
        rng = np.random.RandomState(0)
        rand = rng.choice([0, 90, 180, 270], size=len(pos))
        rand_total, _ = evaluate(env, pos, {m: int(r) for m, r in zip(pos, rand)})

        # 逐宏贪心（多轮）
        orient = {m: 0 for m in pos}
        cur = base_total
        for _ in range(args.passes):
            changed = 0
            for m in pos:
                best_deg, best_val = orient[m], cur
                for deg in (90, 180, 270):
                    trial = dict(orient)
                    trial[m] = deg
                    t, _ = evaluate(env, pos, trial)
                    if t < best_val - 1e-9:
                        best_deg, best_val = deg, t
                if best_deg != orient[m]:
                    orient[m] = best_deg
                    cur = best_val
                    changed += 1
            if changed == 0:
                break

        def pct(x):
            return 100.0 * (x - base_total) / base_total

        print(f"\n===== {bench}: {len(pos)} macros（layout={args.layout_tag}）=====")
        print(f"  base(0°)        HPWL={base_total:10.1f}")
        for deg in (90, 180, 270):
            print(f"  全部 {deg:3d}°        HPWL={results[deg]:10.1f}  ({pct(results[deg]):+.2f}%)")
        print(f"  随机朝向        HPWL={rand_total:10.1f}  ({pct(rand_total):+.2f}%)")
        print(f"  逐宏贪心 {args.passes} 轮  HPWL={cur:10.1f}  ({pct(cur):+.2f}%)  "
              f"翻转了 {sum(1 for m in pos if orient[m] != 0)}/{len(pos)} 个宏")
        hist = {d: sum(1 for m in pos if orient[m] == d) for d in (0, 90, 180, 270)}
        print(f"  贪心朝向分布: 0°={hist[0]} 90°={hist[90]} 180°={hist[180]} 270°={hist[270]}")


if __name__ == "__main__":
    main()
