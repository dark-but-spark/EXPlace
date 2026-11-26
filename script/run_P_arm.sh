#!/usr/bin/env bash
# 跑 P 臂（探针 warm-start）：每个 (benchmark, seed) 用自己探针产生的方向做初始先验。
#
# 设计要点：
#   1. 先一次性生成全部配置，再并行分批启动 —— 否则每个 seed 串行调用矩阵脚本，
#      即使给了多张卡也只会有 1 个任务在跑（每个矩阵调用只含 1 个任务）。
#   2. 日志一律走 stderr，stdout 只用于返回配置名。曾因 log() 走 stdout 污染
#      cfg="$(...)" 的捕获，导致配置名带上时间戳、矩阵脚本 rc=2 全失败。
#   3. 探针只从 PROBE_RUN_ROOTS 指定的目录找，绝不全库搜（否则会抓到 H1/H2 的权重）。
#
# 用法：
#   GPU_IDS='5 6 7' bash script/run_P_arm.sh     # 3 卡并行
#   bash script/run_P_arm.sh                      # 单卡，每任务等空闲卡

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"

QUEUE_GPU_MIN_FREE_MIB="${QUEUE_GPU_MIN_FREE_MIB:-18000}"
QUEUE_GPU_MAX_UTIL="${QUEUE_GPU_MAX_UTIL:-40}"
QUEUE_GPU_WAIT_SECONDS="${QUEUE_GPU_WAIT_SECONDS:-86400}"
QUEUE_GPU_POLL_SECONDS="${QUEUE_GPU_POLL_SECONDS:-60}"
QUEUE_SELECT="${QUEUE_SELECT:-last}"
GPU_IDS_TEXT="${GPU_IDS:-auto}"
PROBE_RUN_ROOTS="${PROBE_RUN_ROOTS:-20261124_probe_sb18 20261124_probe_rest}"
BENCH_LIST="${BENCH_LIST:-superblue18 superblue1}"
SEED_LIST="${SEED_LIST:-3 7 11}"
MAIN_EPISODES="${MAIN_EPISODES:-3000}"

LOG_PATH="${PROJECT_ROOT}/long_runs/P_arm.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG_PATH}"
}

# run_matrix <name> <config> <bench> <seed> <gpu>
run_matrix() {
    local name="$1" config="$2" bench="$3" seed="$4" gpu="$5"
    log "START  ${name}  config=${config} gpu=${gpu}"
    (
        cd "${PROJECT_ROOT}"
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG="${config}" BENCHMARKS="${bench}" SEEDS="${seed}" \
        VARIANTS="adaptive_global" \
        GPU_IDS="${gpu}" \
        GPU_MIN_FREE_MIB="${QUEUE_GPU_MIN_FREE_MIB}" \
        GPU_MAX_UTILIZATION="${QUEUE_GPU_MAX_UTIL}" \
        GPU_WAIT_SECONDS="${QUEUE_GPU_WAIT_SECONDS}" \
        GPU_POLL_SECONDS="${QUEUE_GPU_POLL_SECONDS}" \
        RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    ) >> "${LOG_PATH}" 2>&1
    local rc=$?
    log "END    ${name}  rc=${rc}"
    return "${rc}"
}

latest_probe_weights() {
    local bench="$1" seed="$2" root candidate best="" best_mtime=0 mtime
    for root in ${PROBE_RUN_ROOTS}; do
        for candidate in "${PROJECT_ROOT}"/long_runs/"${root}"/adaptive_global/"${bench}"/seed_"${seed}"/output/rl_logs/"${bench}"/*/reward_weights.csv; do
            [[ -f "${candidate}" ]] || continue
            mtime=$(stat -c %Y "${candidate}" 2>/dev/null || echo 0)
            if (( mtime > best_mtime )); then best_mtime=${mtime}; best="${candidate}"; fi
        done
    done
    [[ -n "${best}" ]] && printf '%s\n' "${best}"
}

make_probe_config() {
    local bench="$1" seed="$2"
    local short="${bench#superblue}"
    local name="probe_warm_sb${short}_s${seed}"
    local out="${PROJECT_ROOT}/config/${name}.yaml"
    local weights updated
    weights="$(latest_probe_weights "${bench}" "${seed}")"
    if [[ -z "${weights}" ]]; then
        log "SKIP ${name}: no probe weights in ${PROBE_RUN_ROOTS}"
        return 1
    fi
    updated="$("${PYTHON_BIN}" - "${weights}" <<'PY'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], newline='')))
print(sum(1 for r in rows if r.get('updated', '0').strip() == '1'))
PY
)"
    if [[ "${updated}" -lt 1 ]]; then
        log "SKIP ${name}: probe had 0 updates"
        return 1
    fi
    if ! "${PYTHON_BIN}" "${PROJECT_ROOT}/script/probe_direction.py" \
            "${weights}" \
            --template "${PROJECT_ROOT}/config/adaptive_global_e200.yaml" \
            --output "${out}" --name "${name}" --episode "${MAIN_EPISODES}" \
            --select "${QUEUE_SELECT}" >> "${LOG_PATH}" 2>&1; then
        log "SKIP ${name}: probe_direction failed"
        return 1
    fi
    [[ -f "${out}" ]] || { log "SKIP ${name}: config not written"; return 1; }
    log "CONFIG ${name} <- ${weights} (updates=${updated})"
    printf '%s\n' "${name}"
}

main() {
    log "======== P arm start (GPU_IDS=${GPU_IDS_TEXT}, benches='${BENCH_LIST}', seeds='${SEED_LIST}') ========"

    local -a gpus
    if [[ "${GPU_IDS_TEXT}" == "auto" ]]; then
        gpus=(auto)
    else
        read -r -a gpus <<< "${GPU_IDS_TEXT}"
    fi
    local lanes=${#gpus[@]}

    # 1) 先生成全部任务（配置）
    local -a jobs=()
    local bench seed cfg
    for bench in ${BENCH_LIST}; do
        for seed in ${SEED_LIST}; do
            if cfg="$(make_probe_config "${bench}" "${seed}")"; then
                jobs+=("${bench}|${seed}|${cfg}")
            fi
        done
    done
    if (( ${#jobs[@]} == 0 )); then
        log "no jobs to run (all probes missing)"
        return 1
    fi
    log "prepared ${#jobs[@]} job(s), ${lanes} lane(s)"

    # 2) 按 lane 分批并行
    local i=0
    while (( i < ${#jobs[@]} )); do
        local -a pids=()
        local k
        for (( k=0; k<lanes && i<${#jobs[@]}; k++, i++ )); do
            local job="${jobs[i]}"
            local jb js jc
            IFS='|' read -r jb js jc <<< "${job}"
            run_matrix "20261124_P_${jb}_s${js}" "${jc}" "${jb}" "${js}" "${gpus[k]}" &
            pids+=($!)
            log "launched ${jb} s${js} on gpu=${gpus[k]} (pid=$!)"
        done
        local pid
        for pid in "${pids[@]}"; do
            wait "${pid}" || true
        done
        log "batch done (${i}/${#jobs[@]})"
    done

    log "======== P arm done ========"
}

main "$@"
