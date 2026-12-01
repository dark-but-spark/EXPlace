#!/usr/bin/env bash
# 等 alpha=0.5 那三个 run 结束，再在**同一批 3 张卡**上跑 alpha=0 的三个 seed。
#
# 为什么不现在起：EXPlace 的上限是 3 张卡（组里还有别人的任务）。当前 3 张卡被
# openA05_s3/s7/s11 占着（GPU 4/5/7），所以 alpha=0 必须排队等它们结束 —— 这样
# 任何时刻 EXPlace 都不会超过 3 张卡。
#
# 用法：tmux new-session -d -s alpha00 "bash script/run_openA00_after_alpha05.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_alpha00.log"
GPUS="${GPUS:-4 5 7}"          # 与 alpha=0.5 同一批卡，显式指定（不要 auto）
SEEDS="${SEEDS:-3 7 11}"
MAX_CARDS="${MAX_CARDS:-3}"

# shellcheck source=gpu_budget_guard.sh
source "${SCRIPT_DIR}/gpu_budget_guard.sh"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

main() {
    cd "${PROJECT_ROOT}" || exit 1
    log "===== wait for alpha=0.5 to release the cards ====="
    local i
    for i in $(seq 1 360); do          # 最多等 6h
        if ! ps -eo args | grep -q "[o]penA05_"; then
            log "alpha=0.5 finished"
            break
        fi
        sleep 60
    done
    if ps -eo args | grep -q "[o]penA05_"; then
        log "TIMEOUT waiting for alpha=0.5"
        exit 1
    fi

    assert_gpu_budget "${MAX_CARDS}" || { log "budget still full, aborting"; exit 1; }

    local -a gpus seeds
    read -r -a gpus <<< "${GPUS}"
    read -r -a seeds <<< "${SEEDS}"
    local -a pids=()
    local idx=0 seed gpu
    for seed in "${seeds[@]}"; do
        gpu="${gpus[$(( idx % ${#gpus[@]} ))]}"
        log "launch opening_alpha0 seed=${seed} -> gpu=${gpu}"
        (
            RUN_ROOT="${PROJECT_ROOT}/long_runs/20261201_openA00_s${seed}" \
            CONFIG=opening_alpha0 BENCHMARKS=superblue18 SEEDS="${seed}" \
            VARIANTS=adaptive_global GPU_IDS="${gpu}" RESUME=1 \
            bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
        ) >> "${LOG}" 2>&1 &
        pids+=($!)
        idx=$((idx + 1))
    done
    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "===== alpha=0 batch done ====="
}

main "$@"
