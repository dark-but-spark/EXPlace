#!/usr/bin/env bash
# queue_runner.sh <queue_dir_name> — 无状态 GPU 感知队列运行器（通用版）
# 用法: bash script/queue_runner.sh queue_20261203
# 队列目录 <root>/<queue_dir_name>/ 里必须有 tasks.tsv（表头 + 每行
# RUN_ROOT<TAB>CONFIG<TAB>BENCH<TAB>SEED<TAB>VARIANTS）。
#
# 状态只来自三处事实，不依赖内存变量（runner 死掉重启也能接管）：
#   完成: $ROOT/long_runs/<rr>/summary.csv 里出现 ,SUCCESS,
#   在跑: $QDIR/<rr>.pid 存在且 kill -0 通过
#   占用: $QDIR/<rr>.gpu 记录该 lane 用的卡
#   失败重试一次: <rr>.failed；再失败: <rr>.gaveup（永久跳过）
# 只用完全没有 compute apps 的卡，绝不与别的任务共享。
set -u
ROOT=/data0/cjy_cxsj/EXPlace-test/EXPlace
QNAME=${1:?usage: queue_runner.sh <queue_dir_name, e.g. queue_20261203>}
QDIR=$ROOT/$QNAME
TASKS=$QDIR/tasks.tsv
LOG=$QDIR/runner.log
[[ -f $TASKS ]] || { echo "missing $TASKS" >&2; exit 2; }
: >> "$LOG"

log(){ echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" >> "$LOG"; }

free_gpus(){
  /usr/bin/python3.10 - <<'PY'
import subprocess
def q(a): return subprocess.run(a, capture_output=True, text=True).stdout.strip().splitlines()
apps = {l.split(',')[1].strip() for l in q(['nvidia-smi','--query-compute-apps=gpu_uuid','--format=csv,noheader']) if ',' in l}
for l in q(['nvidia-smi','--query-gpu=index,uuid','--format=csv,noheader']):
    if ',' not in l:
        continue
    idx, uuid = [p.strip() for p in l.split(',')]
    if uuid not in apps:
        print(idx)
PY
}

task_done(){ local s=$ROOT/long_runs/$1/summary.csv; [[ -f $s ]] && grep -q ',SUCCESS,' "$s"; }
lane_running(){ local pf=$QDIR/$1.pid; [[ -f $pf ]] && kill -0 "$(cat "$pf")" 2>/dev/null; }
task_finished(){ task_done "$1" || [[ -f $QDIR/$1.gaveup ]]; }

gpu_in_use(){
  local g=$1 f r
  for f in "$QDIR"/*.gpu; do
    [[ -e $f ]] || continue
    r=$(basename "$f" .gpu)
    if lane_running "$r" && [[ "$(cat "$f")" == "$g" ]]; then return 0; fi
  done
  return 1
}

log "===== queue runner start: $QNAME ====="
while true; do
  # 清理：重试过仍失败的标记 gaveup，永久跳过
  while IFS=$'\t' read -r rr cfg bench seed var; do
    [[ -z "${rr:-}" || "$rr" == \#* ]] && continue
    task_finished "$rr" && continue
    lane_running "$rr" && continue
    if [[ -f $QDIR/$rr.failed ]]; then
      touch "$QDIR/$rr.gaveup"
      log "GIVEUP task=$rr (failed twice)"
    fi
  done < "$TASKS"

  # 每张空闲卡领一个任务
  for gpu in $(free_gpus); do
    gpu_in_use "$gpu" && continue
    picked=""
    while IFS=$'\t' read -r rr cfg bench seed var; do
      [[ -z "${rr:-}" || "$rr" == \#* ]] && continue
      task_finished "$rr" && continue
      lane_running "$rr" && continue
      if [[ -f $QDIR/$rr.pid ]]; then
        touch "$QDIR/$rr.failed"   # 这是第二次（也是最后一次）机会
        log "RETRY task=$rr"
      fi
      ( cd "$ROOT" && RUN_ROOT=$ROOT/long_runs/$rr CONFIG=$cfg BENCHMARKS=$bench \
        SEEDS="$seed" VARIANTS=$var GPU_IDS="$gpu" RESUME=1 \
        bash script/run_experiment_matrix.sh >> "$QDIR/${rr}.log" 2>&1 ) &
      echo $! > "$QDIR/$rr.pid"
      echo "$gpu" > "$QDIR/$rr.gpu"
      log "LAUNCH task=$rr config=$cfg bench=$bench seed=$seed gpu=$gpu pid=$!"
      picked=1
      break
    done < "$TASKS"
    [[ -z "$picked" ]] && break
  done

  alldone=1
  while IFS=$'\t' read -r rr cfg bench seed var; do
    [[ -z "${rr:-}" || "$rr" == \#* ]] && continue
    task_finished "$rr" || { alldone=0; break; }
  done < "$TASKS"
  (( alldone )) && { log "===== queue runner finished: all tasks done/gaveup ====="; break; }
  sleep 60
done
