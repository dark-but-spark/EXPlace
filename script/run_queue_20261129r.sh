#!/usr/bin/env bash
# 重跑 opT010_s7（2026-11-29 那轮在 OpenTimer rc tree construction 段 SIGSEGV，exit 139）。
# 等夜间队列结束后在同一 RUN_ROOT 上 RESUME=1（崩溃的 timestamp 目录已挪成 *_failed_segv）。
set -uo pipefail
ROOT=/data0/cjy_cxsj/EXPlace-test/EXPlace
cd "$ROOT" || exit 1
LOG=long_runs/queue_1129r.log
for _ in $(seq 1 900); do
    grep -q "night queue done" long_runs/queue_1129n.log 2>/dev/null && break
    sleep 60
done
echo "[$(date -u +%FT%TZ)] rerun opT010_s7" >> "$LOG"
RUN_ROOT=$ROOT/long_runs/20261129_opT010_s7 CONFIG=opC_t010 BENCHMARKS=superblue18 \
  SEEDS=7 VARIANTS=adaptive_global GPU_IDS=${RERUN_GPU:-0} RESUME=1 \
  bash script/run_experiment_matrix.sh >> "$LOG" 2>&1
echo "[$(date -u +%FT%TZ)] rc=$? done" >> "$LOG"
