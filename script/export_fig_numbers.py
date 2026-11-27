#!/usr/bin/env python3
"""Export every number that appears on the group-meeting slides as JSON.

Keeping the deck's numbers in one generated file (instead of typing them into the
deck script) makes it impossible for a slide to drift from the actual runs.

Usage:
    python script/export_fig_numbers.py --outdir reports/fig_numbers
"""

import argparse
import glob
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib.util

spec = importlib.util.spec_from_file_location("pg", os.path.join(HERE, "plot_group_meeting.py"))
pg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pg)

R = "long_runs"
S = pg.SEEDS
BASE = {"superblue18": 272545792.0, "superblue1": 542211915.0}


def curve(entries, bench):
    eps, bs, fin = pg.best_final_curves(entries, bench)
    return {"n_eval": len(eps), "best": round(bs[-1], 1) if eps else None,
            "final": round(fin, 1) if eps else None,
            "pct": round(100 * (bs[-1] * 1e6 - BASE[bench]) / BASE[bench], 2) if eps else None}


def pair(bench, b0root, proot):
    out = {}
    for s in S:
        e1, b1, f1 = pg.best_final_curves([(s, b0root, "adaptive_global")], bench)
        e2, b2, f2 = pg.best_final_curves([(s, f"{proot}{s}", "adaptive_global")], bench)
        if e1 and e2:
            out[s] = {"b0": round(b1[-1], 1), "p": round(b2[-1], 1),
                      "delta_pct": round(100 * (b2[-1] - b1[-1]) / b1[-1], 2)}
    return out


def weights_final(root, bench, seed, variant="adaptive_global"):
    pat = (f"{root}/{variant}/{bench}/seed_{seed}/output/rl_logs/"
           f"{bench}/*/reward_weights.csv")
    files = sorted(__import__("glob").glob(pat), key=os.path.getmtime)
    if not files:
        return None
    import csv
    rows = list(csv.DictReader(open(files[-1])))
    last = rows[-1]
    return {k: round(float(last[f"weight_{k}"]), 3) for k in ["reg", "hier", "df", "wire"]}


def probe_corr_like(root, bench, seed):
    """读某个 run 最后一次更新记录的 corr_*。"""
    import glob, csv
    files = sorted(glob.glob(f"{root}/adaptive_global/{bench}/seed_{seed}/"
                             f"output/rl_logs/{bench}/*/reward_weights.csv"),
                   key=os.path.getmtime)
    if not files:
        return None
    rows = [r for r in csv.DictReader(open(files[-1])) if r.get("updated") == "1"]
    if not rows:
        return None
    last = rows[-1]
    return {k: round(float(last[f"corr_{k}"]), 3) for k in ["reg", "hier", "df", "wire"]}


def probe_corr(bench, seed):
    import glob, csv
    files = sorted(glob.glob(
        f"{R}/20261124_probe_*/adaptive_global/{bench}/seed_{seed}/"
        f"output/rl_logs/{bench}/*/reward_weights.csv"), key=os.path.getmtime)
    if not files:
        return None
    rows = [r for r in csv.DictReader(open(files[-1])) if r.get("updated") == "1"]
    if not rows:
        return None
    last = rows[-1]
    return {k: round(float(last[f"corr_{k}"]), 3) for k in ["reg", "hier", "df", "wire"]}


N = {}

# ---- fig1: directions vs baseline -----------------------------------------
N["f1.sb18"] = {
    "baseline": curve([(s, f"{R}/20261119_174820", "fixed_global") for s in S], "superblue18"),
    "adaptive": curve([(s, f"{R}/20261119_174820", "adaptive_global") for s in S], "superblue18"),
    "dfheavy_frozen": curve([(s, f"{R}/20261121_dfheavy", "fixed_global") for s in S], "superblue18"),
    "df33_warm": curve([(s, f"{R}/20261122_warmstart_dfinit", "adaptive_global") for s in S], "superblue18"),
    "df40_warm": curve([(s, f"{R}/20261123_dfscan_040", "adaptive_global") for s in S], "superblue18"),
    "df50_warm": curve([(s, f"{R}/20261123_dfscan_050", "adaptive_global") for s in S], "superblue18"),
    "hier_heavy": curve([(s, f"{R}/20261124_H1_hierheavy_adapt", "adaptive_global") for s in S], "superblue18"),
    "dfhier": curve([(s, f"{R}/20261124_H2_dfhierheavy_adapt", "adaptive_global") for s in S], "superblue18"),
    "uniform": curve([(s, f"{R}/20261124_B0u_sb18", "adaptive_global") for s in S], "superblue18"),
    "probe": curve([(s, f"{R}/20261124_P_superblue18_s{s}", "adaptive_global") for s in S], "superblue18"),
}
N["f1.sb1"] = {
    "baseline": curve([(s, f"{R}/20261121_superblue1_repro", "fixed_global") for s in S], "superblue1"),
    "adaptive": curve([(s, f"{R}/20261121_superblue1_repro", "adaptive_global") for s in S], "superblue1"),
    "dfheavy_frozen": curve([(s, f"{R}/20261122_dfheavy_superblue1", "fixed_global") for s in S], "superblue1"),
    "df33_warm": curve([(s, f"{R}/20261122_warmstart_dfinit", "adaptive_global") for s in S], "superblue1"),
    "hier_heavy": curve([(s, f"{R}/20261124_H1_hierheavy_adapt", "adaptive_global") for s in S], "superblue1"),
    "dfhier": curve([(s, f"{R}/20261124_H2_dfhierheavy_adapt", "adaptive_global") for s in S], "superblue1"),
    "probe": curve([(s, f"{R}/20261124_P_superblue1_s{s}", "adaptive_global") for s in S], "superblue1"),
}

