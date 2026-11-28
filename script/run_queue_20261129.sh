#!/usr/bin/env bash
# 2026-11-29 队列：A1（sb1 版 E1-B）+ A2（C 臂补 seed）+ A3（C + 温度退火）
# 等 q1128c25（C25）结束再起，严格 4 张卡、每卡 1 个任务。
#
#   A1  e1b_dense_early_25ev @ superblue1  × seed 3/7/11   （sb1 每 run 约 7–9h）
#       → 把 sb1 上 P 的 −5.96% 拆成「评估密度」与「方向迁移」（sb18 已证明是密度）
#   A2  op_df50h20_17（C 臂）× seed 17/23                （约 2.5h/run）
#       → C@17 = 261.29M 的 t=−0.68 全靠一个 seed，补 2 个
#   A3  op_df50h20_17_ta（C + 温度退火 0.5→0.25）× 3/7/11 （约 2.5h/run）
#       → A3 − C = 温度退火净效应；D2 已显示它把 final 改善 6.3M
#
# 用「lane」而不是 wave：sb1 那三个要跑 7–9h，别让第 4 张卡空等。
#   lane 0 → A1-s3                        lane 2 → A1-s7
#   lane 6 → A1-s11                       lane 7 → A2-s17 → A2-s23 → A3-s3 → A3-s7 → A3-s11
#
# 用法：tmux new-session -d -s q1129 "bash script/run_queue_20261129.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_1129.log"
WAIT_FOR="${PROJECT_ROOT}/long_runs/queue_1128c25.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

# run_task <run_name> <config> <bench> <seed> <gpu>
run_task() {
    local name="$1" cfg="$2" bench="$3" seed="$4" gpu="$5"
    (
        cd "${PROJECT_ROOT}" || exit 1
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG="${cfg}" BENCHMARKS="${bench}" SEEDS="${seed}" \
        VARIANTS=adaptive_global GPU_IDS="${gpu}" RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG}" 2>&1
    local rc=$?
    log "END   ${name} (gpu=${gpu}, seed=${seed}) rc=${rc}"
    return "${rc}"
}

# run_lane <gpu> <spec...>   spec = run_name|config|bench|seed  （同一张卡上顺序执行）
run_lane() {
    local gpu="$1"; shift
    local spec name cfg bench seed
    for spec in "$@"; do
        IFS='|' read -r name cfg bench seed <<< "${spec}"
        log "launch [lane ${gpu}] ${name} seed=${seed}"
        run_task "${name}" "${cfg}" "${bench}" "${seed}" "${gpu}" || true
    done
    log "[lane ${gpu}] done"
}

main() {
    log "===== queue 2026-11-29 start: waiting for C25 ====="
    local i
    for i in $(seq 1 720); do
        if grep -q "C25 queue done" "${WAIT_FOR}" 2>/dev/null; then
            log "C25 finished, starting A1/A2/A3"
            break
        fi
        sleep 60
    done

    local -a pids=()
    run_lane 0 \
      "20261129_e1b_sb1_s3|e1b_dense_early_25ev|superblue1|3" & pids+=($!)
    run_lane 2 \
      "20261129_e1b_sb1_s7|e1b_dense_early_25ev|superblue1|7" & pids+=($!)
    run_lane 6 \
      "20261129_e1b_sb1_s11|e1b_dense_early_25ev|superblue1|11" & pids+=($!)
    run_lane 7 \
      "20261129_opC_df50h20_s17|op_df50h20_17|superblue18|17" \
      "20261129_opC_df50h20_s23|op_df50h20_17|superblue18|23" \
      "20261129_opC_ta_s3|op_df50h20_17_ta|superblue18|3" \
      "20261129_opC_ta_s7|op_df50h20_17_ta|superblue18|7" \
      "20261129_opC_ta_s11|op_df50h20_17_ta|superblue18|11" & pids+=($!)

    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "===== queue 2026-11-29 done ====="
}

main "$@"
