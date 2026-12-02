#!/usr/bin/env bash
# 等 T=0.10 的 seed29 落地 → 重算归档 + 重出 5 张组会 SVG（放到 reports/group_meeting_2026-12-03/）。
# 用法：tmux new-session -d -s refresh "bash script/refresh_after_seed29.sh"
set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
LOG="${PROJECT_ROOT}/long_runs/refresh_after_seed29.log"
SUCCESS="${PROJECT_ROOT}/long_runs/20261129_opT010_s29/adaptive_global/superblue18/seed_29/SUCCESS"

log() {
    local line
    line="[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"
    echo "${line}" >&2
    echo "${line}" >> "${LOG}"
}

main() {
    cd "${PROJECT_ROOT}" || exit 1
    log "waiting for ${SUCCESS}"
    local i
    for i in $(seq 1 720); do          # 最多 12h
        [[ -f "${SUCCESS}" ]] && break
        sleep 60
    done
    if [[ ! -f "${SUCCESS}" ]]; then
        log "TIMEOUT waiting for seed29"
        exit 1
    fi
    log "seed29 landed; refreshing archives and figures"

    /usr/bin/python3 script/archive_queue_20261126.py --only op e1 e1_sb1 e3 e8 e10_grid sb1_dir >> "${LOG}" 2>&1
    /usr/bin/python3 script/plot_group_meeting_1203.py --outdir reports/group_meeting_2026-12-03 >> "${LOG}" 2>&1
    /usr/bin/python3 script/export_fig_numbers.py --outdir reports/fig_numbers >> "${LOG}" 2>&1

    # 把 T=0.10 这一格的最终数字打出来，方便直接抄进文档（不手写）
    /usr/bin/python3 - >> "${LOG}" 2>&1 <<'PY'
import glob, csv, statistics as st
roots = ["long_runs/20261129_opT010_s3", "long_runs/20261129_opT010_s11",
         "long_runs/20261129_opT010_s29"]
vals = {}
for root in roots:
    for f in glob.glob(root + "/adaptive_global/superblue18/seed_*/output/rl_logs/superblue18/*/physical_evaluations.csv"):
        seed = f.split("/seed_")[1].split("/")[0]
        rows = [r for r in csv.DictReader(open(f)) if r.get("valid", "1") == "1"]
        if rows:
            v = [float(r["gp_hpwl"]) for r in rows]
            vals[seed] = (min(v) / 1e6, v[-1] / 1e6)
base = 272545792.0
b = [x[0] for x in vals.values()]
print("T=0.10 summary: n=%d best=%.2fM (%+.2f%%) final=%.2fM  per-seed %s" % (
    len(b), st.mean(b), 100 * (st.mean(b) * 1e6 - base) / base,
    st.mean([x[1] for x in vals.values()]),
    " ".join("%s:%.1f" % (s, vals[s][0]) for s in sorted(vals, key=int))))
PY
    log "refresh done (figures in reports/group_meeting_2026-12-03/)"
}

main "$@"
