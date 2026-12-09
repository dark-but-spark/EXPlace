#!/usr/bin/env python3
"""等一批 run 跑完，然后自动出对照表（best gp_hpwl / mean±sd / Δ vs 基线 / 判定）。

设计成"挂上去就不管"：
  * 每 `--interval` 秒扫一次所有组的状态（SUCCESS / FAILED / RUNNING / 无标记）；
  * 全部达到终态（或超时）后，出 Markdown 报告并可选自动跑后续分析；
  * 任何时刻被 kill 都不影响训练（只读 run 目录，不写 run 目录）。

组用 `name=glob` 指定，glob 匹配 long_runs 下的 RUN_ROOT：
    --groups "surrmix5=20261207_surrmix_b03_sb18_*" "fixedctrl=20261207_fixedctrl_sb4_*"

用法（服务器，后台）：
    nohup python3 script/watch_runs.py \
        --groups "unidir_ev100=20261207_unidir_*" "surrmix=20261207_surrmix_*" \
                 "fixedctrl_sb4=20261207_fixedctrl_*" "legacy=20261205_unidir_sb7_s11" \
        --baseline 272.55 --noise-sd 9.3 --interval 300 \
        --out reports/monitor_report.md >> /tmp/watch_runs.log 2>&1 &
"""

import argparse
import csv
import datetime
import glob
import os
import statistics as st
import time


def now():
    return datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    print(f"[{now()}] {msg}", flush=True)


def best_of(path):
    """一个 run 的 best gp_hpwl（只算 valid 评估），返回 (best, n_evals, n_invalid)。"""
    best, n, bad = None, 0, 0
    try:
        with open(path, newline="") as fh:
            for row in csv.DictReader(fh):
                try:
                    v = float(row["gp_hpwl"])
                except (KeyError, TypeError, ValueError):
                    continue
                n += 1
                if row.get("valid", "1") in ("0", "False", "false"):
                    bad += 1
                    continue
                best = v if best is None else min(best, v)
    except OSError:
        return None, 0, 0
    return (best / 1e6 if best is not None else None), n, bad


def seed_runs(glob_pat):
    """展开一个组：返回 [(seed, seed_dir)]。"""
    out = []
    for run in sorted(glob.glob(os.path.join("long_runs", glob_pat))):
        for sd in sorted(glob.glob(os.path.join(run, "*/*/seed_*"))):
            out.append((sd.rsplit("seed_", 1)[-1], sd, os.path.basename(run)))
    return out


def status_of(sd):
    if os.path.exists(os.path.join(sd, "SUCCESS")):
        return "SUCCESS"
    if os.path.exists(os.path.join(sd, "FAILED")):
        return "FAILED"
    if os.path.exists(os.path.join(sd, "RUNNING")):
        return "RUNNING"
    return "-"


def scan(groups, expected):
    """返回 {group: [{seed, best, evals, invalid, status, run}]} 与是否全部终态。"""
    data, all_done = {}, True
    for name, pat in groups:
        rows = []
        for seed, sd, run in seed_runs(pat):
            pe = glob.glob(os.path.join(sd, "**", "physical_evaluations.csv"), recursive=True)
            best, n, bad = best_of(pe[0]) if pe else (None, 0, 0)
            stt = status_of(sd)
            if stt not in ("SUCCESS", "FAILED"):
                all_done = False
            rows.append({"seed": seed, "best": best, "evals": n, "invalid": bad,
                         "status": stt, "run": run, "exp": expected.get(name)})
        data[name] = rows
    return data, all_done


def progress_line(data):
    parts = []
    for name, rows in data.items():
        done = sum(1 for r in rows if r["status"] == "SUCCESS")
        fail = sum(1 for r in rows if r["status"] == "FAILED")
        ev = [r["evals"] for r in rows]
        parts.append(f"{name}: {done}/{len(rows)}✅ {fail}✗ evals={ev}")
    return " | ".join(parts)


