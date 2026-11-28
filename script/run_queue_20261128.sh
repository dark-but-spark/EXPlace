#!/usr/bin/env bash
# 2026-11-28 队列：开局参数策略 A/B/C（sb18，各 3 seed，1 卡 1 任务，最多 4 卡）
#
# 依据（LEDGER R20/R25 + 11-27 的 2x2）：
#   reg-heavy@17 = 268.86   reg-heavy@25 = 264.81   uniform@17 = 264.63
#   ⇒ 「多 8 次评估」与「换掉 reg-heavy 初始点」买到的是同样 ~4.2M，怀疑二者是替代而非可加。
#
# A  op_u10         uniform 初始点 + 10 次评估      → 换了好先验后，评估能砍到几次？
# B  op_u25         uniform 初始点 + 25 次评估      → 两个杠杆可加（≤262）还是饱和（≈264.6）？
# C  op_df50h20_17  E10 冻结冠军方向 [.10,.20,.50,.15,.05] + 17 次 → 方向 init 是否胜过 uniform？
#
# 预登记的判据（跑完照这个读，别事后找解释）：
#   A ≥268  ⇒ 10 次不够，省评估有下限；A ≈264 ⇒ 免费省 40% 评估
#   B ≈264.6±1 ⇒ 替代/饱和（R25 措辞再改一次：不是「多评估好」，而是「早离开坏先验」）
#   B ≤262  ⇒ 可加，密度有独立贡献
#   C ≤260  ⇒ 「冻结定方向 → 少量评估」是最优开局；C ≈264.6 ⇒ 方向只要「别是 reg-heavy」
#
# 用法：tmux new-session -d -s q1128 "bash script/run_queue_20261128.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/queue_1128.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

# run_task <run_name> <config> <seed> <gpu>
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

# run_wave <phase> <spec...>   spec = run_name|config|seed|gpu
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
    log "===== queue 2026-11-28 start: A/B/C opening-parameter strategies ====="
    run_wave "W1" \
      "20261128_opA_u10_s3|op_u10|3|0" \
      "20261128_opA_u10_s7|op_u10|7|2" \
      "20261128_opA_u10_s11|op_u10|11|6" \
      "20261128_opB_u25_s3|op_u25|3|7"
    run_wave "W2" \
      "20261128_opB_u25_s7|op_u25|7|0" \
      "20261128_opB_u25_s11|op_u25|11|2" \
      "20261128_opC_df50h20_s3|op_df50h20_17|3|6" \
      "20261128_opC_df50h20_s7|op_df50h20_17|7|7"
    run_wave "W3" \
      "20261128_opC_df50h20_s11|op_df50h20_17|11|0"
    log "===== queue 2026-11-28 done ====="
}

main "$@"
