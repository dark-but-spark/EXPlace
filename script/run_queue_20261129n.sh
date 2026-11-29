#!/usr/bin/env bash
# 2026-11-29 夜间长跑：**方向的跨电路检验**（sb1）+ 补齐 R23 的 seed 7 + 加固最好的臂
#
# 为什么是这些（见 research/SUMMARY_BY_DIRECTION.md）：
#   1) 唯一大杠杆是"起点方向"（sb18 −4.0%）。但它只在 sb18 上被验证过。
#      sb1 上没有任何"方向 init"的点，只有 uniform(455.1, n=2) / P(471.0) / A1(475.6) / B0(500.9)。
#      → P1~P3：把 **sb18 的 E10 冠军方向 [.10,.20,.50,.15,.05] 直接搬到 sb1**（17 次评估）。
#        判据：若 sb1 也落在 ~455-475（≤B0 500.9 至少 5%）⇒ 方向可跨电路迁移；
#              若 ≈500（和 B0 持平）⇒ 方向是电路特异的（与 R17/R23 的符号翻转一致）。
#   2) R23 的 seed 7 被我误杀，sb1 uniform 只有 n=2 → P4 补这一格（sb1，17 次，6–8h）。
#   3) 最好的臂 T=0.50（258.00M，n=3）只有 3 seed → P5/P6 补 seed 17/23（2.5h each）。
#
# 卡：默认用 LANES="0 2 6"（3 张）。若要加第 4 张：LANES="0 2 6 7"。
#   sb1 每个 run 6–8h，正好过夜；第 4 条 lane 上跑短任务（P4/P5/P6）。
#
# 用法：tmux new-session -d -s q1129n "LANES='0 2 6' bash script/run_queue_20261129n.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_1129n.log"
WAIT_FOR="${PROJECT_ROOT}/long_runs/queue_1129b.log"
LANES="${LANES:-0 2 6}"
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

main() {
    log "===== night queue start (lanes: ${LANES}), waiting for B1 ====="
    local i
    for i in $(seq 1 240); do
        if grep -q "B1 done" "${WAIT_FOR}" 2>/dev/null; then
            log "B1 finished"
            break
        fi
        sleep 60
    done

    # 优先级顺序；round-robin 分配到各 lane
    local -a tasks=(
      "20261129_sb1_dir_s3|op_df50h20_17|superblue1|3"
      "20261129_sb1_dir_s7|op_df50h20_17|superblue1|7"
      "20261129_sb1_dir_s11|op_df50h20_17|superblue1|11"
      "20261129_sb1_unif_s7|adaptive_global_base3500_uniform|superblue1|7"
      "20261129_opT050_s17|opC_t050|superblue18|17"
      "20261129_opT050_s23|opC_t050|superblue18|23"
    )
    read -r -a lane_list <<< "${LANES}"

    local -a pids=()
    local n=${#lane_list[@]} idx=0 gpu
    for gpu in "${lane_list[@]}"; do
        (
            local j
            for (( j = idx; j < ${#tasks[@]}; j += n )); do
                local spec="${tasks[$j]}"
                local name cfg bench seed
                IFS='|' read -r name cfg bench seed <<< "${spec}"
                log "launch [lane ${gpu}] ${name} seed=${seed}"
                run_task "${name}" "${cfg}" "${bench}" "${seed}" "${gpu}" || true
            done
            log "[lane ${gpu}] done"
        ) &
        pids+=($!)
        idx=$((idx + 1))
    done

    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "===== night queue done ====="
}

main "$@"