# ---- fig4: evaluation frequency (seeds 3/7) -------------------------------
N["f4"] = {}
for iv, root in [(50, f"{R}/20261122_eval50"), (100, f"{R}/20261122_eval100"),
                 (200, f"{R}/20261119_174820")]:
    N["f4"][str(iv)] = curve([(s, root, "adaptive_global") for s in ["3", "7"]], "superblue18")

# ---- fig2: weight trajectory (15000 eps, seed 3) --------------------------
series = pg.weights_series(f"{R}/20261123_ep15000", "superblue18", "3")
upd = [x for x in series if x["episode"] > 0]
N["f2"] = {
    "df_start": 0.33, "df_end": round(series[-1]["df"], 3),
    "reg_start": 0.19, "reg_end": round(series[-1]["reg"], 3),
    "df_at_2000": round(next(x["df"] for x in series if x["episode"] >= 2000), 3),
    "df_at_6000": round(next(x["df"] for x in series if x["episode"] >= 6000), 3),
    "corr_df_last": round(series[-1]["corr_df"], 2),
    "corr_reg_last": round(series[-1]["corr_reg"], 2),
    "n_obs": len(series),
}

# ---- fig3: probe correlations --------------------------------------------
N["f3"] = {}
for bench, seeds in [("superblue18", ["3", "7"]), ("superblue1", ["3", "7", "11"])]:
    N["f3"][bench] = {s: probe_corr(bench, s) for s in seeds}

# ---- fig5: final weights per arm ----------------------------------------
arms = {
    "baseline": (f"{R}/20261119_174820", "fixed_global"),
    "adaptive_orig": (f"{R}/20261119_174820", "adaptive_global"),
    "uniform": (f"{R}/20261124_B0u_sb18", "adaptive_global"),
    "dfheavy_frozen": (f"{R}/20261121_dfheavy", "fixed_global"),
    "df33_warm": (f"{R}/20261122_warmstart_dfinit", "adaptive_global"),
    "df40_warm": (f"{R}/20261123_dfscan_040", "adaptive_global"),
    "df50_warm": (f"{R}/20261123_dfscan_050", "adaptive_global"),
    "hier_heavy": (f"{R}/20261124_H1_hierheavy_adapt", "adaptive_global"),
    "dfhier": (f"{R}/20261124_H2_dfhierheavy_adapt", "adaptive_global"),
    "probe": None,
}
N["f5.weights"] = {}
for name, spec_ in arms.items():
    if name == "probe":
        picks = [weights_final(f"{R}/20261124_P_superblue18_s{s}", "superblue18", s) for s in S]
    elif spec_[1] == "fixed_global" and name == "baseline":
        N["f5.weights"][name] = {"reg": 0.45, "hier": 0.20, "df": 0.15, "wire": 0.15}
        continue
    else:
        picks = [weights_final(spec_[0], "superblue18", s, spec_[1]) for s in S]
    picks = [p for p in picks if p]
    if picks:
        N["f5.weights"][name] = {k: round(statistics.mean(p[k] for p in picks), 3)
                                 for k in ["reg", "hier", "df", "wire"]}

