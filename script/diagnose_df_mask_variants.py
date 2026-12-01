#!/usr/bin/env python3
"""DAS-MP 第 0 步：离线诊断 df 掩码变体（0 GPU）。

要回答三个问题，任何一个不满足就不要实现 DAS-MP：

1. **新掩码有信息吗**：把 `dataflow_mat` 按 `macro_clusters` 拆成「同簇 / 跨簇」两张后，
   它们各自的"流加权距离"与 HPWL 的相关性，比现有 single 矩阵更好吗？
2. **和 hier 共线吗**：hier 掩码本来就用簇（同簇靠近），所以"同簇"变体很可能与 hier 重复。
   若 `spearman(D_within, D_hier_proxy)` 很高（> 0.8），说明 df 与 hier 会变成同一个信号。
3. **掩码形状差异有多大**：在同一 placement 上算出 224×224 的 df 掩码，
   single vs cluster 变体的 IoU / Spearman —— IoU > 0.9 就等于没改。

数据来源（全部离线、现成）：
  preprocessed_data/<design>.pt         macro_pos / macro_clusters / dataflow_mat / ratio_x,y
  long_runs/**/model/best_gp_hpwl_macro_pos.pt   真实 placement（每个 run 一个）
  <run>/.../physical_evaluations.csv  该 placement 对应的 best GP-HPWL

用法：
  python script/diagnose_df_mask_variants.py \
      --design superblue18 --max-placements 40 --outdir reports/df_mask_diagnostic
"""

import argparse
import csv
import glob
import json
import os
import statistics as st

import numpy as np


# ---------------------------------------------------------------- 数据装载
def load_preprocessed(path):
    import torch
    data = torch.load(path, map_location="cpu", weights_only=False)
    # macro_pos is {node_id: (x, y, w, h)} in database (grid) units, and
    # id2index maps node_id -> row/col order of dataflow_mat.
    macro_pos = data["macro_pos"]
    id2index = data["id2index"]
    order = sorted(id2index.items(), key=lambda kv: kv[1])      # index -> node_id
    node_ids = [nid for nid, _ in order]
    coords = np.asarray([macro_pos[nid][:4] for nid in node_ids], dtype=np.float64)
    flow = np.asarray(data["dataflow_mat"], dtype=np.float64)
    clusters = [list(c) for c in data["macro_clusters"]]
    cluster_of = np.full(len(node_ids), -1, dtype=int)
    index_of = {nid: i for i, nid in enumerate(node_ids)}
    for cid, members in enumerate(clusters):
        for nid in members:
            if nid in index_of:
                cluster_of[index_of[nid]] = cid
    names = node_ids
    ratio = (float(data.get("ratio_x", 1.0)), float(data.get("ratio_y", 1.0)))
    return {"coords": coords, "flow": flow, "clusters": clusters,
            "cluster_of": cluster_of, "names": names, "ratio": ratio}


def split_flow(flow, cluster_of):
    """把 dataflow_mat 拆成同簇 / 跨簇两张（保持总量，便于公平比较）。"""
    same = np.zeros_like(flow)
    n = len(cluster_of)
    for a in range(n):
        ca = cluster_of[a]
        for b in range(a + 1, n):
            if flow[a, b] == 0:
                continue
            if ca >= 0 and ca == cluster_of[b]:
                same[a, b] = same[b, a] = flow[a, b]
    across = flow - same
    total = flow.sum()
    def scaled(m):
        s = m.sum()
        return m * (total / s) if s > 0 else m
    return same, across, scaled(same), scaled(across)


def load_placements(run_glob, max_n, must_contain="", node_ids=None):
    """收集 (placement tensor, best HPWL) —— 每个 run 只取 best_gp_hpwl 那一个。"""
    import torch
    rows = []
    for model_path in sorted(glob.glob(run_glob, recursive=True)):
        if must_contain and must_contain not in model_path:
            continue
        run_dir = model_path.split("/output/")[0]
        csvs = glob.glob(os.path.join(run_dir, "output/rl_logs/*/*/physical_evaluations.csv"))
        if not csvs:
            continue
        best = None
        for path in csvs:
            for row in csv.DictReader(open(path)):
                if row.get("valid", "1") != "1":
                    continue
                try:
                    value = float(row["gp_hpwl"])
                except (KeyError, TypeError, ValueError):
                    continue
                if value > 0 and (best is None or value < best):
                    best = value
        if best is None:
            continue
        pos = torch.load(model_path, map_location="cpu", weights_only=False)
        if isinstance(pos, dict):          # {node_id: (x, y, w, h)} in grid units
            order = node_ids or sorted(pos)
            keep = [k for k in order if k in pos]
            arr = np.asarray([np.asarray(pos[k])[:2] for k in keep], dtype=np.float64)
        else:                              # already an (N, >=2) array
            arr = np.asarray(pos, dtype=np.float64)
            if arr.ndim != 2 or arr.shape[1] < 2:
                continue
            arr = arr[:, :2]
        if arr.ndim != 2 or arr.shape[0] != len(node_ids or arr):
            continue
        rows.append({"run": run_dir, "hpwl": best, "pos": arr})
        if max_n and len(rows) >= max_n:
            break
    return rows


