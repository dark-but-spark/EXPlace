#!/usr/bin/env bash
# 等 sb18 的 surtrig 批次跑完，再自动起 sb1 的 surtrig 批次（保持同时最多 3 卡）。
# 用法（服务器上，nohup 后台）：
#   nohup bash script/wait_then_surtrig_sb1.sh > /tmp/surtrig_sb1.log 2>&1 &
# 判据：sb18 批次的 summary.csv 里出现 3 条 ",SUCCESS,"，或 plan.tsv 里所有任务都有终态
#       （SUCCESS 记在 summary.csv，失败重试用尽则看 .gaveup——本脚本只用 summary 计数）。
set -u
ROOT=/data0/cjy_cxsj/EXPlace-test/EXPlace
PRE=$ROOT/long_runs/20261203_surtrig_sb18
NEXT_RUN_ROOT=$ROOT/long_runs/20261203_surtrig_sb1
WANT=3            # sb18 要 3 个 seed
MAX_WAIT_H=14     # 最多等 14 小时
SLEEP=180

cd "$ROOT" || exit 1
wait_done() {
  local n=0
  [[ -f "$PRE/summary.csv" ]] && n=$(grep -c ',SUCCESS,' "$PRE/summary.csv" || true)
  [[ "$n" -ge "$WANT" ]]
}

for ((i=0; i<MAX_WAIT_H*3600/SLEEP; i++)); do
  if wait_done; then
    echo "[$(date -u +%FT%TZ)] sb18 batch done -> launching sb1"
    break
  fi
  sleep "$SLEEP"
done

if ! wait_done; then
  echo "[$(date -u +%FT%TZ)] timeout after ${MAX_WAIT_H}h; NOT launching sb1" >&2
  exit 1
fi

bash script/gpu_budget_guard.sh 3 || { echo "budget guard refused" >&2; exit 1; }

RUN_ROOT=$NEXT_RUN_ROOT \
CONFIG=trig_surrogate_eval_sb1 \
BENCHMARKS="superblue1" \
SEEDS="3 7 11" \
VARIANTS="adaptive_global" \
GPU_IDS="0 2 3" \
RESUME=1 \
bash script/run_experiment_matrix.sh
