#!/usr/bin/env bash
# E1-B 归因臂：前期密集评估、但不迁移方向（2026-11-27）
#
# 目的：把 P 臂的收益拆成「评估密度」与「方向迁移」两块。
#   B0     3500 eps，ev200 均匀 17 次，原始先验
#   E1-B   3500 eps，前 500 eps 每 50 一次 + 之后每 200 一次 = 25 次，原始先验（本脚本）
#   P      500 eps @ev50 探针 → 迁移方向 → 3000 eps @ev200（10 + 15 = 25 次）
#   ⇒ P − E1-B = 方向迁移净效应；E1-B − B0 = 评估密度净效应。
#
# 约束：最多 4 张卡、每卡 1 个任务（用户 2026-11-27 指定）。
# 用法：tmux new-session -d -s e1b "bash script/run_e1b_20261127.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_e1b.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

# run_task <run_name> <seed> <gpu>
run_task() {
    local name="$1" seed="$2" gpu="$3"
    (
        cd "${PROJECT_ROOT}" || exit 1
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG=e1b_dense_early_25ev BENCHMARKS=superblue18 SEEDS="${seed}" \
        VARIANTS=adaptive_global GPU_IDS="${gpu}" RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG}" 2>&1
    local rc=$?
    log "END   ${name} (gpu=${gpu}, seed=${seed}) rc=${rc}"
    return "${rc}"
}

main() {
    log "===== E1-B start (dense-early evals, no direction transfer) ====="
    local -a pids=()
    # 0/7 号刚被 cxsj 占走（each 2GB），1/4/6 也是别人的 → 只能用 5、3，
    # 2 号是我的 E8b s11，要等它结束再上第三个 seed（保证每卡 1 个任务）。
    run_task 20261127_e1b_s3 3 5 & pids+=($!)
    run_task 20261127_e1b_s7 7 3 & pids+=($!)

    log "wait for e8b_s11 to free gpu=2 before launching e1b_s11"
    local i
    for i in $(seq 1 240); do
        [[ -f "${PROJECT_ROOT}/long_runs/20261127_e8b_s11/adaptive_global/superblue18/seed_11/SUCCESS" ]] && break
        sleep 60
    done
    run_task 20261127_e1b_s11 11 2 & pids+=($!)

    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "===== E1-B done ====="
}

main "$@"
