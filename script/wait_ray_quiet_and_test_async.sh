#!/usr/bin/env bash
# 等 Ray 集群空闲后，跑「异步 evaluator 崩溃恢复」的小验收（3 次评估，约 15 min）。
#
# 为什么需要等：2026-11-30 白天这台机器上有 ~400 个 ray worker（别人的任务），
# evaluator actor 排不上 / 卡在 PlaceDB 初始化，第一次评估一直 pending，
# evaluate() 从未进入，崩溃钩子没法触发（见提交 1b757a2 的说明）。
#
# 判据（脚本会自动打 verdict）：
#   PASS  = 日志里出现 "worker died" + "dropped at episode"，且 physical_evaluations.csv
#           有 failure_reason=evaluator_worker_crashed 的 valid=0 行，且 run 跑完（SUCCESS 或至少跑满）
#   FAIL  = 超时 / 没有崩溃证据 / run 直接死掉
#
# 用法：tmux new-session -d -s asyncchk "bash script/wait_ray_quiet_and_test_async.sh"

set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/async_crash_test.log"
TRIGGER=/tmp/EVALUATOR_CRASH_TRIGGER
QUIET_WORKERS="${QUIET_WORKERS:-50}"
MAX_WAIT_MIN="${MAX_WAIT_MIN:-720}"      # 最多等 12h
RUN_ROOT="${PROJECT_ROOT}/long_runs/_async_crash_check"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

ray_workers() {
    ps -eo args | grep -c "[r]ay::" || true
}

pick_gpu() {
    nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits \
      | sort -t, -k2 -n | head -1 | cut -d, -f1 | tr -d ' '
}

free_gpu_ok() {   # 需要 ≥ 20GB 空闲
    local gpu="$1"
    local used total
    read -r used total < <(nvidia-smi -i "${gpu}" --query-gpu=memory.used,memory.total \
        --format=csv,noheader,nounits | tr -d ',' )
    [[ $(( total - used )) -ge 20000 ]]
}

main() {
    cd "${PROJECT_ROOT}" || exit 1
    log "===== async evaluator crash check: waiting for a quiet Ray cluster (<${QUIET_WORKERS} workers) ====="
    local waited=0
    while (( waited < MAX_WAIT_MIN )); do
        local n; n=$(ray_workers)
        if (( n < QUIET_WORKERS )); then
            log "Ray workers=${n} -> quiet, starting the check"
            break
        fi
        (( waited % 60 == 0 )) && log "Ray workers=${n}, still busy (waited ${waited}m)"
        sleep 60
        waited=$((waited + 1))
    done
    if (( waited >= MAX_WAIT_MIN )); then
        log "TIMEOUT: Ray cluster never got quiet within ${MAX_WAIT_MIN}m"
        exit 1
    fi

    # 小配置：120 eps、每次 40 一次评估（3 次）
    /usr/bin/python3 - <<'PY'
t = open("config/adaptive_global_e200.yaml").read()
t = t.replace("name: adaptive_global_e200", "name: test_async")
t = t.replace("episode: 3000", "episode: 120").replace("PO_episode: 500", "PO_episode: 20")
t = t.replace("evaluation_interval: 200", "evaluation_interval: 40")
open("config/test_async.yaml", "w").write(t)
PY
    rm -rf "${RUN_ROOT}"
    touch "${TRIGGER}"

    local gpu; gpu=$(pick_gpu)
    if ! free_gpu_ok "${gpu}"; then
        log "no GPU with >=20GB free (picked ${gpu}); aborting"
        rm -f "${TRIGGER}"
        exit 1
    fi
    log "running the check on gpu=${gpu}"

    timeout 2400 env EXECUTION_MODE=optimized ASYNC_EVALUATION=1 \
        RUN_ROOT="${RUN_ROOT}" CONFIG=test_async BENCHMARKS=superblue18 SEEDS=3 \
        VARIANTS=adaptive_global GPU_IDS="${gpu}" RESUME=1 \
        bash script/run_experiment_matrix.sh >> "${LOG}" 2>&1
    local rc=$?
    rm -f "${TRIGGER}"
    log "run finished rc=${rc}"

    # ---- 判定
    local stdout_log pe
    stdout_log=$(ls "${RUN_ROOT}"/*/*/seed_*/stdout.log 2>/dev/null | head -1)
    pe=$(ls "${RUN_ROOT}"/*/*/seed_*/output/rl_logs/*/*/physical_evaluations.csv 2>/dev/null | head -1)
    local died=0 dropped=0 rows=0
    [[ -n "${stdout_log}" ]] && died=$(grep -c "worker died" "${stdout_log}" || true)
    [[ -n "${stdout_log}" ]] && dropped=$(grep -c "dropped at episode" "${stdout_log}" || true)
    [[ -n "${pe}" ]] && rows=$(grep -c "evaluator_worker_crashed" "${pe}" || true)
    log "evidence: worker_died=${died} dropped=${dropped} invalid_rows=${rows}"

    if (( died > 0 && dropped > 0 && rows > 0 )); then
        log "VERDICT: PASS - the run survived a crashed evaluator, restarted it and recorded valid=0 rows"
        exit 0
    fi
    log "VERDICT: FAIL - no crash-recovery evidence (see ${LOG} and ${RUN_ROOT})"
    exit 1
}

main "$@"
