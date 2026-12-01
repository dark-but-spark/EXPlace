#!/usr/bin/env bash
# 硬性卡预算守卫：EXPlace 最多同时占 N 张卡（默认 3），且禁止 GPU_IDS=auto。
#
# 背景：2026-12-01 早上有一次同时跑 9 个任务、占 6 张卡的事故（bestalign 3 +
# opening alpha=0.5 3 + opening alpha=0 用 GPU_IDS=auto 又抢了 3 张）。
# 组里还有别人的运行，所以把「最多 3 张卡」写成可执行检查，而不是口头约定。
#
# 用法（在队列脚本开头）：
#   source "$(dirname "$0")/gpu_budget_guard.sh"
#   assert_gpu_budget 3 || exit 1
#
# 手动检查：
#   bash script/gpu_budget_guard.sh            # 打印当前占用与是否超预算
#   bash script/gpu_budget_guard.sh 3          # 超预算则 exit 1

set -uo pipefail

# 本用户（cjy_cxsj）的 EXPlace 训练进程占用的 (pid, gpu) 列表
explace_gpu_usage() {
    /usr/bin/python3 - <<'PY'
import subprocess
index = {}
for line in subprocess.run(["nvidia-smi", "--query-gpu=index,uuid", "--format=csv,noheader"],
                           capture_output=True, text=True).stdout.splitlines():
    i, u = [x.strip() for x in line.split(",")]
    index[u] = i
rows = []
for line in subprocess.run(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid"],
                           capture_output=True, text=True).stdout.splitlines()[1:]:
    uuid, pid = [x.strip() for x in line.split(",")]
    user = subprocess.run(["ps", "-o", "user=", "-p", pid],
                          capture_output=True, text=True).stdout.strip()
    cmd = subprocess.run(["ps", "-o", "args=", "-p", pid],
                         capture_output=True, text=True).stdout.strip()
    if user == "cjy_cxsj" and "src.main" in cmd:
        rows.append((index.get(uuid, "?"), pid))
for gpu, pid in sorted(rows, key=lambda r: int(r[0]) if r[0].isdigit() else 99):
    print(f"{gpu} {pid}")
PY
}

assert_gpu_budget() {
    local max_cards="${1:-3}"
    local usage cards count
    usage=$(explace_gpu_usage)
    cards=$(printf '%s\n' "${usage}" | awk 'NF{print $1}' | sort -u | tr '\n' ' ')
    count=$(printf '%s\n' "${usage}" | awk 'NF{print $1}' | sort -u | wc -l)
    echo "[gpu-budget] EXPlace 当前占用 ${count} 张卡: ${cards:-none}（上限 ${max_cards}）" >&2
    if (( count >= max_cards )); then
        echo "[gpu-budget] 已达上限，拒绝再起新任务。等已有任务结束或把上限调高（不建议）。" >&2
        return 1
    fi
    return 0
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    assert_gpu_budget "${1:-3}"
fi
