#!/usr/bin/env bash
# 补 T=0.10 的 n=3：跑 opC_t010 @ seed 29（seed 7 会触发 OpenTimer 段错误，换 seed）。
# 用法：tmux new-session -d -s seed29 "GPU=0 bash script/run_seed29_t010.sh"
set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
GPU="${GPU:-0}"
LOG="${PROJECT_ROOT}/long_runs/queue_t010_s29.log"

cd "${PROJECT_ROOT}" || exit 1
{
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] start opC_t010 seed29 on gpu=${GPU}"
    RUN_ROOT="${PROJECT_ROOT}/long_runs/20261129_opT010_s29" \
    CONFIG=opC_t010 BENCHMARKS=superblue18 SEEDS=29 \
    VARIANTS=adaptive_global GPU_IDS="${GPU}" RESUME=1 \
    bash script/run_experiment_matrix.sh
    rc=$?
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] done rc=${rc}"
} >> "${LOG}" 2>&1
