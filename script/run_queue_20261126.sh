#!/usr/bin/env bash
# 2026-11-26 批次队列驱动（并行版）
#
# 关键修正：矩阵脚本在一个调用里只跑 tasks/worker 个任务；如果每个 config 单独调用且只给
# 一个 seed，那只会用 1 张卡。所以这里改成 **一个 GPU 一条 lane**，每条 lane 跑一个
# 单独的矩阵调用（GPU_IDS=<单卡>），多条 lane 并发。
#
# 批次内容（优先级顺序）
#   ① E10 二维冻结网格：df ∈ {.20,.30,.40,.50} × hier ∈ {.10,.20,.30}（11 个合法组合），
#      seed 3 先筛；frozen 模式 → 真正的「方向 → best」地形图
#   ② E8 评估调度：前重后轻 14 次 / 半预算 8 次，各 3 seed
#   ③ E3：sb1 的 uniform 对照
#
# 用法：
#   tmux new-session -d -s q1126 "bash script/run_queue_20261126.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

GPU_LIST="${GPU_LIST:-5 6 7}"
MIN_FREE="${GPU_MIN_FREE_MIB:-18000}"
MAX_UTIL="${GPU_MAX_UTILIZATION:-40}"
WAIT_SEC="${GPU_WAIT_SECONDS:-86400}"
POLL_SEC="${GPU_POLL_SECONDS:-60}"

LOG="${PROJECT_ROOT}/long_runs/queue_1126.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

# run_one <run_name> <config> <bench> <seed> <gpu> <variant>
run_one() {
    local name="$1" cfg="$2" bench="$3" seed="$4" gpu="$5" variant="$6"
    (
        cd "${PROJECT_ROOT}"
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG="${cfg}" BENCHMARKS="${bench}" SEEDS="${seed}" VARIANTS="${variant}" \
        GPU_IDS="${gpu}" \
        GPU_MIN_FREE_MIB="${MIN_FREE}" GPU_MAX_UTILIZATION="${MAX_UTIL}" \
        GPU_WAIT_SECONDS="${WAIT_SEC}" GPU_POLL_SECONDS="${POLL_SEC}" \
        RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG}" 2>&1
    local rc=$?
    log "END   ${name} (gpu=${gpu}) rc=${rc}"
    return "${rc}"
}

# run_batch <phase> <gpu0_name> <gpu1_name> <gpu2_name>   —— 参数是「名称|config|bench|seed|variant」
run_batch() {
    local phase="$1"; shift
    local -a lanes=("$@")
    local -a pids=()
    local i=0 spec name cfg bench seed variant gpu
    local -a gpus
    read -r -a gpus <<< "${GPU_LIST}"
    for spec in "${lanes[@]}"; do
        IFS='|' read -r name cfg bench seed variant <<< "${spec}"
        gpu="${gpus[$(( i % ${#gpus[@]} ))]}"
        log "launch [${phase}] ${name} -> gpu=${gpu}"
        run_one "${name}" "${cfg}" "${bench}" "${seed}" "${gpu}" "${variant}" &
        pids+=($!)
        i=$((i + 1))
    done
    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "[${phase}] batch done"
}

main() {
    log "================ batch 2026-11-26 start (GPUs=${GPU_LIST}, lanes=$(echo ${GPU_LIST} | wc -w)) ================"

    # ---------------- ① E10 冻结网格（seed 3 筛选，按 3 个一组并行）----------------
    log "---- stage 1: E10 frozen grid (seed 3) ----"
    local -a grid=(
        "20261126_e10_df20_hier10|e10_grid/e10_fixed_df20_hier10|superblue18|3|fixed_global"
        "20261126_e10_df20_hier20|e10_grid/e10_fixed_df20_hier20|superblue18|3|fixed_global"
        "20261126_e10_df20_hier30|e10_grid/e10_fixed_df20_hier30|superblue18|3|fixed_global"
        "20261126_e10_df30_hier10|e10_grid/e10_fixed_df30_hier10|superblue18|3|fixed_global"
        "20261126_e10_df30_hier20|e10_grid/e10_fixed_df30_hier20|superblue18|3|fixed_global"
        "20261126_e10_df30_hier30|e10_grid/e10_fixed_df30_hier30|superblue18|3|fixed_global"
        "20261126_e10_df40_hier10|e10_grid/e10_fixed_df40_hier10|superblue18|3|fixed_global"
        "20261126_e10_df40_hier20|e10_grid/e10_fixed_df40_hier20|superblue18|3|fixed_global"
        "20261126_e10_df40_hier30|e10_grid/e10_fixed_df40_hier30|superblue18|3|fixed_global"
        "20261126_e10_df50_hier10|e10_grid/e10_fixed_df50_hier10|superblue18|3|fixed_global"
        "20261126_e10_df50_hier20|e10_grid/e10_fixed_df50_hier20|superblue18|3|fixed_global"
    )
    local idx=0
    while (( idx < ${#grid[@]} )); do
        run_batch "E10-$(( idx / 3 + 1 ))" "${grid[@]:idx:3}"
        idx=$(( idx + 3 ))
    done

    # ---------------- ② E8 评估调度（每个 config 3 seed，占满 3 条 lane）----------------
    log "---- stage 2: E8 evaluation schedule ----"
    run_batch "E8-14ev" \
        "20261126_e8_front_s3|e8_frontloaded_14ev|superblue18|3|adaptive_global" \
        "20261126_e8_front_s7|e8_frontloaded_14ev|superblue18|7|adaptive_global" \
        "20261126_e8_front_s11|e8_frontloaded_14ev|superblue18|11|adaptive_global"
    run_batch "E8-8ev" \
        "20261126_e8_half_s3|e8_halfbudget_8ev|superblue18|3|adaptive_global" \
        "20261126_e8_half_s7|e8_halfbudget_8ev|superblue18|7|adaptive_global" \
        "20261126_e8_half_s11|e8_halfbudget_8ev|superblue18|11|adaptive_global"

    # ---------------- ③ E3：sb1 uniform ----------------
    log "---- stage 3: E3 sb1 uniform ----"
    run_batch "E3-sb1-unif" \
        "20261126_sb1_unif_s3|adaptive_global_base3500_uniform|superblue1|3|adaptive_global" \
        "20261126_sb1_unif_s7|adaptive_global_base3500_uniform|superblue1|7|adaptive_global" \
        "20261126_sb1_unif_s11|adaptive_global_base3500_uniform|superblue1|11|adaptive_global"

    log "================ batch 2026-11-26 done ================"
}

main "$@"