# ---- fig7: probe vs B0 paired ------------------------------------------
N["f7.sb18.pairs"] = pair("superblue18", f"{R}/20261124_B0_sb18", f"{R}/20261124_P_superblue18_s")
N["f7.sb1.pairs"] = pair("superblue1", f"{R}/20261124_B0_sb1", f"{R}/20261124_P_superblue1_s")
N["f7.sb18.means"] = {
    "b0": N["f1.sb18"]["probe"] and curve([(s, f"{R}/20261124_B0_sb18", "adaptive_global") for s in S], "superblue18"),
    "uniform": N["f1.sb18"]["uniform"],
    "probe": N["f1.sb18"]["probe"],
}
N["f7.sb1.means"] = {
    "b0": curve([(s, f"{R}/20261124_B0_sb1", "adaptive_global") for s in S], "superblue1"),
    "probe": N["f1.sb1"]["probe"],
}

# ---- fig8: training budget ---------------------------------------------
N["f8"] = {
    "fixed_1500": curve([(s, f"{R}/global_multidesign_legacy_20261008_111740", "fixed_global") for s in S], "superblue18"),
    "orig_3000": N["f1.sb18"]["adaptive"],
    "orig_10000": curve([(s, f"{R}/20261122_ep10000", "adaptive_global") for s in S], "superblue18"),
    "warm_3000": N["f1.sb18"]["df33_warm"],
    "warm_15000": curve([(s, f"{R}/20261123_ep15000", "adaptive_global") for s in ["3", "7"]], "superblue18"),
}


# ---- f9: warm 组的「起点 vs 终点」（修正标签用）---------------------------
WARM_ARMS = [
    ("df=.33 warm", f"{R}/20261122_warmstart_dfinit", 0.33),
    ("df=.40 warm", f"{R}/20261123_dfscan_040", 0.40),
    ("df=.50 warm", f"{R}/20261123_dfscan_050", 0.50),
]
N["f9"] = {}
for label, root, init_df in WARM_ARMS:
    finals, corrs, avgs, bests = [], [], [], []
    for s in S:
        w = weights_final(root, "superblue18", s)
        c = probe_corr_like(root, "superblue18", s)
        if w:
            finals.append(w)
        if c:
            corrs.append(c)
        import glob as _g, csv as _csv
        fs = sorted(_g.glob(f"{root}/adaptive_global/superblue18/seed_{s}/"
                            "output/rl_logs/superblue18/*/reward_weights.csv"),
                    key=os.path.getmtime)
        if fs:
            rows = list(_csv.DictReader(open(fs[-1])))
            avgs.append(statistics.mean(float(r["weight_df"]) for r in rows))
    eps, bs, fin = pg.best_final_curves(
        [(s, root, "adaptive_global") for s in S], "superblue18")
    N["f9"][label] = {
        "init_df": init_df,
        "final": {k: round(statistics.mean(p[k] for p in finals), 3) for k in
                  ["reg", "hier", "df", "wire"]} if finals else None,
        "corr": {k: round(statistics.mean(p[k] for p in corrs), 2) for k in
                 ["reg", "hier", "df", "wire"]} if corrs else None,
        "avg_df": round(statistics.mean(avgs), 3) if avgs else None,
        "best": round(bs[-1], 1) if eps else None,
    }


# ---- f10/f11：2026-11-26 批次（E10 地形 / E8 评估调度）-------------------
def archive(relative):
    import csv as _csv
    path = os.path.join("experiment_records", relative)
    with open(path, newline="") as fh:
        return list(_csv.DictReader(fh))


def wall_mean(root, variant, bench, seeds):
    """从 matrix 的 summary.csv 取墙钟均值（秒）。"""
    import csv as _csv
    path = os.path.join(root, "summary.csv")
    if not os.path.isfile(path):
        return None
    values = []
    for row in _csv.DictReader(open(path)):
        if (row.get("variant") == variant and row.get("benchmark") == bench
                and row.get("status") == "SUCCESS"):
            try:
                values.append(int(float(row["duration_seconds"])))
            except (KeyError, ValueError):
                pass
    return round(statistics.mean(values)) if values else None


_e10 = archive("20261126_e10_grid/grid_summary.csv")
_cells = []
for _r in _e10:
    _cells.append({
        "df": float(_r["df"]), "hier": float(_r["hier"]), "reg": float(_r["reg"]),
        "best": round(float(_r["best_gp_hpwl"]) / 1e6, 2),
        "final": round(float(_r["final_gp_hpwl"]) / 1e6, 2),
        "pct": round(float(_r["pct_vs_baseline"]), 2),
        "seeds": _r["seeds"], "n_eval": _r["evals"],
        "config": _r["config"],
    })
