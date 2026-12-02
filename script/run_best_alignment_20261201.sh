#!/usr/bin/env bash
# best 口径下的对齐实验（2026-12-01）：**决定性 diagnostic + 扩到 6 seed**
#
# 起因：T=0.50 静态臂 seed 3/7/11/17/23 = 255/260/259/263/258（≈259），
#       但 seed 29/31/37 = 290/286/287（比基线 272.5 还差）→ 双峰。
# 问题：这是「seed/环境」问题，还是「学习路径」问题？
# 做法：用 **frozen**（没有学习器）在同一批 seed 上跑——
#       若 frozen@29/31/37 也 ~290 ⇒ 与学习无关（seed/环境）；
#       若 frozen@29/31/37 仍 ~260 ⇒ 双峰来自学习路径。
# 同时把目前最好的 frozen 臂（E10 df.50/hier.20）从 3 seed 扩到 6 seed，
# 让「方向本身」这条线上的 best 更硬。
#
# 之后每条 lane 再跑 H2 warm（df+hier 起点）在同样三个 seed 上，用来检查
# 「warm 的 258.95 是否也只在好 seed 上成立」。
#
# 用法：tmux new-session -d -s bestalign "bash script/run_best_alignment_20261201.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_bestalign.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

# run_task <run_name> <config> <variant> <bench> <seed> <gpu>
run_task() {
    local name="$1" cfg="$2" variant="$3" bench="$4" seed="$5" gpu="$6"
    log "launch ${name} (${cfg}/${variant}, ${bench}, seed=${seed}) -> gpu=${gpu}"
    (
        cd "${PROJECT_ROOT}" || exit 1
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG="${cfg}" BENCHMARKS="${bench}" SEEDS="${seed}" \
        VARIANTS="${variant}" GPU_IDS="${gpu}" RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG}" 2>&1
    local rc=$?
    log "END   ${name} rc=${rc}"
    return "${rc}"
}

# 一条 lane：先 frozen（3 个 seed 串行），再 H2 warm（3 个 seed 串行）
lane() {
    local gpu="$1" seed="$2"
    run_task "20261201_e10df50h20_s${seed}" "e10_grid/e10_fixed_df50_hier20" fixed_global superblue18 "${seed}" "${gpu}" || true
    run_task "20261201_H2warm_s${seed}" "adaptive_global_e200_dfhierheavy" adaptive_global superblue18 "${seed}" "${gpu}" || true
    log "[lane ${gpu}] done"
}

main() {
    log "===== best-alignment batch start ====="
    lane 0 29 & local p1=$!
    lane 2 31 & local p2=$!
    lane 6 37 & local p3=$!
    wait "${p1}" "${p2}" "${p3}" || true
    log "===== best-alignment batch done ====="
}

main "$@"
