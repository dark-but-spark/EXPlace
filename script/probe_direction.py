#!/usr/bin/env python3
"""Turn a short probe run's learned weights into a warm-start config.

Probe workflow (fixed total budget):

    1. run ``adaptive_global_probe500`` (500 episodes, evaluation_interval 50)
       -> 10 physical evaluations, 7 weight updates, ~15-60 min per design
    2. this script reads that run's ``reward_weights.csv`` and writes a config
       whose ``trade_off_coeff`` is the probe direction
    3. run that config for ``--episode`` episodes (default 3000) with the same
       ``ppa_correlation`` mode, so the probe direction becomes the prior
    4. compare against ``adaptive_global_base3500`` at the same total budget

The probe row is chosen by ``--select``:

    last    final row of the probe (default)
    best    row at the observation where the summed positive correlation of the
            learnable masks is largest (least noisy direction)

Direction vs magnitude: the Spearman correlations in ``corr_*`` decide the
*ordering* of the masks; the stored ``weight_*`` values already encode that
ordering through the softmax, so they are used directly as ``trade_off_coeff``.
"""

import argparse
import csv
import sys
from pathlib import Path

MASK_ORDER = ["reg", "hier", "df", "wire", "port"]
LEARNABLE = ["reg", "hier", "df", "wire"]


def load_rows(path):
    with Path(path).open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"no rows in {path}")
    return rows


def _num(row, key, default=0.0):
    try:
        value = row.get(key, "")
        return float(value) if value not in ("", None) else default
    except (TypeError, ValueError):
        return default


def weighted_rows(rows):
    """Rows that actually triggered an update, ignoring the episode-0 seed row."""
    return [r for r in rows if int(_num(r, "updated")) == 1]


def select_row(rows, mode):
    updated = weighted_rows(rows)
    if not updated:
        raise ValueError(
            "probe produced no weight update; raise episode/evaluation_interval "
            "or lower reward_weight_min_observations"
        )
    if mode == "last":
        return updated[-1]
    if mode == "best":
        def score(row):
            return sum(max(_num(row, f"corr_{name}"), 0.0) for name in LEARNABLE)
        return max(updated, key=score)
    raise ValueError(f"unknown select mode: {mode}")


def direction_from_row(row):
    weights = {name: _num(row, f"weight_{name}") for name in MASK_ORDER}
    corr = {name: _num(row, f"corr_{name}") for name in LEARNABLE}
    total = sum(weights.values())
    if total <= 0:
        raise ValueError(f"degenerate weights in probe row: {weights}")
    weights = {name: value * (1.0 / total) for name, value in weights.items()}
    ranking = sorted(LEARNABLE, key=lambda name: corr[name], reverse=True)
    return weights, corr, ranking


def rewrite_config(template, output, weights, name):
    text = Path(template).read_text(encoding="utf-8")
    lines = text.splitlines()
    coeff = ", ".join(f"{weights[mask]:.4f}" for mask in MASK_ORDER)
    replaced_name = replaced_coeff = False
    for index, line in enumerate(lines):
        if line.startswith("name:"):
            lines[index] = f"name: {name}"
            replaced_name = True
        elif line.startswith("trade_off_coeff"):
            lines[index] = (
                f"trade_off_coeff: [{coeff}]  # probe-derived warm start"
            )
            replaced_coeff = True
    if not (replaced_name and replaced_coeff):
        raise ValueError("template is missing a name or trade_off_coeff line")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("reward_weights_csv", type=Path)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--name", default="adaptive_global_probe_warm")
    parser.add_argument("--episode", type=int, default=3000,
                        help="episodes for the main run written into the config")
    parser.add_argument("--select", choices=["last", "best"], default="last")
    args = parser.parse_args(argv)

    rows = load_rows(args.reward_weights_csv)
    row = select_row(rows, args.select)
    weights, corr, ranking = direction_from_row(row)
    rewrite_config(args.template, args.output, weights, args.name)

    # The main run only needs `episode` overridden when a different length is used.
    text = Path(args.output).read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(text):
        if line.startswith("episode:"):
            text[index] = f"episode: {args.episode}"
    Path(args.output).write_text("\n".join(text) + "\n", encoding="utf-8")

    print(f"probe observations used : {len(weighted_rows(rows))}")
    print(f"selected episode        : {row.get('episode')}")
    print(f"correlation ranking     : {' > '.join(ranking)}")
    print("correlations            : " + ", ".join(
        f"{name}={corr[name]:+.3f}" for name in LEARNABLE))
    print("warm-start weights      : " + ", ".join(
        f"{mask}={weights[mask]:.4f}" for mask in MASK_ORDER))
    print(f"wrote                   : {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
