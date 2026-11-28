#!/usr/bin/env bash
# D 臂（开局策略的两个退火杠杆）——等 q1128 结束再跑，避免超过 4 张卡。
#
# 背景（LEDGER R25 + 11-27 的 2x2）：
#   reg-heavy@17 = 268.86   reg-heavy@25 = 264.81   uniform@17 = 264.63
#   ⇒ 「多 8 次评估」≈「换掉 reg-heavy 初始点」≈ 4.2M，两个杠杆疑似替代。
#   B 臂（op_u25 = uniform + 25 次）就是这条曲线的下一个点；D 臂在它之上再加退火：
#     D1 op_u25_priorAnneal  uniform + 25 次 + prior_strength 0.25→0（1800 eps）  → 解 D2
#     D2 op_u25_tempAnneal   uniform + 25 次 + temperature 0.5→0.25（1800 eps）   → 解 D6
#   D1−B / D2−B = 对应退火的净效应；两个都只改一处，避免混淆。
#
# 约束：最多 4 张卡、每卡 1 个任务。
# 用法：tmux new-session -d -s q1128d "bash script/run_queue_20261128d.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_1128d.log"
WAIT_FOR="${PROJECT_ROOT}/long_runs/queue_1128.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

run_task() {
    local name="$1" cfg="$2" seed="$3" gpu="$4"
    (
        cd "${PROJECT_ROOT}" || exit 1
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG="${cfg}" BENCHMARKS=superblue18 SEEDS="${seed}" \
        VARIANTS=adaptive_global GPU_IDS="${gpu}" RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG}" 2>&1
    local rc=$?
    log "END   ${name} (gpu=${gpu}, seed=${seed}) rc=${rc}"
    return "${rc}"
}

run_wave() {
    local phase="$1"; shift
    local -a pids=() spec
    for spec in "$@"; do
        IFS='|' read -r name cfg seed gpu <<< "${spec}"
        log "launch [${phase}] ${name} seed=${seed} -> gpu=${gpu}"
        run_task "${name}" "${cfg}" "${seed}" "${gpu}" &
        pids+=($!)
    done
    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "[${phase}] wave done"
}

main() {
    log "===== D queue start: waiting for q1128 to finish ====="
    local i
    for i in $(seq 1 720); do
        if grep -q "queue 2026-11-28 done" "${WAIT_FOR}" 2>/dev/null; then
            log "q1128 finished, starting D arms"
            break
        fi
        sleep 60
    done

    run_wave "D1" \
      "20261128_D1_priorAnneal_s3|op_u25_priorAnneal|3|0" \
      "20261128_D1_priorAnneal_s7|op_u25_priorAnneal|7|2" \
      "20261128_D1_priorAnneal_s11|op_u25_priorAnneal|11|6"
    run_wave "D2" \
      "20261128_D2_tempAnneal_s3|op_u25_tempAnneal|3|0" \
      "20261128_D2_tempAnneal_s7|op_u25_tempAnneal|7|2" \
      "20261128_D2_tempAnneal_s11|op_u25_tempAnneal|11|6"
    log "===== D queue done ====="
}

main "$@"
