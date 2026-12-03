#!/usr/bin/env python3
"""S1 门禁：WNS mask 有没有可用信号（CPU/单卡，不做训练）。

做三件事：
  1) 复现一个归档布局：apply 宏坐标 -> DREAMPlace GP -> STA（与训练里的 evaluate 同路径）；
  2) 用 OpenTimer 拿"关键路径涉及哪些 net"（report_timing）与逐 pin 量（dump_slack /
     dump_at / dump_rat / dump_netload / dump_pin_cap），先打印类型/规模，能算则算；
  3) 输出诊断：关键 net 中宏间 net 的占比、覆盖多少宏、关键集大小、与几何量的相关性。

为什么要先做这个：sb18 只有 57 宏 / 61 条宏间 net，如果 WNS 的关键路径几乎不经过宏间
net，那么任何"宏间几何 mask"都改不动 WNS —— 这条路该判伪，而不是先写 100 行 mask 代码。

用法（服务器，单卡）：
    CUDA_VISIBLE_DEVICES=4 python3 script/wns_s1_gate.py \
        --config config/adaptive_global_e200.yaml \
        --benchmark superblue18 \
        --macro-pos long_runs/<run>/.../best_tns_macro_pos.pt \
        --topk 20 --out /tmp/wns_s1
"""

import argparse
import json
import os
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import yaml


def build_args(cfg_path, benchmark, use_cuda=True):
    cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
    cfg.setdefault("use_timer_for_evaluation", True)
    cfg.setdefault("use_dmp_for_evaluation", True)
    cfg["benchmark"] = benchmark
    cfg["design_name"] = benchmark
    cfg["use_cuda"] = bool(use_cuda)
    cfg.setdefault("log_dir", "/tmp")
    return SimpleNamespace(**cfg)


def hpwl_of_net(net_info, net, macro_pos, ratio_x, ratio_y):
    """用宏位置 + 引脚偏移估一条 net 的 HPWL（宏间部分）。"""
    nodes = net_info[net]["nodes"]
    xs, ys = [], []
    for name, off in nodes.items():
        if name not in macro_pos:
            continue
        x, y, sx, sy = macro_pos[name]
        xs.append((x + sx / 2.0) * ratio_x + off.get("x_offset", 0.0))
        ys.append((y + sy / 2.0) * ratio_y + off.get("y_offset", 0.0))
    if len(xs) < 2:
        return None
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/adaptive_global_e200.yaml")
    ap.add_argument("--benchmark", default="superblue18")
    ap.add_argument("--macro-pos", required=True)
    ap.add_argument("--topk", type=int, default=20)
    ap.add_argument("--out", default="/tmp/wns_s1")
    ap.add_argument("--cpu", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    import torch as th
    from problem_instance import ProblemInstance

    a = build_args(args.config, args.benchmark, use_cuda=not args.cpu)
    problem = ProblemInstance(a, args.benchmark, init=False)
    print(f"[s1] design={args.benchmark} nets={len(problem.net_info)} macros={len(problem.macro_pos)}")

    macro_pos = th.load(args.macro_pos, map_location="cpu")
    if isinstance(macro_pos, dict) and "macro_pos" in macro_pos:
        macro_pos = macro_pos["macro_pos"]
    print(f"[s1] replaying {len(macro_pos)} macros from {os.path.basename(args.macro_pos)}")

    gp_hpwl, tns, wns = problem.evaluate(macro_pos)
    print(f"[s1] replay: gp_hpwl={gp_hpwl:.3e}  tns={tns:.3f}  wns={wns:.3f} valid={problem.last_evaluation_valid}")

    timer = problem.timer
    if timer is None:
        raise SystemExit("timer is None: config 里 use_timer_for_evaluation 必须为 True")
    timer.update_timing()

    report = {"benchmark": args.benchmark, "gp_hpwl": float(gp_hpwl),
              "tns": float(tns), "wns": float(wns),
              "n_macros": len(problem.macro_pos), "n_nets": len(problem.net_info)}

    # ---- 1) 关键路径涉及的 net ----
    crit_nets = []
    try:
        _rt = timer.report_timing(args.topk)   # 每条路径一个 net-id 列表
        crit_nets = []
        for _p in _rt:
            crit_nets.extend(list(_p) if isinstance(_p, (list, tuple)) else [_p])
        print(f"[s1] report_timing({args.topk}) -> {len(crit_nets)} nets, type={type(crit_nets[0]) if crit_nets else 'empty'}")
    except Exception as e:
        print(f"[s1] report_timing failed: {type(e).__name__}: {e}")
    id2name = {v: k for k, v in getattr(problem.dmp_placedb, "net_name2id_map", {}).items()}
    crit_names = [id2name.get(n, n) if not isinstance(n, str) else n for n in crit_nets]
    report["n_critical_nets"] = len(crit_names)

    macro_nets = set(problem.net_info.keys())
    crit_macro = [n for n in crit_names if n in macro_nets]
    report["critical_macro_net_frac"] = len(crit_macro) / max(len(crit_names), 1)
    touched = set()
    for n in crit_macro:
        touched |= set(problem.net_info[n]["nodes"])
    report["critical_macro_covered"] = len(touched)
    report["critical_macro_cover_frac"] = len(touched) / max(len(problem.macro_pos), 1)
    print(f"[s1] critical nets: {len(crit_names)} total, {len(crit_macro)} 是宏间 net "
          f"({report['critical_macro_net_frac']:.1%}), 覆盖 {len(touched)} 个宏 "
          f"({report['critical_macro_cover_frac']:.1%})")

    # ---- 2) dump_* 探测：只打印类型/规模，能算才算 ----
    for fn in ("dump_slack", "dump_at", "dump_rat", "dump_netload", "dump_pin_cap"):
        try:
            val = getattr(timer, fn)()
            desc = f"{type(val).__name__}"
            try:
                desc += f" len={len(val)}"
            except Exception:
                pass
            print(f"[s1] {fn}() -> {desc}")
            report[fn] = desc
        except Exception as e:
            print(f"[s1] {fn}() failed: {type(e).__name__}: {e}")
            report[fn] = f"ERR {type(e).__name__}"

    # ---- 3) 关键 net vs 几何量 ----
    rows = []
    for net in problem.net_info:
        h = hpwl_of_net(problem.net_info, net, macro_pos, problem.ratio_x, problem.ratio_y)
        if h is None:
            continue
        rows.append({"net": net, "hpwl": h, "critical": net in set(crit_macro)})
    report["n_macro_nets_measured"] = len(rows)
    if rows:
        hp = np.array([r["hpwl"] for r in rows])
        cr = np.array([1.0 if r["critical"] else 0.0 for r in rows])
        report["hpwl_mean_critical"] = float(hp[cr > 0].mean()) if cr.sum() else None
        report["hpwl_mean_other"] = float(hp[cr == 0].mean()) if (cr == 0).sum() else None
        print(f"[s1] 宏间 net 的 HPWL: 关键 {report['hpwl_mean_critical']} vs 其余 {report['hpwl_mean_other']}")

    with open(os.path.join(args.out, "s1_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "critical_nets.txt"), "w", encoding="utf-8") as fh:
        for n in crit_names:
            fh.write(f"{n}\t{'MACRO' if n in macro_nets else 'std-cell'}\n")
    print(f"[s1] wrote {args.out}/s1_report.json")


if __name__ == "__main__":
    main()
