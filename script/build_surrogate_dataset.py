#!/usr/bin/env python3
"""Build a unified (proxy-cost -> PPA) dataset from EXPlace matrix runs.

Physical evaluations are the authoritative PPA source
(``physical_evaluations.csv``, one row per ``evaluation_interval`` episode).
``eval_metrics.csv`` logs proxy costs every batch, so we join the two on the
episode number to recover the (proxy-cost, PPA) pairs at real evaluation points.

Caveat: the proxy costs written to ``eval_metrics.csv`` come from the rollout
``reward_info`` while the PPA comes from the inference trajectory that was
actually placed, so the pairing is "same-policy, different-sample". Correlations
here are attenuated lower bounds. The learner's ``reward_weights.csv``
``corr_*`` columns use the aligned trajectory costs and are the tighter signal.

Usage:
    python script/build_surrogate_dataset.py RUN_ROOT [RUN_ROOT ...] \
        --output-dir DIR
"""

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
from scipy import stats


PROXY_COLUMNS = {
    "hpwl": "wire",
    "hierarchy_cost": "hier",
    "regularity": "reg",
    "df_cost": "df",
    "port_cost": "port",
}
PPA_COLUMNS = ["gp_hpwl", "tns", "wns"]
MASKS = ["reg", "hier", "df", "wire", "port"]


def discover_tasks(run_roots):
    tasks = []
    for root in run_roots:
        root = Path(root)
        for phys in sorted(root.glob("*/**/seed_*/output/rl_logs/*/*/physical_evaluations.csv")):
            parts = phys.relative_to(root).parts
            seed_index = next(i for i, p in enumerate(parts) if p.startswith("seed_"))
            variant = parts[seed_index - 2]
            benchmark = parts[seed_index - 1]
            seed = parts[seed_index].removeprefix("seed_")
            tasks.append((root, phys, variant, benchmark, seed))
    return tasks


def extract(tasks):
    header = ["variant", "benchmark", "seed", "episode"] + MASKS + PPA_COLUMNS
    rows = []
    for root, phys_path, variant, benchmark, seed in tasks:
        with phys_path.open(newline="") as stream:
            phys_rows = list(csv.DictReader(stream))
        if not phys_rows:
            continue
        eval_path = phys_path.with_name("eval_metrics.csv")
        if not eval_path.is_file():
            continue
        with eval_path.open(newline="") as stream:
            eval_rows = {r["episode"]: r for r in csv.DictReader(stream)}

        for pr in phys_rows:
            episode = pr["episode"]
            er = eval_rows.get(episode)
            if er is None:
                continue
            if pr.get("valid", "1").strip().lower() in {"0", "false", "no"}:
                continue
            try:
                gp = float(pr["gp_hpwl"])
            except (TypeError, ValueError):
                continue
            if gp <= 0:
                continue
            values = {"variant": variant, "benchmark": benchmark,
                      "seed": int(seed), "episode": int(float(episode))}
            for proxy_col, mask in PROXY_COLUMNS.items():
                values[mask] = float(er[proxy_col])
            values["gp_hpwl"] = gp
            values["tns"] = float(pr["tns"])
            values["wns"] = float(pr["wns"])
            rows.append(values)
    return rows, header


def write_dataset(path, rows, header):
    with open(path, "w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)


def correlations(rows, group_key=None):
    groups = {}
    if group_key is None:
        groups["all"] = rows
    else:
        for row in rows:
            groups.setdefault(row[group_key], []).append(row)

    results = {}
    for group, group_rows in sorted(groups.items()):
        results[group] = {}
        for mask in MASKS:
            x = np.array([r[mask] for r in group_rows], dtype=float)
            results[group][mask] = {}
            for ppa in PPA_COLUMNS:
                y = np.array([r[ppa] for r in group_rows], dtype=float)
                if len(x) < 3 or np.ptp(x) <= 1e-12 or np.ptp(y) <= 1e-12:
                    rho = tau = float("nan")
                else:
                    rho, _ = stats.spearmanr(x, y)
                    tau, _ = stats.kendalltau(x, y)
                results[group][mask][ppa] = (rho, tau)
    return results


def print_correlations(results):
    for group, by_mask in results.items():
        print(f"\n=== {group} (n shown per proxy) ===")
        print(f"{'proxy':6} | {'metric':9} | {'Spearman':>8} | {'Kendall':>8}")
        for mask in MASKS:
            for ppa in PPA_COLUMNS:
                rho, tau = by_mask[mask][ppa]
                print(f"{mask:6} | {ppa:9} | {rho:8.3f} | {tau:8.3f}")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("run_roots", nargs="+", type=Path)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    tasks = discover_tasks(args.run_roots)
    if not tasks:
        print("error: no physical_evaluations.csv files found", file=sys.stderr)
        return 2

    rows, header = extract(tasks)
    print(f"collected {len(rows)} evaluation rows from {len(tasks)} tasks")

    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        write_dataset(args.output_dir / "surrogate_dataset.csv", rows, header)
        print(f"wrote {args.output_dir / 'surrogate_dataset.csv'}")

    print("\n# per-benchmark correlations")
    print_correlations(correlations(rows, group_key="benchmark"))
    print("\n# overall correlations")
    print_correlations(correlations(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
