#!/usr/bin/env bash
# 等 df 路径的 alpha=0 那批（openA00_*）结束，再在同一批 3 张卡上跑
# **uniform 路径的 alpha=0.5**（[0.16875,0.21875,0.36875,0.19375,0.05]）。
set -uo pipefail
ROOT=/data0/cjy_cxsj/EXPlace-test/EXPlace
cd "$ROOT" || exit 1
LOG=long_runs/queue_alpha05u.log
source script/gpu_budget_guard.sh
for _ in $(seq 1 400); do
    ps -eo args | grep -q "[o]penA00_" || break
    sleep 60
done
assert_gpu_budget 3 || { echo "[$(date -u +%FT%TZ)] budget full, abort" >> "$LOG"; exit 1; }
for spec in "3:4" "7:5" "11:7"; do
    seed=${spec%%:*}; gpu=${spec##*:}
    echo "[$(date -u +%FT%TZ)] launch opening_alpha05_unif seed=${seed} -> gpu=${gpu}" >> "$LOG"
    RUN_ROOT="$ROOT/long_runs/20261201_openA05u_s${seed}" CONFIG=opening_alpha05_unif \
      BENCHMARKS=superblue18 SEEDS=${seed} VARIANTS=adaptive_global GPU_IDS=${gpu} RESUME=1 \
      bash script/run_experiment_matrix.sh >> "$LOG" 2>&1
done
echo "[$(date -u +%FT%TZ)] done" >> "$LOG"
