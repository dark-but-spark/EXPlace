#!/usr/bin/env bash
# Manage the vendored OpenROAD-flow tree (264 MB, 639 files) that is NOT tracked on
# cjy-test. See patches/openroad-flow/README.md for what it is and what we changed.
#
#   script/setup_openroad_flow.sh restore [--force]   # clone the pinned vendor branch
#   script/setup_openroad_flow.sh check               # verify the 13 EXPlace overlay files
#   script/setup_openroad_flow.sh status              # presence + pin
#
# Env overrides: OPENROAD_FLOW_REMOTE (default: our fork), OPENROAD_FLOW_BRANCH.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${ROOT}/OpenROAD-flow"
OVERLAY="${ROOT}/patches/openroad-flow"
REMOTE="${OPENROAD_FLOW_REMOTE:-https://github.com/dark-but-spark/EXPlace.git}"
BRANCH="${OPENROAD_FLOW_BRANCH:-vendor/openroad-flow}"

# The files we own inside the vendor tree (see README.md).
OVERLAY_FILES=(
  designs/nangate45/ariane133/config_EXPlace.mk
  designs/nangate45/ariane133/own_pdn.tcl
  designs/nangate45/ariane136/config_EXPlace.mk
  designs/nangate45/ariane136/own_pdn.tcl
  designs/nangate45/black_parrot/config_EXPlace.mk
  designs/nangate45/black_parrot/own_pdn.tcl
  designs/nangate45/bp_be_top/config_EXPlace.mk
  designs/nangate45/bp_be_top/own_pdn.tcl
  designs/nangate45/bp_fe_top/config_EXPlace.mk
  designs/nangate45/bp_fe_top/own_pdn.tcl
  designs/nangate45/swerv_wrapper/config_EXPlace.mk
  designs/nangate45/swerv_wrapper/own_pdn.tcl
  scripts/write_ref_sdc.tcl
)

log() { printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >&2; }

cmd_status() {
  if [[ ! -d "$TARGET" ]]; then
    log "OpenROAD-flow/: MISSING (run: $0 restore)"
    return 1
  fi
  local n
  n=$(find "$TARGET" -type f | wc -l)
  log "OpenROAD-flow/: present, ${n} files"
  if [[ -d "$TARGET/.git" ]]; then
    log "vendor pin: $(git -C "$TARGET" log --oneline -1 2>/dev/null || echo 'unknown')"
  else
    log "vendor pin: no nested .git (plain copy)"
  fi
}

cmd_check() {
  if [[ ! -d "$TARGET" ]]; then
    log "OpenROAD-flow/ is missing; nothing to check"
    return 1
  fi
  local bad=0 f
  for f in "${OVERLAY_FILES[@]}"; do
    if ! diff -q "${OVERLAY}/${f}" "${TARGET}/${f}" >/dev/null 2>&1; then
      log "DRIFT  ${f}"
      bad=$((bad + 1))
    fi
  done
  if (( bad == 0 )); then
    log "overlay OK: ${#OVERLAY_FILES[@]} files match patches/openroad-flow/"
  else
    log "${bad} of ${#OVERLAY_FILES[@]} overlay files differ from patches/openroad-flow/"
    log "If the change is intentional: copy it back into patches/openroad-flow/ and update the vendor branch."
    return 1
  fi
}

cmd_restore() {
  local force=0
  [[ "${1:-}" == "--force" ]] && force=1
  if [[ -d "$TARGET" && -n "$(find "$TARGET" -maxdepth 1 -mindepth 1 -print -quit 2>/dev/null)" && $force -eq 0 ]]; then
    log "OpenROAD-flow/ already exists and is not empty; refusing (use --force to replace)"
    log "The cloud copy carries ~2.4 GB of build artifacts that are not reconstructible by re-cloning."
    return 1
  fi
  local tmp
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  log "cloning ${BRANCH} from ${REMOTE} ..."
  git clone --depth 1 --single-branch --branch "$BRANCH" "$REMOTE" "${tmp}/orf"
  if [[ $force -eq 1 && -d "$TARGET" ]]; then
    log "replacing existing OpenROAD-flow/ (build artifacts are lost)"
    rm -rf "$TARGET"
  fi
  mv "${tmp}/orf" "$TARGET"
  log "restored $TARGET ($(find "$TARGET" -type f | wc -l) files)"
  if [[ -d "$TARGET/.git" ]]; then
    log "note: nested .git kept so the tree can be updated; the parent repo ignores it"
  fi
  cmd_check
}

case "${1:-}" in
  restore) shift; cmd_restore "${1:-}" ;;
  check)   cmd_check ;;
  status)  cmd_status ;;
  *)       sed -n '2,12p' "${BASH_SOURCE[0]}"; exit 2 ;;
esac
