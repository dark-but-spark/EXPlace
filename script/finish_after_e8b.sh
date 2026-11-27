#!/usr/bin/env bash
# 等 20261127_e8b_s11 成功后，刷新归档 + fig_numbers + fig9/fig10。
set -uo pipefail
ROOT=/data0/cjy_cxsj/EXPlace-test/EXPlace
cd "$ROOT" || exit 1
LOG=long_runs/e8b_finish.log
for _ in $(seq 1 240); do
    if [[ -f long_runs/20261127_e8b_s11/adaptive_global/superblue18/seed_11/SUCCESS ]]; then
        echo "[$(date -u +%FT%TZ)] s11 SUCCESS -> archive+figures" >> "$LOG"
        /usr/bin/python3 script/archive_queue_20261126.py --only e10_grid e8 >> "$LOG" 2>&1
        /usr/bin/python3 script/export_fig_numbers.py --outdir reports/fig_numbers >> "$LOG" 2>&1
        /usr/bin/python3 script/plot_group_meeting.py --outdir reports/group_meeting_2026-11-27 >> "$LOG" 2>&1
        echo "[$(date -u +%FT%TZ)] done" >> "$LOG"
        exit 0
    fi
    sleep 60
done
echo "[$(date -u +%FT%TZ)] TIMEOUT" >> "$LOG"
exit 1
