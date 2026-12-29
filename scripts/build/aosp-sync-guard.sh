#!/usr/bin/env bash
# Run a long AOSP sync while guaranteeing the filesystem keeps a floor of free
# space. Host-only; it never touches a device.
#
# Why this exists: on 2026-12-29 a plain `repo sync | nohup` was left running on a
# shared machine, filled the filesystem to 100%, and the kernel logged 23
# "no space left" events. A rule that says "stop below 60 GB" is worthless if it
# is enforced by someone watching a terminal — the machine was so loaded that the
# watch commands themselves timed out. The rule has to run in the same process
# tree as the thing it constrains.
#
# Usage: aosp-sync-guard.sh AOSP_DIR FLOOR_GB [LOG]
#   AOSP_DIR  directory that already has `repo init` done
#   FLOOR_GB  abort when the filesystem holding AOSP_DIR has less than this many
#             GiB available
#   LOG       log path (default: AOSP_DIR/../aosp-sync-guard.log)
#
# Exit: 0 sync finished, 2 usage/dir problem, 3 stopped by the disk floor,
#       4 sync failed for another reason.
set -euo pipefail

dir=${1:?AOSP_DIR is required}
floor_gb=${2:?FLOOR_GB is required}
log=${3:-$(dirname "$(cd "$dir" && pwd)")/aosp-sync-guard.log}

[[ -d $dir/.repo ]] || { echo "not a repo checkout: $dir" >&2; exit 2; }
[[ $floor_gb =~ ^[0-9]+$ ]] || { echo "FLOOR_GB must be an integer" >&2; exit 2; }
repo_bin=${REPO_BIN:-$HOME/bin/repo}
[[ -x $repo_bin ]] || { echo "repo launcher not found: $repo_bin" >&2; exit 2; }

# The filesystem to guard is the one that holds the checkout, which is not
# necessarily "/"; ask df about the directory itself.
free_gb() { df -BG --output=avail "$dir" | tail -1 | tr -dc '0-9'; }

start_free=$(free_gb)
echo "$(date -u +%FT%TZ) start: ${start_free}G free, floor ${floor_gb}G" | tee -a "$log"
if (( start_free < floor_gb )); then
  echo "already below the floor; refusing to start" >&2
  exit 3
fi

# Watchdog: a separate loop that kills the sync if the floor is crossed. It is
# killed as soon as the sync ends, so it cannot linger.
watchdog() {
  while :; do
    sleep 20
    now=$(free_gb)
    if (( now < floor_gb )); then
      echo "$(date -u +%FT%TZ) FLOOR HIT: ${now}G free < ${floor_gb}G — stopping" | tee -a "$log" >&2
      pkill -f 'repo sync' 2>/dev/null || true
      return 0
    fi
  done
}
watchdog &
wd=$!
trap 'kill "$wd" 2>/dev/null || true' EXIT

rc=0
(cd "$dir" && "$repo_bin" sync -c -j4 --no-tags --optimized-fetch) >>"$log" 2>&1 || rc=$?
kill "$wd" 2>/dev/null || true

end_free=$(free_gb)
echo "$(date -u +%FT%TZ) end: ${end_free}G free, sync rc=${rc}" | tee -a "$log"

if (( end_free < floor_gb )); then
  echo "stopped by the disk floor; the checkout is incomplete" >&2
  exit 3
fi
if (( rc != 0 )); then
  echo "sync failed (rc=$rc); see $log" >&2
  exit 4
fi
exit 0
