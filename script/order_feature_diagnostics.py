#!/usr/bin/env python3
"""Stage-0 diagnostics for macro-ordering scores (IDEA_LIBRARY sec.12.4).

Computes candidate ordering features per macro from preprocessed_data/<bench>.pt
and reports the pairwise Spearman correlation matrix. The point is to prune
collinear features (rho > 0.9) before any training run spends GPU hours on
redundant arms. Zero GPU.

Usage (on the training server, repo root):
    /usr/bin/python3.10 script/order_feature_diagnostics.py \
        --benchmarks superblue18 superblue1 [--net-size-cap 50] [--outdir /tmp/order_diag]
"""
import argparse
import os
import pickle  # noqa: F401  (kept for parity with env loaders)

import numpy as np
import torch as th
from scipy import sparse
from scipy.stats import rankdata, spearmanr


def load_env_params(bench):
    path = os.path.join("preprocessed_data", f"{bench}.pt")
    return th.load(path, map_location="cpu", weights_only=False)


def build_incidence(env, net_size_cap):
    """Macro x net 0/1 incidence, dropping nets larger than the cap."""
    node_to_net = env["node_to_net_dict"]
    net_info = env["net_info"]
    macros = sorted(env["macro_pos"].keys())
    midx = {m: i for i, m in enumerate(macros)}
    nets = []
    for net_name, info in net_info.items():
        members = [m for m in info["nodes"] if m in midx]
        if len(members) < 2:
            continue
        if len(members) > net_size_cap:
            continue  # clock/power-style nets: "whoever touches power wins"
        nets.append((net_name, members))
    H = sparse.lil_matrix((len(macros), len(nets)), dtype=np.float64)
    for j, (_, members) in enumerate(nets):
        for m in members:
            H[midx[m], j] = 1.0
    return macros, midx, nets, H.tocsr()


def pagerank_from_transition(P, damping=0.85, iters=200, tol=1e-10):
    n = P.shape[0]
    pr = np.full(n, 1.0 / n)
    teleport = np.full(n, 1.0 / n)
    for _ in range(iters):
        new = damping * (P @ pr) + (1 - damping) * teleport
        if np.abs(new - pr).sum() < tol:
            pr = new
            break
        pr = new
    return pr


def hypergraph_pagerank(H, damping=0.85):
    """Two-step random walk macro -> net -> macro: P = Dv^-1 H W De^-1 H^T."""
    nv, ne = H.shape
    dv = np.asarray(H.sum(axis=1)).ravel()
    de = np.asarray(H.sum(axis=0)).ravel()
    W = sparse.diags(1.0 / np.maximum(de - 1.0, 1.0))
    Dv_inv = sparse.diags(np.where(dv > 0, 1.0 / np.maximum(dv, 1e-12), 0.0))
    De_inv = sparse.diags(1.0 / np.maximum(de, 1e-12))
    P = Dv_inv @ H @ W @ De_inv @ H.T
    P = P.tocsr()
    # dangling rows (isolated macros) -> uniform
    rowsum = np.asarray(P.sum(axis=1)).ravel()
    pr = np.full(nv, 1.0 / nv)
    teleport = np.full(nv, 1.0 / nv)
    dangling = rowsum <= 0
    for _ in range(200):
        new = damping * (P @ pr)
        new += damping * pr[dangling].sum() / nv  # redistribute dangling mass uniformly
        new += (1 - damping) * teleport
        new = new / new.sum()
        if np.abs(new - pr).sum() < 1e-10:
            pr = new
            break
        pr = new
    return pr


def clique_pagerank(H, damping=0.85):
    """Clique expansion with edge weight 1/(|e|-1), then standard PageRank."""
    de = np.asarray(H.sum(axis=0)).ravel()
    W = sparse.diags(1.0 / np.maximum(de - 1.0, 1.0))
    A = (H @ W @ H.T).tocsr()
    A.setdiag(0.0)
    A.eliminate_zeros()
    dout = np.asarray(A.sum(axis=1)).ravel()
    n = A.shape[0]
    pr = np.full(n, 1.0 / n)
    teleport = np.full(n, 1.0 / n)
    for _ in range(200):
        new = np.zeros(n)
        contrib = np.where(dout > 0, pr / np.maximum(dout, 1e-12), 0.0)
        new += damping * (A.T @ contrib)
        dangling = damping * pr[dout <= 0].sum() / n
        new += dangling + (1 - damping) * teleport
        if np.abs(new - pr).sum() < 1e-10:
            pr = new
            break
        pr = new
    return pr


def eigenvector_centrality(A, iters=300):
    n = A.shape[0]
    x = np.full(n, 1.0 / n)
    for _ in range(iters):
        new = A @ x
        norm = np.linalg.norm(new)
        if norm < 1e-12:
            break
        new /= norm
        if np.abs(new - x).sum() < 1e-10:
            x = new
            break
        x = new
    return x


def kcore_numbers(A):
    """Core numbers via repeated min-degree peeling (unweighted)."""
    A = A.copy().tolil()
    n = A.shape[0]
    deg = np.asarray((A > 0).sum(axis=1)).ravel().astype(float)
    core = np.zeros(n, dtype=int)
    alive = np.ones(n, dtype=bool)
    k = 0
    remaining = n
    adj = [set(A.rows[i]) - {i} for i in range(n)]
    while remaining > 0:
        changed = True
        while changed:
            changed = False
            for v in range(n):
                if alive[v] and len(adj[v] & set(np.where(alive)[0])) <= k:
                    alive[v] = False
                    core[v] = k
                    remaining -= 1
                    changed = True
        k += 1
        if k > n:
            break
    return core


