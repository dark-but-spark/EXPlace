#!/usr/bin/env bash
# 等 20261126_sb1_unif_s7（OpenTimer flaky 重跑）成功后，自动归档 E3 并刷新数字/图。
# 用法：tmux new-session -d -s e3fin "bash script/finish_after_sb1_unif.sh"
set -uo pipefail
ROOT=/data0/cjy_cxsj/EXPlace-test/EXPlace
cd "$ROOT" || exit 1
SUCCESS=long_runs/20261126_sb1_unif_s7/adaptive_global/superblue1/seed_7/SUCCESS
LOG=long_runs/e3_finish.log
for _ in $(seq 1 720); do          # 最多等 12h
    if [[ -f "$SUCCESS" ]]; then
        echo "[$(date -u +%FT%TZ)] s7 SUCCESS -> archiving E3" >> "$LOG"
        /usr/bin/python3 script/archive_queue_20261126.py --only e3 >> "$LOG" 2>&1
        /usr/bin/python3 script/export_fig_numbers.py --outdir reports/fig_numbers >> "$LOG" 2>&1
        /usr/bin/python3 script/plot_group_meeting.py --outdir reports/group_meeting_2026-11-27 >> "$LOG" 2>&1
        echo "[$(date -u +%FT%TZ)] done" >> "$LOG"
        exit 0
    fi
    sleep 60
done
echo "[$(date -u +%FT%TZ)] TIMEOUT waiting for s7" >> "$LOG"
exit 1
