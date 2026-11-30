#!/usr/bin/env bash
# 2026-11-30 夜跑：一直跑到服务器时间 2026-12-01 04:00 UTC（每个任务开始前检查，过了就停）。
#
# 队列内容（按价值）：
#   A. trig_eval × 3 seed       —— QUEUE E8 的最后一条分支：触发式评估（代理指标变化 >3% 才评，
#                                  min 200 / max 600 eps）。基线 = T=0.50 静态（259.0M，n=5）。
#   B. opC_t050 补 seed 29/31/37 —— 加固目前 sb18 最好的自适应臂（n=5 → 8）。
#   C. sb1_dir_s17              —— 跨电路方向检验补一个 seed（现 n=3，sd 19M）。
#
# lane 分配（最多 3 张卡，给组里其他人留余量）：
#   lane 7: seed29（在跑，~21:45 结束）→ trig_s3 → trig_s7
#   lane 0: sb1_dir_s17（6–8h）→ opT050_s29
#   lane 2: opT050_s31 → opT050_s37 → trig_s11
#
# 用法：tmux new-session -d -s night1130 "bash script/run_night_20261130.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_night1130.log"
DEADLINE="$(date -u -d '2026-12-01 04:00:00' +%s)"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

past_deadline() { (( $(date -u +%s) >= DEADLINE )); }

# run_task <run_name> <config> <bench> <seed> <gpu>
run_task() {
    local name="$1" cfg="$2" bench="$3" seed="$4" gpu="$5"
    if past_deadline; then
        log "DEADLINE reached, skipping ${name}"
        return 0
    fi
    log "launch ${name} (${cfg}, ${bench}, seed=${seed}) -> gpu=${gpu}"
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

# run_lane <gpu> <spec...>   spec = run_name|config|bench|seed
run_lane() {
    local gpu="$1"; shift
    local spec name cfg bench seed
    for spec in "$@"; do
        IFS='|' read -r name cfg bench seed <<< "${spec}"
        run_task "${name}" "${cfg}" "${bench}" "${seed}" "${gpu}" || true
    done
    log "[lane ${gpu}] done"
}

main() {
    log "===== night batch start (deadline 2026-12-01T04:00Z) ====="
    local -a pids=()

    # lane 7：seed29 结束后接两个触发式 seed
    (
        while [[ ! -f "${PROJECT_ROOT}/long_runs/20261129_opT010_s29/adaptive_global/superblue18/seed_29/SUCCESS" ]]; do
            sleep 60
            past_deadline && { log "deadline while waiting for seed29"; exit 0; }
        done
        log "seed29 finished; lane 7 free"
        run_lane 7 \
          "20261130_trig_s3|trig_eval|superblue18|3" \
          "20261130_trig_s7|trig_eval|superblue18|7"
    ) & pids+=($!)

    # lane 0：跨电路补 seed（长）→ 然后 T=0.50 补 seed
    (
        run_lane 0 \
          "20261130_sb1_dir_s17|op_df50h20_17|superblue1|17" \
          "20261130_opT050_s29|opC_t050|superblue18|29"
    ) & pids+=($!)

    # lane 2：T=0.50 补 seed → 触发式第三个 seed
    (
        run_lane 2 \
          "20261130_opT050_s31|opC_t050|superblue18|31" \
          "20261130_opT050_s37|opC_t050|superblue18|37" \
          "20261130_trig_s11|trig_eval|superblue18|11"
    ) & pids+=($!)

    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "===== night batch done / deadline reached ====="
}

main "$@"
