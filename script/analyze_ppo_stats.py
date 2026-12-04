#!/usr/bin/env python3
"""把内层训练信号（ppo_stats.csv）和物理评估（physical_evaluations.csv）对齐，
看哪些信号能预测"下一次评估会不会变好"——为"用内层信号触发外部评估"提供依据。

信号（`agent.py::_write_ppo_stats` 每次 PPO 更新落一行）：
    action_loss / value_loss / entropy / kl_abs / clip_frac / adv_std / adv_absmean / critic_ev

分析三件事（全部离线，0 GPU）：
  1. **与下一次评估的相关性**：对每条评估，取它之前最近一次 PPO 更新的信号，
     与「下一次评估相对当前 best 的改善量 Δ」求 Spearman。
  2. **趋势拐点**：用熵/KL 的移动均值判断"策略是否已稳定"，与 best 的改善速度对齐。
  3. **触发模拟**：用"KL 低于阈值且熵平台"当触发条件，算它相对固定间隔
     多/少评估了几次、以及是否落在真正改善的点上（命中率）。

用法：
    /usr/bin/python3 script/analyze_ppo_stats.py --pattern '2026120*_surtrig_sb4_*'
    /usr/bin/python3 script/analyze_ppo_stats.py --run long_runs/<某 run> --csv
"""

import argparse
import csv
import glob
import os
import statistics as st

SIGNALS = ["action_loss", "value_loss", "entropy", "kl_abs", "clip_frac",
           "adv_std", "adv_absmean", "critic_ev"]


def read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def find_pairs(pattern):
    """返回 [(run_dir, ppo_stats.csv, physical_evaluations.csv)]，按 seed 分组。"""
    out = []
    for run in sorted(glob.glob(f"long_runs/{pattern}")):
        ppo = glob.glob(os.path.join(run, "**", "ppo_stats.csv"), recursive=True)
        pe = glob.glob(os.path.join(run, "**", "physical_evaluations.csv"), recursive=True)
        if ppo and pe:
            out.append((run, sorted(ppo)[0], sorted(pe)[0]))
    return out


def spearman(x, y):
    try:
        from scipy.stats import spearmanr
        r = spearmanr(x, y).statistic
        return float(r) if r == r else float("nan")
    except Exception:
        n = len(x)
        if n < 3:
            return float("nan")
        rx = {v: i for i, v in enumerate(sorted(x))}
        ry = {v: i for i, v in enumerate(sorted(y))}
        a = [rx[v] for v in x]
        b = [ry[v] for v in y]
        ma, mb = st.mean(a), st.mean(b)
        num = sum((i - ma) * (j - mb) for i, j in zip(a, b))
        den = (sum((i - ma) ** 2 for i in a) * sum((j - mb) ** 2 for j in b)) ** 0.5
        return num / den if den else float("nan")


def analyse(run, ppo_path, pe_path, kl_thr, ent_tol):
    ppo = [r for r in read_csv(ppo_path) if r.get("episode")]
    pe = [r for r in read_csv(pe_path) if r.get("gp_hpwl")]
    if not ppo or not pe:
        return None
    ppo.sort(key=lambda r: int(r["episode"]))
    evals = sorted((int(r["episode"]), float(r["gp_hpwl"]), r.get("valid", "1"))
                   for r in pe)
    evals = [(e, v) for e, v, ok in evals if ok not in ("0", "False", "false")]

    # 每条评估 → 它之前最近一次更新的信号
    rows = []
    for ep, val in evals:
        prev = [r for r in ppo if int(r["episode"]) <= ep]
        if not prev:
            continue
        last = prev[-1]
        rows.append({"episode": ep, "gp_hpwl": val,
                     **{k: float(last[k]) for k in SIGNALS if last.get(k) not in (None, "")}})
    if len(rows) < 4:
        return None

    # 改善量：Δ = 前一 best − 本次值（正 = 更好）
    best, deltas = None, []
    for r in rows:
        prev_best = best
        best = r["gp_hpwl"] if best is None else min(best, r["gp_hpwl"])
        deltas.append(None if prev_best is None else prev_best - r["gp_hpwl"])
    idx = [i for i, d in enumerate(deltas) if d is not None]
    rhos = {}
    for k in SIGNALS:
        if all(k in rows[i] for i in idx) and len(idx) > 3:
            rhos[k] = spearman([rows[i][k] for i in idx], [deltas[i] for i in idx])

    # 触发模拟：KL 低 + 熵接近平台 ⇒ 认为"策略已稳定，值得看 PPA"
    hits, trig, evals_n = 0, 0, len(rows)
    ent = [r.get("entropy", float("nan")) for r in rows]
    for i in range(2, len(rows)):
        kl_ok = rows[i].get("kl_abs", 1e9) < kl_thr
        ent_plateau = abs(ent[i] - ent[i - 1]) < ent_tol
        if kl_ok and ent_plateau:
            trig += 1
            if deltas[i] is not None and deltas[i] > 0:
                hits += 1

    return {"run": os.path.basename(run), "evals": evals_n,
            "updates": len(ppo), "rhos": rhos,
            "trigger_count": trig, "trigger_hits": hits}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pattern", default="2026120*_surtrig_sb4_*")
    ap.add_argument("--run", default=None)
    ap.add_argument("--kl-thr", type=float, default=0.02)
    ap.add_argument("--ent-tol", type=float, default=0.01)
    ap.add_argument("--csv", action="store_true")
    args = ap.parse_args()

    if args.run:
        ppo = glob.glob(os.path.join(args.run, "**", "ppo_stats.csv"), recursive=True)
        pe = glob.glob(os.path.join(args.run, "**", "physical_evaluations.csv"), recursive=True)
        pairs = [(args.run, sorted(ppo)[0], sorted(pe)[0])] if ppo and pe else []
    else:
        pairs = find_pairs(args.pattern)
    if not pairs:
        raise SystemExit("没有找到同时含 ppo_stats.csv 与 physical_evaluations.csv 的 run")

    results = [r for r in (analyse(*p, args.kl_thr, args.ent_tol) for p in pairs) if r]
    if not results:
        raise SystemExit("数据不足以分析（每 run 至少需要 4 次评估 + 对应更新）")

    print(f"{'run':44s} {'evals':>5s} {'updates':>7s} " +
          " ".join(f"{k[:9]:>10s}" for k in SIGNALS))
    for r in results:
        print(f"{r['run'][:44]:44s} {r['evals']:5d} {r['updates']:7d} " +
              " ".join(f"{r['rhos'].get(k, float('nan')):+10.2f}" for k in SIGNALS))
    print("\n（表中是：信号 vs 「本次评估相对前一 best 的改善量」的 Spearman；"
          "正 = 信号大时更容易改善）")

    trig = sum(r["trigger_count"] for r in results)
    hits = sum(r["trigger_hits"] for r in results)
    print(f"\n触发模拟（KL<{args.kl_thr} 且熵变化<{args.ent_tol}）："
          f"共触发 {trig} 次，其中 {hits} 次对应真实改善 "
          f"（命中率 {100*hits/trig:.0f}%）" if trig else "\n触发模拟：未触发（阈值太严）")


if __name__ == "__main__":
    main()
