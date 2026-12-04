#!/usr/bin/env python3
"""Congestion info-mask diagnostics (0 GPU).

Part A (env sanity): build a PlaceEnv on a benchmark, roll out N steps with
random legal actions, and report per-step congestion-mask stats, pixel-level
correlations vs the existing reward masks, and per-step compute time.

Part B (potential): reconstruct occupancy from archived best layouts
(best_gp_hpwl_macro_pos.pt) and correlate congestion features with the run's
best gp_hpwl across runs of the same circuit. This measures whether the
congestion signal is predictive of final quality before spending any GPU time.

Usage:
  python3 script/congestion_mask_diag.py \
      --config config/adaptive_global_e200.yaml --benchmark superblue18 --steps 60 \
      --arch-root long_runs --grid 224
"""
import argparse
import csv
import glob
import json
import os
import sys
import time

import numpy as np
import yaml


def gaussian_blur(occ, sigma):
    occ = np.asarray(occ, dtype=np.float64)
    radius = max(1, int(round(3.0 * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel = np.exp(-(x * x) / (2.0 * sigma * sigma))
    kernel /= kernel.sum()
    blurred = np.apply_along_axis(lambda r: np.convolve(r, kernel, mode='same'), 1, occ)
    blurred = np.apply_along_axis(lambda c: np.convolve(c, kernel, mode='same'), 0, blurred)
    return blurred


def rankdata(values):
    order = np.argsort(values, kind='mergesort')
    ranks = np.empty(len(values), dtype=np.float64)
    ranks[order] = np.arange(len(values), dtype=np.float64)
    # average ties
    sorted_vals = values[order]
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and sorted_vals[j + 1] == sorted_vals[i]:
            j += 1
        if j > i:
            ranks[order[i:j + 1]] = ranks[order[i:j + 1]].mean()
        i = j + 1
    return ranks


def pearson(a, b):
    a = a - a.mean()
    b = b - b.mean()
    denom = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / denom) if denom > 0 else 0.0


def spearman(a, b):
    return pearson(rankdata(a), rankdata(b))


# ---------------------------------------------------------------- Part A

def part_a(args):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
    from types import SimpleNamespace
    from problem_instance import ProblemInstance
    from env_utils import create_single_env

    cfg = yaml.safe_load(open(args.config, encoding='utf-8'))
    cfg['benchmark'] = args.benchmark
    cfg['design_name'] = args.benchmark
    cfg['info_masks'] = ['congestion']
    cfg.setdefault('congestion_sigma', args.sigma)
    ns = SimpleNamespace(**cfg)

    problem = ProblemInstance(ns, ns.design_name, init=False)
    env = create_single_env(ns, problem)
    rng = np.random.default_rng(args.seed)

    names = [m for m in ns.used_masks if m != 'pos']
    rows = []
    state = env.reset()
    t_choke = time.time()
    for t in range(args.steps):
        legal = np.flatnonzero(env.masks['pos'] == 0)
        action = int(rng.choice(legal))
        t0 = time.time()
        _, _, done, _ = env.step(action)
        step_ms = (time.time() - t0) * 1000
        cong = env.info_masks_norm['congestion']
        if cong is None:
            cong = np.zeros((env.grid, env.grid))
        row = {
            'step': t,
            'cong_min': float(cong.min()),
            'cong_max': float(cong.max()),
            'cong_mean': float(cong.mean()),
            'step_ms': step_ms,
        }
        for name in names:
            other = env.masks_norm[name]
            if other is None:
                continue
            row[f'pear_{name}'] = pearson(cong.reshape(-1), other.reshape(-1))
            row[f'spear_{name}'] = spearman(cong.reshape(-1), other.reshape(-1))
        rows.append(row)
        if done:
            break
    env_ms = (time.time() - t_choke) * 1000 / max(len(rows), 1)

    agg = {}
    for name in names:
        vals = [r[f'pear_{name}'] for r in rows if f'pear_{name}' in r]
        svals = [r[f'spear_{name}'] for r in rows if f'spear_{name}' in r]
        if vals:
            agg[name] = {'pearson_mean': float(np.mean(vals)),
                         'pearson_max_abs': float(np.max(np.abs(vals))),
                         'spearman_mean': float(np.mean(svals)),
                         'spearman_max_abs': float(np.max(np.abs(svals)))}
    summary = {
        'benchmark': args.benchmark,
        'steps': len(rows),
        'avg_step_ms': env_ms,
        'cong_max_start': rows[0]['cong_max'],
        'cong_max_end': rows[-1]['cong_max'],
        'corr_vs_masks': agg,
        'rows': rows,
    }
    return summary


# ---------------------------------------------------------------- Part B

def load_macro_pos(path):
    import torch as th
    obj = th.load(path, map_location='cpu')
    if isinstance(obj, dict) and 'macro_pos' in obj:
        obj = obj['macro_pos']
    return obj


def occupancy(macro_pos, grid):
    occ = np.zeros((grid, grid), dtype=bool)
    for _, vals in macro_pos.items():
        x, y, sx, sy = [int(round(float(v))) for v in vals]
        occ[max(x, 0):x + sx, max(y, 0):y + sy] = True
    return occ


def congestion_features(macro_pos, grid, sigma):
    occ = occupancy(macro_pos, grid)
    blur = gaussian_blur(occ.astype(np.float64), sigma)
    under = float((blur * occ).sum() / max(occ.sum(), 1))
    free = blur[~occ]
    return {
        'density_under_macros': under,
        'max_blur': float(blur.max()),
        'open_free_frac': float((free < 0.02).mean()) if free.size else 0.0,
    }


def best_gp_hpwl(csv_path):
    best = None
    with open(csv_path, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            try:
                valid = int(row.get('valid', 1))
            except ValueError:
                valid = 1
            if not valid:
                continue
            try:
                gp = float(row['gp_hpwl'])
            except (KeyError, ValueError):
                continue
            if gp <= 0:
                continue
            best = gp if best is None else min(best, gp)
    return best


def part_b(args):
    layouts = glob.glob(os.path.join(
        args.arch_root, '2026*', '**', args.benchmark, '*', 'placement',
        'best_gp_hpwl_macro_pos.pt'),
        recursive=True)
    rows = []
    for path in sorted(layouts):
        run_dir = os.path.dirname(os.path.dirname(path))  # placement/ -> run dir
        csv_path = os.path.join(run_dir, 'physical_evaluations.csv')
        if not os.path.exists(csv_path):
            continue
        best = best_gp_hpwl(csv_path)
        if best is None:
            continue
        macro_pos = load_macro_pos(path)
        feats = congestion_features(macro_pos, args.grid, args.sigma)
        feats['best_gp_hpwl'] = best
        feats['run'] = os.path.relpath(run_dir, args.arch_root)
        rows.append(feats)
    if len(rows) < 4:
        return {'benchmark': args.benchmark, 'n_runs': len(rows),
                'note': 'too few runs for correlation', 'rows': rows}
    gp = np.array([r['best_gp_hpwl'] for r in rows])
    out = {'benchmark': args.benchmark, 'n_runs': len(rows), 'features': {}}
    for key in ('density_under_macros', 'max_blur', 'open_free_frac'):
        vals = np.array([r[key] for r in rows])
        out['features'][key] = {
            'spearman_vs_best_gp': spearman(vals, gp),
            'feature_range': [float(vals.min()), float(vals.max())],
        }
    out['rows'] = rows
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='config/adaptive_global_e200.yaml')
    parser.add_argument('--benchmark', default='superblue18')
    parser.add_argument('--steps', type=int, default=60)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--sigma', type=float, default=5.0)
    parser.add_argument('--grid', type=int, default=224)
    parser.add_argument('--arch-root', default='long_runs')
    parser.add_argument('--skip-a', action='store_true')
    parser.add_argument('--skip-b', action='store_true')
    parser.add_argument('--output', default=None)
    args = parser.parse_args()

    report = {}
    if not args.skip_a:
        print('[diag] Part A: env rollout sanity ...')
        report['part_a'] = part_a(args)
        pa = report['part_a']
        print(f"[diag] steps={pa['steps']} avg_step={pa['avg_step_ms']:.1f}ms "
              f"cong_max {pa['cong_max_start']:.3f} -> {pa['cong_max_end']:.3f}")
        for name, corr in pa['corr_vs_masks'].items():
            print(f"[diag] corr(cong, {name}): pearson mean {corr['pearson_mean']:+.3f} "
                  f"max|.| {corr['pearson_max_abs']:.3f} | spearman mean {corr['spearman_mean']:+.3f} "
                  f"max|.| {corr['spearman_max_abs']:.3f}")
    if not args.skip_b:
        print('[diag] Part B: archived-layout potential ...')
        report['part_b'] = part_b(args)
        pb = report['part_b']
        print(f"[diag] runs={pb['n_runs']}")
        for key, res in pb.get('features', {}).items():
            print(f"[diag] {key}: spearman vs best_gp_hpwl = {res['spearman_vs_best_gp']:+.3f} "
                  f"range [{res['feature_range'][0]:.4f}, {res['feature_range'][1]:.4f}]")
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print(f'[diag] wrote {args.output}')


if __name__ == '__main__':
    main()