# ---------------------------------------------------------------- 指标
def flow_distance(flow, pos, ratio):
    """流加权的两两距离 Σ_{a<b} flow[a,b]·dist(a,b)（单位：数据库坐标）。"""
    p = pos * np.array(ratio)[None, :]
    diff = p[:, None, :] - p[None, :, :]
    dist = np.linalg.norm(diff, axis=-1)
    iu = np.triu_indices(len(p), k=1)
    return float((flow[iu] * dist[iu]).sum())


def spearman(a, b):
    a = np.asarray(a, dtype=float); b = np.asarray(b, dtype=float)
    if len(a) < 3:
        return float("nan")
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    ra -= ra.mean(); rb -= rb.mean()
    denom = np.linalg.norm(ra) * np.linalg.norm(rb)
    return float((ra @ rb) / denom) if denom else float("nan")


def build_mask(flow, pos, placed, grid, target, ratio, coef):
    """按 place_env.get_dataflow_mask 的公式算一张 grid×grid 掩码（只对 target 一个宏）。"""
    size = np.array(coef)
    x = np.arange(grid); y = np.arange(grid)
    xx, yy = np.meshgrid(x, y, indexing="ij")
    center_a = np.stack([xx + size[0] / 2.0, yy + size[1] / 2.0], axis=-1) * np.array(ratio)
    mask = np.zeros((grid, grid))
    if not placed:
        return mask
    centers_b = np.stack([pos[b] + size / 2.0 for b in placed]) * np.array(ratio)
    flows = np.array([flow[target, b] for b in placed])
    d = np.linalg.norm(center_a[:, :, None, :] - centers_b[None, None, :, :], axis=-1)
    return np.sum(d * flows[None, None, :], axis=-1)