_champ = min(_cells, key=lambda c: c["best"])
N["f10.e10_terrain"] = {
    "baseline": {"fixed_global_sb18": BASE["superblue18"],
                 "label": "fixed_global, seeds 3/7/11 (R1)"},
    "seed_scope": "seed 3 only (screening) — 补 seed 7/11 前不能下结论",
    "excluded": [{"df": 0.50, "hier": 0.30,
                  "reason": "reg = 0.95 - df - hier - 0.15 = 0（退化，未跑）"}],
    "n_cells": len(_cells),
    "champion": _champ,
    "cells": sorted(_cells, key=lambda c: c["best"]),
    "flat_row": sorted({c["best"] for c in _cells if c["df"] == 0.20}),
}

_e8 = {r["config"]: r for r in archive("20261126_e8_eval_schedule/arm_summary.csv")}
_cb, _cf = pg.best_final(f"{R}/20261119_174820", "adaptive_global", "superblue18")
_ctrl_best = statistics.mean(_cb)
N["f11.e8"] = {
    "baseline_label": "fixed-200, 15 evals (A arm)",
    "control": {
        "n_eval": 15,
        "best": round(_ctrl_best, 1),
        "final": round(statistics.mean(_cf), 1),
        "wall_s": wall_mean(f"{R}/20261119_174820", "adaptive_global", "superblue18", S),
    },
    "arms": {
        name: {
            "n_eval": row["evals"],
            "invalid": row["invalid"],
            "best": round(float(row["best_gp_hpwl"]), 1),
            "final": round(float(row["final_gp_hpwl"]), 1),
            "pct_vs_control": round(100 * (float(row["best_gp_hpwl"]) - _ctrl_best) / _ctrl_best, 2),
            "wall_s": int(float(row["wall"])),
        }
        for name, row in _e8.items()
    },
}


# ---- f12: E3 — superblue1 uniform 对照 ------------------------------------
def _per_seed_roots(template, variant="adaptive_global", bench="superblue1"):
    """返回 (bests, finals, seeds, partial_seeds)。partial = 该 run 没有 SUCCESS 标记。"""
    bests, finals, seeds, partial = [], [], [], []
    for s in S:
        root = template.format(s)
        b, f = pg.best_final(root, variant, bench, [s])
        if not b:
            continue
        bests += b
        seeds.append(s)
        done = glob.glob(os.path.join(root, "*", bench, f"seed_{s}", "SUCCESS"))
        if done:
            finals += f
        else:
            partial.append(s)
    return bests, finals, seeds, partial


_b0b, _b0f = pg.best_final(f"{R}/20261124_B0_sb1", "adaptive_global", "superblue1")
_fgb, _fgf = pg.best_final(f"{R}/20261121_superblue1_repro", "fixed_global", "superblue1")
_ub, _uf, _useeds, _upartial = _per_seed_roots(f"{R}/20261126_sb1_unif_s{{}}")
_pb, _pf, _pseeds, _ppartial = _per_seed_roots(f"{R}/20261124_P_superblue1_s{{}}")


def _arm(bests, finals, seeds, ref, partial=()):
    if not bests:
        return None
    mean = statistics.mean(bests)
    return {"seeds": seeds, "n": len(bests),
            "partial_seeds": list(partial),
            "best": round(mean, 1),
            "final": round(statistics.mean(finals), 1) if finals else None,
            "final_n": len(finals),
            "pct_vs_ref": round(100 * (mean - ref) / ref, 2)}


N["f12.e3_sb1"] = {
    "baseline_fixed_global": round(statistics.mean(_fgb), 1),
    "baseline_B0": round(statistics.mean(_b0b), 1),
    "arm_B0": _arm(_b0b, _b0f, S, statistics.mean(_b0b)),
    "arm_probe_P": _arm(_pb, _pf, _pseeds, statistics.mean(_b0b), _ppartial),
    "arm_uniform": _arm(_ub, _uf, _useeds, statistics.mean(_b0b), _upartial),
    "arm_uniform_vs_fixed": (round(100 * (statistics.mean(_ub) - statistics.mean(_fgb))
                                   / statistics.mean(_fgb), 2) if _ub else None),
    "note": ("seed 7 首次因 OpenTimer flaky(rc=134) 失败；RESUME 重跑到 ep2800 后"
             "被误杀（pkill 打到 tmux server），因此 s7 只有 best、没有 final。"
             "best 仍有效（ep1200 的 575.01M，之后 8 次评估都没更低）。"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="reports/fig_numbers")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    path = os.path.join(args.outdir, "fig_numbers.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(N, fh, ensure_ascii=False, indent=2)
    print("wrote", path)


if __name__ == "__main__":
    main()