def report(data, baseline, noise, path):
    lines = [f"# 运行监控报告（{now()}）", ""]
    lines.append(f"基线 = {baseline}M；噪声底（1 sd）= {noise}M；判据 |Δ| > {noise}M")
    lines.append("")
    for name, rows in data.items():
        ok = [r for r in rows if r["best"] is not None]
        lines.append(f"## {name}（{len(rows)} 个 seed，{len(ok)} 个有结果）")
        lines.append("")
        lines.append("| seed | best (M) | evals | invalid | status | run |")
        lines.append("|---|---|---|---|---|---|")
        for r in sorted(rows, key=lambda x: x["seed"]):
            b = "—" if r["best"] is None else f"{r['best']:.2f}"
            lines.append(f"| {r['seed']} | {b} | {r['evals']} | {r['invalid']} | "
                         f"{r['status']} | {r['run'][:34]} |")
        if len(ok) >= 2:
            xs = [r["best"] for r in ok]
            m, sd = st.mean(xs), st.pstdev(xs)
            se = sd / len(xs) ** 0.5
            d = m - baseline
            verdict = "**有信号**" if abs(d) > noise else "噪声内"
            lines.append("")
            lines.append(f"**mean = {m:.2f} ± {sd:.2f}M（SE {se:.2f}，n={len(xs)}）；"
                         f"Δ vs {baseline} = {d:+.2f}M → {verdict}**")
        elif len(ok) == 1:
            lines.append("")
            lines.append(f"（只有 1 个 seed 有结果：{ok[0]['best']:.2f}M，无法算 sd）")
        lines.append("")
    failed = [r for rows in data.values() for r in rows if r["status"] == "FAILED"]
    if failed:
        lines.append("## 需要重跑的 seed")
        lines.append("")
        for r in failed:
            lines.append(f"- `{r['run']}` seed {r['seed']}（FAILED；多为 OpenTimer flaky，"
                         f"用 RESUME=1 重跑）")
        lines.append("")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    log(f"wrote {path}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", nargs="+", required=True, help="name=glob")
    ap.add_argument("--baseline", type=float, default=272.55)
    ap.add_argument("--noise-sd", type=float, default=9.3)
    ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--timeout-h", type=float, default=48.0)
    ap.add_argument("--out", default="reports/monitor_report.md")
    ap.add_argument("--rerun-direction-library", action="store_true",
                    help="全部跑完后重跑 extract_direction_library.py")
    ap.add_argument("--expected-evals", default="",
                    help="手动指定每 seed 的期望评估数，如 unidir_ev100=30,surrmix=15")
    args = ap.parse_args()

    groups = []
    for spec in args.groups:
        name, pat = spec.split("=", 1)
        groups.append((name, pat))
    expected = {}
    for spec in filter(None, args.expected_evals.split(",")):
        k, v = spec.split("=")
        expected[k.strip()] = int(v)

    log(f"watch start: {len(groups)} 组，interval={args.interval}s，"
        f"timeout={args.timeout_h}h，baseline={args.baseline}M")
    deadline = time.time() + args.timeout_h * 3600
    while True:
        data, all_done = scan(groups, expected)
        log(progress_line(data))
        if all_done:
            log("all runs reached a terminal state")
            break
        if time.time() > deadline:
            log("timeout reached; reporting partial results")
            break
        time.sleep(args.interval)

    text = report(data, args.baseline, args.noise_sd, args.out)
    print("\n" + text, flush=True)

    if args.rerun_direction_library:
        log("re-running extract_direction_library.py")
        rc = os.system("/usr/bin/python3 script/extract_direction_library.py long_runs "
                       "--early-k 5 --output reports/direction_library/direction_library.json "
                       "> reports/direction_library/direction_library.txt 2>&1")
        log(f"direction library rc={rc}")


if __name__ == "__main__":
    main()
