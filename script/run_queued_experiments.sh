#!/usr/bin/env bash
# 队列驱动：按顺序跑已排队的实验，每步都等 GPU 空闲后再启动。
#
# 等待机制复用 run_experiment_matrix.sh 的 GPU_IDS=auto：
#   GPU_MIN_FREE_MIB  该卡至少要有这么多空闲显存
#   GPU_MAX_UTILIZATION  该卡利用率低于此值
#   GPU_WAIT_SECONDS  最多等多久（默认 24h）
# 因此不必新写调度器；本脚本只负责「阶段顺序 + 探针结果→配置」的衔接。
#
# 用法：
#   tmux new-session -d -s explace-queue "bash script/run_queued_experiments.sh"
# 可安全重跑：所有矩阵调用都用 RESUME=1，已完成（有 SUCCESS）的任务会被跳过。

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"

QUEUE_GPU_MIN_FREE_MIB="${QUEUE_GPU_MIN_FREE_MIB:-18000}"
QUEUE_GPU_MAX_UTIL="${QUEUE_GPU_MAX_UTIL:-40}"
QUEUE_GPU_WAIT_SECONDS="${QUEUE_GPU_WAIT_SECONDS:-86400}"
QUEUE_GPU_POLL_SECONDS="${QUEUE_GPU_POLL_SECONDS:-60}"
QUEUE_SELECT="${QUEUE_SELECT:-last}"   # 探针提取方式：last | best
# 只允许从这些 run root 里取「探针」权重。绝不能全库搜，否则会抓到 H1/H2/warmstart
# 这些非探针 run 的 reward_weights.csv，生成出完全错误的方向。
PROBE_RUN_ROOTS="${PROBE_RUN_ROOTS:-20261124_probe_sb18 20261124_probe_rest}"

LOG_PATH="${PROJECT_ROOT}/long_runs/queue_driver.log"
mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    # 必须走 stderr：调用方可能用 cfg="$(make_probe_config ...)" 捕获 stdout，
    # 日志污染 stdout 会让配置名带上时间戳，矩阵脚本就找不到配置（rc=2）。
    echo "${line}" >&2
    echo "${line}" >> "${LOG_PATH}"
}

run_matrix() {
    local name="$1" config="$2" benchmarks="$3" seeds="$4" variants="$5"
    log "START  ${name}  config=${config} benches='${benchmarks}' seeds='${seeds}'"
    (
        cd "${PROJECT_ROOT}"
        RUN_ROOT="${PROJECT_ROOT}/long_runs/${name}" \
        CONFIG="${config}" \
        BENCHMARKS="${benchmarks}" \
        SEEDS="${seeds}" \
        VARIANTS="${variants}" \
        GPU_IDS=auto \
        GPU_MIN_FREE_MIB="${QUEUE_GPU_MIN_FREE_MIB}" \
        GPU_MAX_UTILIZATION="${QUEUE_GPU_MAX_UTIL}" \
        GPU_WAIT_SECONDS="${QUEUE_GPU_WAIT_SECONDS}" \
        GPU_POLL_SECONDS="${QUEUE_GPU_POLL_SECONDS}" \
        RESUME=1 \
        bash "${PROJECT_ROOT}/script/run_experiment_matrix.sh"
    )
    local rc=$?
    log "END    ${name}  rc=${rc}"
    return "${rc}"
}

