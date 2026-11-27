#!/usr/bin/env bash
# 2026-11-27 批次 v2：C（E10 补 seed 7/11，top-3）+ A（E8b 中段密 12 次）
#
# 约束（用户 2026-11-27 指定）：**最多 4 张卡，一张卡同时只跑 1 个任务**。
#   → 每个任务一次独立矩阵调用（GPU_IDS=<单卡>），每个 (config, seed) 一个独立 RUN_ROOT，
#     所以不会有两个进程同时写同一个 summary.csv。
#   → 别人占了 1（cxsj）、4/6（skx）号卡，本批只用 0 / 2 / 5 / 7。
#
# 波次（4 张卡 × 1 任务）：
#   W1  E10 df40_hier30 s7/s11 + df40_hier20 s7/s11
#   W2  E10 df50_hier20 s7/s11 + E8b s3/s7
#   W3  E8b s11
#
# ⚠️ 杀进程只能用 `tmux kill-session -t <name>`；**绝不要** `pkill -f <脚本名>`：
#    tmux server 的 argv 里就带着会话命令，pkill -f 会把整个 tmux server 干掉，
#    连带 SIGHUP 掉所有会话里的训练进程（2026-11-27 已踩过，见 long_runs/queue_1127.log）。
#
# 用法：tmux new-session -d -s q1127 "bash script/run_queue_20261127.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_1127.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2          # 必须走 stderr（NEXT_AGENT §3.5）
    echo "${line}" >> "${LOG}"
}

# run_task <run_name> <config> <bench> <seed> <variant> <gpu>
run_task() {
    local name="$1" cfg="$2" bench="$3" seed="$4" variant="$5" gpu="$6"
    (
        cd "${PROJECT_ROOT}" || exit 1
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG="${cfg}" BENCHMARKS="${bench}" SEEDS="${seed}" VARIANTS="${variant}" \
        GPU_IDS="${gpu}" RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG}" 2>&1
    local rc=$?
    log "END   ${name} (gpu=${gpu}, seed=${seed}) rc=${rc}"
    return "${rc}"
}

# run_wave <phase> <spec...>   spec = run_name|config|bench|seed|variant|gpu
run_wave() {
    local phase="$1"; shift
    local -a pids=()
    local spec
    for spec in "$@"; do
        IFS='|' read -r name cfg bench seed variant gpu <<< "${spec}"
        log "launch [${phase}] ${name} seed=${seed} -> gpu=${gpu}"
        run_task "${name}" "${cfg}" "${bench}" "${seed}" "${variant}" "${gpu}" &
        pids+=($!)
    done
    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "[${phase}] wave done"
}

main() {
    log "===== batch 2026-11-27 v2 start (max 4 GPUs, 1 task per GPU) ====="

    # ---- W1：E10 top-2 组合的 seed 7/11 ----
    run_wave "W1" \
      "20261127_e10_df40_hier30_s7|e10_grid/e10_fixed_df40_hier30|superblue18|7|fixed_global|2" \
      "20261127_e10_df40_hier30_s11|e10_grid/e10_fixed_df40_hier30|superblue18|11|fixed_global|5" \
      "20261127_e10_df40_hier20_s7|e10_grid/e10_fixed_df40_hier20|superblue18|7|fixed_global|7" \
      "20261127_e10_df40_hier20_s11|e10_grid/e10_fixed_df40_hier20|superblue18|11|fixed_global|0"

    # ---- W2：E10 第三个组合 + E8b 前两个 seed ----
    run_wave "W2" \
      "20261127_e10_df50_hier20_s7|e10_grid/e10_fixed_df50_hier20|superblue18|7|fixed_global|2" \
      "20261127_e10_df50_hier20_s11|e10_grid/e10_fixed_df50_hier20|superblue18|11|fixed_global|5" \
      "20261127_e8b_s3|e8b_middense_12ev|superblue18|3|adaptive_global|7" \
      "20261127_e8b_s7|e8b_middense_12ev|superblue18|7|adaptive_global|0"

    # ---- W3：E8b 第三个 seed ----
    run_wave "W3" \
      "20261127_e8b_s11|e8b_middense_12ev|superblue18|11|adaptive_global|2"

    log "===== batch 2026-11-27 v2 done ====="
}

main "$@"
