#!/usr/bin/env python3
"""Teleport 集中度扫描：能不能把「面积」融进 PageRank 链里。

背景：`personalized_pagerank(H, v)` 里 v 是重启分布。v ∝ area（线性）实测
ρ(area)≈0 —— 因为大宏的 teleport 质量经「宏→net→宏」两跳后被同 net 的少数邻居
等分抹平（我们的宏间 net 只有 2–4 个成员）。于是要问：把 v 做尖之后，面积能不能
真正进入平稳分布，同时不把拓扑信息冲掉？

两个旋钮：
    p ：v ∝ area^p            （p 越大越尖；1 = 线性）
    k ：只给最大的 k 比例宏 teleport 质量（其余为 0）
另一个隐含旋钮是 damping d（d 小 ⇒ teleport 主导 ⇒ 偏面积；d 大 ⇒ 偏拓扑）。

判据（每个 (p,k) 组合算三个数）：
    rho_area = spearman(ppr, area)     想要 0.4–0.6（太低=没融合，≈1=退化成面积）
    rho_pr   = spearman(ppr, pagerank_hg)   必须 < 0.9（否则只是"又一份拓扑"）
    top10    = ppr 里前 10 个宏占的质量比例（检验 p/k 是否真的生效）

结论规则：
    * 找到带内组合 ⇒ 可以用一个可学权重代替两个（省一个辨识槽位）；
    * rho_area 上升时 rho_pr 同步崩到 ~1 ⇒ 链内无法分离，保持二维；
    * 无论多尖 rho_area 都趴着 ⇒ 要改链本身（W 或自环），不是调 teleport。

用法（服务器，CPU）：
    /usr/bin/python3 script/order_teleport_sweep.py --benchmarks superblue18 superblue1 superblue4
"""

import argparse
import os
import sys

import numpy as np
from scipy.stats import rankdata, spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_feature_diagnostics import (  # noqa: E402
    build_incidence,
    hypergraph_pagerank,
    load_env_params,
    personalized_pagerank,
)

PS = [1.0, 2.0, 4.0, 8.0]
KS = [1.0, 0.25, 0.10, 0.05]
DAMPINGS = [0.85, 0.50]


def teleport(area, p, k):
    w = np.power(np.clip(area, 1e-12, None), p)
    if k < 1.0:
        n = len(w)
        keep = max(1, int(round(k * n)))
        idx = np.argsort(-w)[:keep]
        mask = np.zeros(n)
        mask[idx] = 1.0
        w = w * mask
    s = w.sum()
    return w / s if s > 0 else np.full(len(w), 1.0 / len(w))


def sweep(bench, cap=50, ps=None, ks=None, dampings=None, compact=False):
    ps = PS if ps is None else ps
    ks = KS if ks is None else ks
    dampings = DAMPINGS if dampings is None else dampings
    env = load_env_params(bench)
    macros, midx, nets, H = build_incidence(env, cap)
    mp = env.get("macro_pos") or env.get("macro_pos_prototype") or {}
    area = np.array([mp[m][2] * mp[m][3] for m in macros], float)
    area_rank = rankdata(area) / max(len(area) - 1, 1)
    pr_hg = hypergraph_pagerank(H)

    print(f"\n===== {bench}: {len(macros)} macros / {len(nets)} nets =====")
    print("rho_area（想要 0.4–0.6）")
    print("   p\\k " + "".join(f"{('all' if k >= 1 else f'{k:.0%}'):>8s}" for k in ks))
    rows = {}
    for d in dampings:
        for p in ps:
            line = f" d={d:.2f} p={p:<3.0f}"
            for k in ks:
                v = teleport(area, p, k)
                ppr = personalized_pagerank(H, v, damping=d)
                ra, _ = spearmanr(ppr, area)
                rp, _ = spearmanr(ppr, pr_hg)
                top10 = float(np.sort(ppr)[-10:].sum())
                rows[(d, p, k)] = (ra, rp, top10)
                line += (f"{ra:5.2f}/{rp:5.2f}  " if compact else f"{ra:8.2f}")
            print(line)

    print("rho_pr（必须 < 0.9）")
    print("   p\\k " + "".join(f"{('all' if k >= 1 else f'{k:.0%}'):>8s}" for k in ks))
    for d in dampings:
        for p in ps:
            line = f" d={d:.2f} p={p:<3.0f}"
            for k in ks:
                line += f"{rows[(d, p, k)][1]:8.2f}"
            print(line)

    # 结论判定：扫**全部** damping（第一版只看 0.85，错过了 d=0.6 的融合区）
    # 融合带：rho_area 落在 0.30–0.70（既非"没进去"也非"退化成面积"）且 rho_pr < 0.60
    band = {key: v for key, v in rows.items()
            if 0.30 <= v[0] <= 0.70 and v[1] < 0.60}
    if band:
        best = max(band.items(), key=lambda kv: kv[1][0] + (0.6 - kv[1][1]))
        key, (ra, rp, t10) = best
        print(f"  -> 融合区：d={key[0]:.2f} p={key[1]:.1f} k={key[2]:.2f} "
              f"(rho_area={ra:.2f}, rho_pr={rp:.2f}, top10={t10:.2f})")
        print(f"     共 {len(band)} 个组合落在带内 ⇒ 面积与拓扑可被一条链同时携带"
              f"（score 可压成 1 维）")
    else:
        d0 = 0.85 if (0.85, ps[0], ks[0]) in rows else sorted(rows)[0][0]
        far = rows[(d0, ps[0], ks[0])]
        sharp = max((rows[(d0, p, k)] for p in ps for k in ks), key=lambda v: v[0])
        print(f"  -> 无带内组合：d={d0} p={ps[0]} 时 rho_area={far[0]:.2f}；"
              f"最尖时 rho_area={sharp[0]:.2f} (rho_pr={sharp[1]:.2f}) ⇒ 保持二维")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmarks", nargs="+",
                    default=["superblue18", "superblue1", "superblue4"])
    ap.add_argument("--net-size-cap", type=int, default=50)
    ap.add_argument("--dampings", nargs="+", type=float, default=DAMPINGS)
    ap.add_argument("--ps", nargs="+", type=float, default=PS)
    ap.add_argument("--ks", nargs="+", type=float, default=KS)
    ap.add_argument("--compact", action="store_true",
                    help="只打印 (rho_area, rho_pr) 成对结果，便于跨电路对齐")
    args = ap.parse_args()
    for bench in args.benchmarks:
        try:
            sweep(bench, args.net_size_cap, ps=args.ps, ks=args.ks,
                  dampings=args.dampings, compact=args.compact)
        except Exception as error:
            print(f"\n===== {bench}: FAILED {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