# 找某个 benchmark/seed 最新的 **探针** reward_weights.csv
# 只在 PROBE_RUN_ROOTS 指定的目录里找（避免误取其它实验的权重）。
latest_weights() {
    local bench="$1" seed="$2" root candidate best="" best_mtime=0 mtime
    for root in ${PROBE_RUN_ROOTS}; do
        for candidate in "${PROJECT_ROOT}"/long_runs/"${root}"/adaptive_global/"${bench}"/seed_"${seed}"/output/rl_logs/"${bench}"/*/reward_weights.csv; do
            [[ -f "${candidate}" ]] || continue
            mtime=$(stat -c %Y "${candidate}" 2>/dev/null || echo 0)
            if (( mtime > best_mtime )); then
                best_mtime=${mtime}
                best="${candidate}"
            fi
        done
    done
    [[ -n "${best}" ]] && printf '%s\n' "${best}"
}

# 从探针结果生成 P 臂的 warm-start 配置；成功则打印配置名，失败打印空
make_probe_config() {
    local bench="$1" seed="$2"
    local short="${bench#superblue}"
    local name="probe_warm_sb${short}_s${seed}"
    local out="${PROJECT_ROOT}/config/${name}.yaml"
    local weights
    weights="$(latest_weights "${bench}" "${seed}")"
    if [[ -z "${weights}" ]]; then
        log "SKIP   ${name}: no PROBE reward_weights.csv found in ${PROBE_RUN_ROOTS}"
        return 1
    fi
    # 探针必须真的触发过更新（否则方向未学到）
    local updated
    updated="$("${PYTHON_BIN}" - "${weights}" <<'PY'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], newline='')))
print(sum(1 for r in rows if r.get('updated', '0').strip() == '1'))
PY
)"
    if [[ "${updated}" -lt 1 ]]; then
        log "SKIP   ${name}: probe made 0 weight updates (${weights})"
        return 1
    fi
    if ! "${PYTHON_BIN}" "${PROJECT_ROOT}/script/probe_direction.py" \
            "${weights}" \
            --template "${PROJECT_ROOT}/config/adaptive_global_e200.yaml" \
            --output "${out}" \
            --name "${name}" \
            --episode 3000 \
            --select "${QUEUE_SELECT}" >> "${LOG_PATH}" 2>&1; then
        log "SKIP   ${name}: probe_direction.py failed"
        return 1
    fi
    log "CONFIG ${name} <- ${weights} (updates=${updated}, select=${QUEUE_SELECT})"
    if [[ ! -f "${out}" ]]; then
        log "SKIP   ${name}: config was not written to ${out}"
        return 1
    fi
    printf '%s\n' "${name}"
}

# ---------------------------------------------------------------- 阶段编排
main() {
    log "================ queue driver start ================"
    log "GPU gate: free>=${QUEUE_GPU_MIN_FREE_MIB}MiB util<=${QUEUE_GPU_MAX_UTIL}%, wait<=${QUEUE_GPU_WAIT_SECONDS}s"

    # ---- 阶段 1：补齐探针（sb18 seed11 + superblue1 三个 seed）
    log "---- stage 1: remaining probes ----"
    run_matrix "20261124_probe_rest" "adaptive_global_probe500" \
        "superblue18 superblue1" "11 3 7" "adaptive_global" || true

    # ---- 阶段 2：P 臂（每个 seed 用自己探针方向生成配置）
    log "---- stage 2: P arm (probe warm-start) ----"
    local bench seed cfg
    for bench in superblue18 superblue1; do
        for seed in 3 7 11; do
            cfg="$(make_probe_config "${bench}" "${seed}")" || continue
            run_matrix "20261124_P_${bench}_s${seed}" "${cfg}" \
                "${bench}" "${seed}" "adaptive_global" || true
        done
    done

    # ---- 阶段 3：B0 臂（EXPlace 原始初始，3500 轮）
    log "---- stage 3: B0 arm (EXPlace defaults, 3500 eps) ----"
    run_matrix "20261124_B0_sb18" "adaptive_global_base3500" \
        "superblue18" "3 7 11" "adaptive_global" || true
    run_matrix "20261124_B0_sb1" "adaptive_global_base3500" \
        "superblue1" "3 7 11" "adaptive_global" || true

    # ---- 阶段 4：B0-uniform 消融（区分「探到信息」vs「逃出坏默认」）
    log "---- stage 4: B0 uniform control ----"
    run_matrix "20261124_B0u_sb18" "adaptive_global_base3500_uniform" \
        "superblue18" "3 7 11" "adaptive_global" || true

    # ---- 阶段 5：补漏（ep15000 seed11；H2 的 flaky 失败任务）
    log "---- stage 5: top-ups ----"
    run_matrix "20261123_ep15000" "adaptive_global_dfinit_ep15000" \
        "superblue18" "11" "adaptive_global" || true
    run_matrix "20261124_H2_dfhierheavy_adapt" "adaptive_global_e200_dfhierheavy" \
        "superblue18" "3" "adaptive_global" || true

    log "================ queue driver done ================"
}

main "$@"
