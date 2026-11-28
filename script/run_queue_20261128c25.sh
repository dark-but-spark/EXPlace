#!/usr/bin/env bash
# C25 臂：E10 冻结冠军方向当 init + 25 次评估 —— 等 D1/D2 结束再跑（≤4 卡，1 任务/卡）。
#
# 为什么要这一格（11-28 结果）：
#   好初始点下 17→25 次评估看起来已饱和（uniform@25 − uniform@17 = −1.19M，t=−0.70），
#   但 **方向 init 只有 17 次那一个点**（261.29M）。如果「方向 init」和「评估次数」是可加的，
#   C25 应落在 ~257–258M（低于 frozen 260.28 与 warm 258.95）；若两者是替代，C25 ≈ 261.3。
#   预登记判据：C25 ≤ 259 ⇒ 可加，方向 init + 25 次是新的最优点；C25 ≈ 261.3±1 ⇒ 替代。
#
# 用法：tmux new-session -d -s q1128c25 "bash script/run_queue_20261128c25.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_1128c25.log"
WAIT_FOR="${PROJECT_ROOT}/long_runs/queue_1128d.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

run_task() {
    local name="$1" seed="$2" gpu="$3"
    (
        cd "${PROJECT_ROOT}" || exit 1
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG=op_df50h20_25 BENCHMARKS=superblue18 SEEDS="${seed}" \
        VARIANTS=adaptive_global GPU_IDS="${gpu}" RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG}" 2>&1
    local rc=$?
    log "END   ${name} (gpu=${gpu}, seed=${seed}) rc=${rc}"
    return "${rc}"
}

main() {
    log "===== C25 queue start: waiting for the D arms to finish ====="
    local i
    for i in $(seq 1 900); do
        if grep -q "D queue done" "${WAIT_FOR}" 2>/dev/null; then
            log "D arms finished, starting C25"
            break
        fi
        sleep 60
    done

    local -a pids=()
    run_task 20261128_C25_df50h20_s3  3  0 & pids+=($!)
    run_task 20261128_C25_df50h20_s7  7  2 & pids+=($!)
    run_task 20261128_C25_df50h20_s11 11 6 & pids+=($!)
    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "===== C25 queue done ====="
}

main "$@"