def hindex(values):
    v = np.sort(values)[::-1]
    h = 0
    for i, x in enumerate(v, start=1):
        if x >= i:
            h = i
        else:
            break
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmarks", nargs="+", default=["superblue18", "superblue1"])
    ap.add_argument("--net-size-cap", type=int, default=50)
    ap.add_argument("--outdir", default="/tmp/order_diag")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    for bench in args.benchmarks:
        env = load_env_params(bench)
        macros, midx, nets, H = build_incidence(env, args.net_size_cap)
        n = len(macros)
        de = np.asarray(H.sum(axis=0)).ravel()
        W = sparse.diags(1.0 / np.maximum(de - 1.0, 1.0))
        A = (H @ W @ H.T).tocsr()
        A.setdiag(0.0)

        macro_pos = env["macro_pos"]
        area = np.array([macro_pos[m][2] * macro_pos[m][3] for m in macros], dtype=float)
        perim = np.array([2 * (macro_pos[m][2] + macro_pos[m][3]) for m in macros], dtype=float)
        degree = np.asarray((H > 0).sum(axis=1)).ravel().astype(float)
        wdegree = np.asarray((H @ (1.0 / np.maximum(de - 1.0, 1.0))).reshape(-1)).ravel()
        pin_count = np.zeros(n)
        net_info = env["net_info"]
        for _, members in nets:
            for m in members:
                pin_count[midx[m]] += 1  # one pin record per (macro, net) pair here
        pin_density = pin_count / np.maximum(perim, 1e-12)

        pr_hg = hypergraph_pagerank(H)
        pr_clique = clique_pagerank(H)
        eig = eigenvector_centrality(A)
        core = kcore_numbers(A)

        # h-index over neighbor weighted degrees
        hidx = np.zeros(n)
        Alil = A.tolil()
        for i in range(n):
            nbrs = Alil.rows[i]
            if nbrs:
                hidx[i] = hindex(wdegree[np.array(nbrs)])

        # dataflow degrees
        dfin = dfout = np.zeros(n)
        if "dataflow_mat" in env and "id2index" in env:
            dfm = env["dataflow_mat"]
            id2index = env["id2index"]
            node_id_to_name = env["node_id_to_name"]
            dfin = np.zeros(n)
            dfout = np.zeros(n)
            for i, m in enumerate(macros):
                # macro name -> node id -> dataflow index
                nid = None
                for cand_id, cand_name in enumerate(node_id_to_name):
                    if cand_name == m:
                        nid = cand_id
                        break
                if nid is not None and nid in id2index:
                    j = id2index[nid]
                    dfout[i] = dfm[j, :].sum()
                    dfin[i] = dfm[:, j].sum()

        # port-adjacent nets
        port_nets = set()
        for p, plist in env["port_to_net_dict"].items():
            for net in plist:
                port_nets.add(net if isinstance(net, str) else net)
        port_adj = np.zeros(n)
        net_name_list = [name for name, _ in nets]
        for j, (net_name, members) in enumerate(nets):
            if net_name in port_nets:
                for m in members:
                    port_adj[midx[m]] += 1

        # cluster size
        csize = np.ones(n)
        for cluster in env["macro_clusters"]:
            for m in cluster:
                if m in midx:
                    csize[midx[m]] = len(cluster)

        feats = {
            "area": area,
            "perimeter": perim,
            "degree": degree,
            "wdegree": wdegree,
            "pin_density": pin_density,
            "pagerank_hg": pr_hg,
            "pagerank_clique": pr_clique,
            "eigenvector": eig,
            "kcore": core.astype(float),
            "hindex": hidx,
            "df_in": dfin,
            "df_out": dfout,
            "port_adj": port_adj,
            "cluster_size": csize,
        }

        names = list(feats)
        k = len(names)
        rho = np.eye(k)
        for a in range(k):
            for b in range(a + 1, k):
                r, _ = spearmanr(feats[names[a]], feats[names[b]])
                rho[a, b] = rho[b, a] = r

        print(f"\n===== {bench}: {n} macros, {len(nets)} nets (cap {args.net_size_cap}) =====")
        header = " " * 14 + " ".join(f"{nm[:8]:>9s}" for nm in names)
        print(header)
        for a in range(k):
            print(f"{names[a]:>13s} " + " ".join(f"{rho[a, b]:9.3f}" for b in range(k)))

        print("\nredundant pairs (|rho| > 0.9):")
        any_red = False
        for a in range(k):
            for b in range(a + 1, k):
                if abs(rho[a, b]) > 0.9:
                    print(f"  {names[a]:>13s} x {names[b]:<13s} rho={rho[a, b]:+.3f}")
                    any_red = True
        if not any_red:
            print("  (none)")

        # persisted per-macro table for later inspection / stage-1 arm design
        out = os.path.join(args.outdir, f"{bench}_features.csv")
        with open(out, "w") as f:
            f.write("macro," + ",".join(names) + "\n")
            for i, m in enumerate(macros):
                f.write(str(m) + "," + ",".join(f"{feats[nm][i]:.6g}" for nm in names) + "\n")
        print(f"\nwrote {out}")

        # quick sanity: top-10 by hypergraph pagerank
        order = np.argsort(-pr_hg)[:10]
        print("top-10 by pagerank_hg:", ", ".join(str(macros[i]) for i in order))


if __name__ == "__main__":
    main()
