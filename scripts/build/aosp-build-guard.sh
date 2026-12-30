#!/usr/bin/env bash
# Run a long AOSP build while guaranteeing the filesystem keeps a floor of free space.
# Host-only; never touches a device.
#
# Why this exists: on 2026-12-29 a `repo sync` left running unattended filled the
# shared filesystem to 100% and the kernel logged 23 "no space left" events. The rule
# "stop below N GB" was already written down; what failed was enforcing it by watching
# a terminal on a machine too loaded to answer. The guard has to live in the same
# process tree as the thing it constrains.
#
# Usage: aosp-build-guard.sh AOSP_DIR FLOOR_GB [LOG]
# Exit: 0 build finished, 2 usage/dir problem, 3 stopped by the disk floor,
#       4 build failed for another reason.
set -euo pipefail

dir=${1:?AOSP_DIR is required}
floor_gb=${2:?FLOOR_GB is required}
log=${3:-$(dirname "$(cd "$dir" && pwd)")/aosp-build-guard.log}

[[ -f $dir/build/envsetup.sh ]] || { echo "not an AOSP tree: $dir" >&2; exit 2; }
[[ $floor_gb =~ ^[0-9]+$ ]] || { echo "FLOOR_GB must be an integer" >&2; exit 2; }

free_gb() { df -BG --output=avail "$dir" | tail -1 | tr -dc '0-9'; }

start_free=$(free_gb)
echo "$(date -u +%FT%TZ) start: ${start_free}G free, floor ${floor_gb}G" | tee -a "$log"
if (( start_free < floor_gb )); then
  echo "already below the floor; refusing to start" >&2
  exit 3
fi

# Kill the build, not the machine. `m` runs ninja, which spawns soong_ui and the
# compilers; killing ninja and the build's own session is enough.
stop_build() {
  pkill -f 'ninja' 2>/dev/null || true
  pkill -f 'soong_ui.bash' 2>/dev/null || true
  pkill -f 'soong_build' 2>/dev/null || true
}

watchdog() {
  while :; do
    sleep 20
    now=$(free_gb)
    if (( now < floor_gb )); then
      echo "$(date -u +%FT%TZ) FLOOR HIT: ${now}G free < ${floor_gb}G — stopping the build" | tee -a "$log" >&2
      stop_build
      return 0
    fi
  done
}
watchdog &
wd=$!
trap 'kill "$wd" 2>/dev/null || true' EXIT

rc=0
( cd "$dir" && bash -lc '
    source build/envsetup.sh >/dev/null 2>&1
    lunch aosp_arm64-trunk_staging-userdebug >/dev/null 2>&1
    m -j4
  ' ) >>"$log" 2>&1 || rc=$?
kill "$wd" 2>/dev/null || true

end_free=$(free_gb)
echo "$(date -u +%FT%TZ) end: ${end_free}G free, build rc=${rc}" | tee -a "$log"

if (( end_free < floor_gb )); then
  echo "stopped by the disk floor; the build is incomplete" >&2
  exit 3
fi
(( rc != 0 )) && { echo "build failed (rc=$rc); see $log" >&2; exit 4; }
exit 0