def iou(m1, m2):
    a = m1 > np.quantile(m1, 0.5)
    b = m2 > np.quantile(m2, 0.5)
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return float(inter / union) if union else float("nan")


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--design", default="superblue18")
    ap.add_argument("--preprocessed", default="preprocessed_data/{design}.pt")
    ap.add_argument("--runs", default="long_runs/**/placement/best_gp_hpwl_macro_pos.pt")
    ap.add_argument("--max-placements", type=int, default=40)
    ap.add_argument("--must-contain", default="superblue18")
    ap.add_argument("--grid", type=int, default=224)
    ap.add_argument("--outdir", default="reports/df_mask_diagnostic")
    args = ap.parse_args()

    data = load_preprocessed(args.preprocessed.format(design=args.design))
    flow, ratio, cluster_of = data["flow"], data["ratio"], data["cluster_of"]
    same, across, same_s, across_s = split_flow(flow, cluster_of)
    n_macro = flow.shape[0]
    n_cluster = len([c for c in data["clusters"] if c])

    placements = load_placements(args.runs, args.max_placements, args.must_contain,
                                 node_ids=data["names"])
    if not placements:
        raise SystemExit("no placements found; check --runs glob")

    variants = {
        "single(current)": flow,
        "within(cluster)": same_s,
        "across(cluster)": across_s,
        "mix .6within+.4across": 0.6 * same_s + 0.4 * across_s,
    }

    hpwl = np.array([p["hpwl"] for p in placements])
    stats = {}
    for name, matrix in variants.items():
        d = np.array([flow_distance(matrix, p["pos"], ratio) for p in placements])
        stats[name] = {"spearman_vs_hpwl": round(spearman(d, hpwl), 3),
                       "pearson_vs_hpwl": round(float(np.corrcoef(d, hpwl)[0, 1]), 3)}
    # hier 代理：只用同簇边的流加权距离（place_env 的 hier 掩码就是"同簇靠近"）
    d_hier = np.array([flow_distance(same_s, p["pos"], ratio) for p in placements])
    d_df = np.array([flow_distance(flow, p["pos"], ratio) for p in placements])
    d_within = np.array([flow_distance(same_s, p["pos"], ratio) for p in placements])
    collinearity = {
        "spearman(df_single, hier_proxy)": round(spearman(d_df, d_hier), 3),
        "spearman(df_within, hier_proxy)": round(spearman(d_within, d_hier), 3),
    }

    # 掩码形状：取 3 个 placement、20 个已放置宏
    shape = []
    for p in placements[:3]:
        placed = list(range(min(20, n_macro - 1)))
        target = len(placed)
        size = data["coords"][target][2:4]
        m_single = build_mask(flow, p["pos"], placed, args.grid, target, ratio, size)
        m_mix = build_mask(0.6 * same_s + 0.4 * across_s, p["pos"], placed,
                           args.grid, target, ratio, size)
        m_within = build_mask(same_s, p["pos"], placed, args.grid, target, ratio, size)
        shape.append({
            "run": os.path.basename(p["run"]),
            "iou_single_vs_mix": round(iou(m_single, m_mix), 3),
            "spearman_single_vs_mix": round(spearman(m_single.ravel(), m_mix.ravel()), 3),
            "spearman_within_vs_single": round(spearman(m_within.ravel(), m_single.ravel()), 3),
        })

    flow_mass = {"total": float(flow.sum()),
                 "within": float(same.sum()), "across": float(across.sum()),
                 "within_share": round(float(same.sum() / flow.sum()), 3)}

    os.makedirs(args.outdir, exist_ok=True)
    payload = {"design": args.design, "n_macro": n_macro, "n_cluster": n_cluster,
               "n_placements": len(placements), "flow_mass": flow_mass,
               "variant_vs_hpwl": stats, "collinearity_with_hier": collinearity,
               "mask_shape": shape}
    with open(os.path.join(args.outdir, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    lines = [f"# df 掩码变体诊断 — {args.design}", "",
             f"- 宏 {n_macro}，簇 {n_cluster}，placement 样本 {len(placements)}",
             f"- 流量占比：同簇 {flow_mass['within_share']:.1%} / 跨簇 {1 - flow_mass['within_share']:.1%}",
             "", "## 变体 vs HPWL（越高越好，只是代理相关性）", "",
             "| 变体 | Spearman | Pearson |", "|---|---|---|"]
    for name, s in stats.items():
        lines.append(f"| {name} | {s['spearman_vs_hpwl']:+.3f} | {s['pearson_vs_hpwl']:+.3f} |")
    lines += ["", "## 与 hier 的共线性（>0.8 说明 df 与 hier 变成同一信号）", ""]
    for k, v in collinearity.items():
        lines.append(f"- {k}: **{v:+.3f}**")
    lines += ["", "## 掩码形状（20 个已放置宏，224×224）", "",
              "| run | IoU(single, mix) | Spearman(single, mix) | Spearman(within, single) |",
              "|---|---|---|---|"]
    for s in shape:
        lines.append(f"| {s['run']} | {s['iou_single_vs_mix']:.3f} | "
                     f"{s['spearman_single_vs_mix']:.3f} | {s['spearman_within_vs_single']:.3f} |")
    verdict = []
    best_var = max(stats.items(), key=lambda kv: kv[1]["spearman_vs_hpwl"])
    verdict.append(f"最好的变体是 **{best_var[0]}**（Spearman {best_var[1]['spearman_vs_hpwl']:+.3f}）。")
    if best_var[0] == "single(current)":
        verdict.append("⇒ 没有任何拆法比现状更好，**DAS-MP 的 D1 不值得做**（除非 cell 级信息能带来新信号）。")
    if abs(collinearity["spearman(df_within, hier_proxy)"]) > 0.8:
        verdict.append("⇒ 「同簇」变体与 hier 高度共线，**df 与 hier 会退化成同一信号**，不能这么拆。")
    if shape and st.mean(s["iou_single_vs_mix"] for s in shape) > 0.9:
        verdict.append("⇒ 掩码形状几乎不变（IoU>0.9），换掩码等于没换。")
    lines += ["", "## 结论", ""] + [f"- {v}" for v in verdict]
    with open(os.path.join(args.outdir, "report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {args.outdir}/report.md and summary.json")


if __name__ == "__main__":
    main()
