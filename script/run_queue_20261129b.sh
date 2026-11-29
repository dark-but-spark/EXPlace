#!/usr/bin/env bash
# B1：静态温度扫描（解 D6 的剂量曲线）—— 等 q1129 结束再跑。
#
# 为什么在 C 臂上扫：C（E10 方向 init + 17 次评估）= 261.54M 是 sb18 目前最好的自适应臂，
# 唯一短板是 final（273.46 vs H2 的 266.98）。D2 显示温度退火能买 6.3M final，
# 所以这里把温度做成静态剂量曲线，看"best 不变、final 变好"的窗口在哪。
#
#   T = 0.10  更陡（更接近 one-hot，"赢者通吃"风险最大）
#   T = 0.25  = C 臂基线（已有 5 seed：261.54M）       ← 对照
#   T = 0.50  更平
#   T = 1.00  几乎均匀 → 学习器基本推不动权重（相当于"只有 init、没有学习"的对照，
#             用来判断 C 的收益到底是 init 给力还是 learner 给力）
#
# 3 臂 × 3 seed，lane 轮流跑，3 张卡 ≈ 7.5h。
# 用法：tmux new-session -d -s q1129b "bash script/run_queue_20261129b.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_1129b.log"
WAIT_FOR="${PROJECT_ROOT}/long_runs/queue_1129.log"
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

run_lane() {
    local gpu="$1"; shift
    local spec name cfg seed
    for spec in "$@"; do
        IFS='|' read -r name cfg seed <<< "${spec}"
        log "launch [lane ${gpu}] ${name} seed=${seed}"
        run_task "${name}" "${cfg}" "${seed}" "${gpu}" || true
    done
    log "[lane ${gpu}] done"
}

main() {
    log "===== B1 temperature sweep: waiting for q1129 ====="
    local i
    for i in $(seq 1 900); do
        if grep -q "queue 2026-11-29 done" "${WAIT_FOR}" 2>/dev/null; then
            log "q1129 finished, starting B1 (static temperature sweep)"
            break
        fi
        sleep 60
    done

    local -a pids=()
    run_lane 0 \
      "20261129_opT010_s3|opC_t010|3" \
      "20261129_opT050_s7|opC_t050|7" \
      "20261129_opT100_s11|opC_t100|11" & pids+=($!)
    run_lane 2 \
      "20261129_opT010_s7|opC_t010|7" \
      "20261129_opT050_s11|opC_t050|11" \
      "20261129_opT100_s3|opC_t100|3" & pids+=($!)
    run_lane 6 \
      "20261129_opT010_s11|opC_t010|11" \
      "20261129_opT050_s3|opC_t050|3" \
      "20261129_opT100_s7|opC_t100|7" & pids+=($!)

    local pid
    for pid in "${pids[@]}"; do wait "${pid}" || true; done
    log "===== B1 done ====="
}

main "$@"
