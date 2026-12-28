#!/usr/bin/env bash
# NEXUS TV OS: read-only hardware inventory collector (Linux / macOS host)
#
# What it does:
#   Connects to the TV box over ADB and runs ONLY read commands listed in
#   scripts/device/inventory-sections.txt. Saves every result to a folder on
#   this computer, writes SHA-256 checksums, and packs a .tar.gz archive.
#
# What it never does:
#   It never writes to the TV box, never pushes files to it, never reboots it,
#   never changes settings. It does not run "adb root" or "su" unless you ask
#   for it with --adb-root or --su.
#
# Usage:
#   ./scripts/host/collect-inventory.sh [--serial SERIAL] [--out DIR]
#                                       [--adb-root] [--su] [--skip-large]
#
#   --serial SERIAL  choose a device when more than one is connected
#   --out DIR        output parent folder (default: ./inventory-output)
#   --adb-root       try "adb root" first (works only on userdebug/eng stock
#                    builds; restarts adbd as root; undo with "adb unroot")
#   --su             use an existing "su" binary on the box for root sections
#   --skip-large     skip dumpsys package, logcat and full device-tree dump
#
# Exit codes: 0 ok, 1 usage error, 2 adb missing, 3 no device, 4 not authorised
set -u

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(cd "$SCRIPT_DIR/../.." && pwd)
SECTIONS="$REPO_ROOT/scripts/device/inventory-sections.txt"
TOOL_VERSION="0.1.3"

SERIAL=""
OUT_PARENT="./inventory-output"
TRY_ADB_ROOT=0
USE_SU=0
SKIP_LARGE=0
SECTION_TIMEOUT=120

die() { echo "ERROR: $*" >&2; exit "${2:-1}"; }
info() { echo "[inventory] $*"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --serial) SERIAL="${2:-}"; shift 2 ;;
    --out) OUT_PARENT="${2:-}"; shift 2 ;;
    --adb-root) TRY_ADB_ROOT=1; shift ;;
    --su) USE_SU=1; shift ;;
    --skip-large) SKIP_LARGE=1; shift ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) die "unknown option: $1 (see --help)" 1 ;;
  esac
done

[ -r "$SECTIONS" ] || die "cannot read $SECTIONS" 1
command -v adb >/dev/null 2>&1 || die "adb not found. Install Android platform-tools: see docs/hardware/inventory/HOW_TO_RUN_INVENTORY.md" 2

ADB=(adb)
[ -n "$SERIAL" ] && ADB=(adb -s "$SERIAL")

TIMEOUT_CMD=()
if command -v timeout >/dev/null 2>&1; then TIMEOUT_CMD=(timeout "$SECTION_TIMEOUT")
elif command -v gtimeout >/dev/null 2>&1; then TIMEOUT_CMD=(gtimeout "$SECTION_TIMEOUT"); fi

# ---- device checks -------------------------------------------------------
state=$("${ADB[@]}" get-state 2>&1 | tr -d '\r')
case "$state" in
  device) ;;
  *unauthorized*) die "the TV box has not authorised this computer. Look at the TV screen, tick 'Always allow' and press OK, then run again." 4 ;;
  *"more than one"*) "${ADB[@]}" devices -l; die "more than one device connected. Re-run with --serial <serial> from the list above." 1 ;;
  *) "${ADB[@]}" devices -l; die "no device in 'device' state (got: $state). Check USB cable/port or 'adb connect <ip>:5555'." 3 ;;
esac

if [ "$TRY_ADB_ROOT" -eq 1 ]; then
  info "trying 'adb root' (only works on userdebug/eng builds)"
  "${ADB[@]}" root 2>&1 | sed 's/^/  /'
  sleep 3
  "${ADB[@]}" wait-for-device
fi

ROOT_MODE="none"
if [ "$("${ADB[@]}" shell id -u 2>/dev/null | tr -d '\r')" = "0" ]; then
  ROOT_MODE="adbd"
elif [ "$USE_SU" -eq 1 ]; then
  if [ "$("${ADB[@]}" shell 'su 0 id -u' 2>/dev/null | tr -d '\r')" = "0" ]; then ROOT_MODE="su0"
  elif [ "$("${ADB[@]}" shell "su -c 'id -u'" 2>/dev/null | tr -d '\r')" = "0" ]; then ROOT_MODE="suc"
  else info "--su given but su did not give root; root sections will be skipped"; fi
fi
info "root mode: $ROOT_MODE"

dev_serial=$("${ADB[@]}" get-serialno 2>/dev/null | tr -d '\r\n' | tr -c 'A-Za-z0-9._-' '_')
stamp=$(date -u '+%Y%m%dT%H%M%SZ')
OUT="$OUT_PARENT/inventory-${dev_serial:-unknown}-$stamp"
umask 077
mkdir -p "$OUT_PARENT" || die "cannot create output parent" 1
mkdir "$OUT" "$OUT/sections" || die "cannot create fresh output" 1
# Freeze the exact input used for both metadata and execution across long runs.
cp "$SECTIONS" "$OUT/inventory-sections.txt" || die "cannot snapshot sections" 1
SECTIONS="$OUT/inventory-sections.txt"
info "output: $OUT"

