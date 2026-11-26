#!/usr/bin/env bash
# 等当前队列驱动（explace-queue）跑完后，自动补跑 P 臂。
#
# 背景：run_queued_experiments.sh 的 log() 曾把日志写到 stdout，污染了
# cfg="$(make_probe_config ...)" 的捕获，导致 P 臂 6 个任务全部 rc=2 失败。
# 该 bug 已在本地修好；为避免覆盖正在运行的脚本（bash 会按偏移继续读文件，
# 运行中改写可能出错），修好的版本先上传为 run_queued_experiments.sh.fixed，
# 等检测到当前驱动真正结束后再由本脚本替换上去。
#
# 用法：
#   tmux new-session -d -s explace-pwait "bash script/run_P_arm_after_queue.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

LOG_PATH="${PROJECT_ROOT}/long_runs/P_arm_wait.log"
DRIVER_LOG="${PROJECT_ROOT}/long_runs/queue_driver.log"
DONE_MARKER="queue driver done"
WAIT_TIMEOUT_SECONDS="${WAIT_TIMEOUT_SECONDS:-259200}"   # 72h
POLL_SECONDS="${POLL_SECONDS:-120}"

mkdir -p "${PROJECT_ROOT}/long_runs"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG_PATH}"
}

queue_driver_alive() {
    pgrep -f "run_queued_experiments.sh" >/dev/null 2>&1
}

matrix_alive() {
    pgrep -f "run_experiment_matrix.sh" >/dev/null 2>&1
}

wait_for_queue_done() {
    local elapsed=0
    while :; do
        local marker_seen=0
        if [[ -f "${DRIVER_LOG}" ]] && grep -q "${DONE_MARKER}" "${DRIVER_LOG}" 2>/dev/null; then
            marker_seen=1
        fi
        if (( marker_seen == 1 )) && ! queue_driver_alive && ! matrix_alive; then
            log "queue driver finished and no matrix process alive"
            return 0
        fi
        if (( elapsed >= WAIT_TIMEOUT_SECONDS )); then
            log "TIMEOUT waiting for queue driver (${elapsed}s)"
            return 1
        fi
        if (( elapsed % 1800 == 0 )); then
            log "waiting... elapsed=${elapsed}s marker=${marker_seen} driver_alive=$(queue_driver_alive && echo yes || echo no) matrix_alive=$(matrix_alive && echo yes || echo no)"
        fi
        sleep "${POLL_SECONDS}"
        elapsed=$((elapsed + POLL_SECONDS))
    done
}

install_fixed_driver() {
    local fixed="${PROJECT_ROOT}/script/run_queued_experiments.sh.fixed"
    local target="${PROJECT_ROOT}/script/run_queued_experiments.sh"
    if [[ -f "${fixed}" ]]; then
        cp "${fixed}" "${target}" && chmod +x "${target}" \
            && rm -f "${fixed}" \
            && log "installed fixed run_queued_experiments.sh (log -> stderr)"
    else
        log "no .fixed driver found; leaving current script untouched"
    fi
}

main() {
    log "================ P arm waiter start ================"
    if ! wait_for_queue_done; then
        log "abort: queue driver did not finish in time"
        exit 1
    fi
    install_fixed_driver

    log "launching P arm"
    P_ARM_LOG="${PROJECT_ROOT}/long_runs/P_arm.log"
    bash "${PROJECT_ROOT}/script/run_P_arm.sh" 2>&1 | tee -a "${P_ARM_LOG}"
    local rc=${PIPESTATUS[0]}
    log "================ P arm waiter done (rc=${rc}) ================"
    exit "${rc}"
}

main "$@"