{
  echo "tool: nexus-tv-os collect-inventory.sh $TOOL_VERSION"
  echo "repo_commit: $(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "sections_sha256: $( (sha256sum "$SECTIONS" 2>/dev/null || shasum -a 256 "$SECTIONS") | cut -d' ' -f1)"
  echo "host_os: $(uname -a)"
  echo "host_utc: $stamp"
  echo "adb_version: $(adb version 2>&1 | head -2 | tr '\n' ' ')"
  echo "root_mode: $ROOT_MODE"
  echo "devices:"; "${ADB[@]}" devices -l
} > "$OUT/collection-info.txt" 2>&1

b64() { base64 | tr -d '\n'; }

# Run one section's commands on the device. The script is passed base64-encoded
# on the command line and decoded by the device's toybox, so nothing is pushed
# or written to the device.
run_section() {
  local name="$1" needs_root="$2" binary="$3" body="$4" enc remote outfile
  enc=$(printf '%s\n' "$body" | b64)
  if [ "$needs_root" = 1 ]; then
    case "$ROOT_MODE" in
      adbd) remote="echo $enc | base64 -d | sh" ;;
      su0)  remote="echo $enc | base64 -d | su 0 sh" ;;
      suc)  remote="echo $enc | base64 -d | su -c sh" ;;
      *) echo "SKIPPED (needs root): $name" >> "$OUT/skipped.txt"; return 0 ;;
    esac
  else
    remote="echo $enc | base64 -d | sh"
  fi
  if [ "$binary" = 1 ]; then
    outfile="$OUT/sections/$name.bin"
    ${TIMEOUT_CMD[@]+"${TIMEOUT_CMD[@]}"} "${ADB[@]}" exec-out "$remote 2>/dev/null" > "$outfile" < /dev/null
  else
    outfile="$OUT/sections/$name.txt"
    ${TIMEOUT_CMD[@]+"${TIMEOUT_CMD[@]}"} "${ADB[@]}" shell "$remote 2>&1" 2>&1 < /dev/null | tr -d '\r' > "$outfile"
  fi
  local rc=${PIPESTATUS[0]}
  local size; size=$(wc -c < "$outfile" | tr -d ' ')
  printf '%-28s rc=%-3s bytes=%s\n' "$name" "$rc" "$size" >> "$OUT/section-status.txt"
  [ "$size" -eq 0 ] && [ "$binary" = 1 ] && rm -f "$outfile"
  info "$(printf '%-28s %8s bytes' "$name" "$size")"
}

# ---- parse sections file -------------------------------------------------
name=""; needs_root=0; binary=0; body=""
flush() {
  [ -z "$name" ] && return 0
  if [ "$SKIP_LARGE" -eq 1 ]; then
    case "$name" in dumpsys_package|logcat|devicetree_props) echo "SKIPPED (--skip-large): $name" >> "$OUT/skipped.txt"; return 0 ;; esac
  fi
  run_section "$name" "$needs_root" "$binary" "$body"
}
# The sections file is read on fd 3, and every adb call above takes stdin from
# /dev/null. Without this, "adb shell" swallowed the rest of the sections file
# and the run stopped after the first section (field report 2026-12-20).
exec 3< "$SECTIONS"
while IFS= read -r line <&3 || [ -n "$line" ]; do
  case "$line" in
    '### '*)
      flush
      read -r -a parts <<< "${line#'### '}"
      name=${parts[0]}; needs_root=0; binary=0; body=""
      for flag in "${parts[@]:1}"; do
        case "$flag" in root) needs_root=1 ;; binary) binary=1 ;; esac
      done
      ;;
    '#'*) [ -n "$name" ] && body+="$line"$'\n' ;;
    *) [ -n "$name" ] && body+="$line"$'\n' ;;
  esac
done
exec 3<&-
flush

# ---- decode helpers on host ---------------------------------------------
if [ -s "$OUT/sections/kernel_config.bin" ]; then
  gzip -dc "$OUT/sections/kernel_config.bin" > "$OUT/sections/kernel_config.txt" 2>/dev/null || true
fi
if [ -s "$OUT/sections/kernel_config_root.bin" ] && [ ! -s "$OUT/sections/kernel_config.txt" ]; then
  gzip -dc "$OUT/sections/kernel_config_root.bin" > "$OUT/sections/kernel_config.txt" 2>/dev/null || true
fi
if [ -s "$OUT/sections/fdt.bin" ] && command -v dtc >/dev/null 2>&1; then
  dtc -I dtb -O dts -o "$OUT/sections/fdt.dts" "$OUT/sections/fdt.bin" 2>"$OUT/sections/fdt.dtc.log" || true
fi
cp "$OUT/sections/00_summary.txt" "$OUT/SUMMARY.txt" 2>/dev/null || true

# ---- checksums + archive --------------------------------------------------
( cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum 2>/dev/null > SHA256SUMS \
  || find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS )
tar -C "$OUT_PARENT" -czf "$OUT.tar.gz" "$(basename "$OUT")" || die "archive failed" 1

echo
info "DONE. Results folder : $OUT"
info "      Archive         : $OUT.tar.gz"
info "      Quick summary   : $OUT/SUMMARY.txt"
[ -s "$OUT/skipped.txt" ] && info "      Skipped sections: $(wc -l < "$OUT/skipped.txt" | tr -d ' ') (see skipped.txt)"
info "PRIVACY: the archive contains serial numbers and MAC addresses. Share it privately."
