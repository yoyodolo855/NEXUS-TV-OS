#!/usr/bin/env bash
# NEXUS TV OS: frame-pacing snapshot (READ-ONLY).
# Runs on the host PC. Reads SurfaceFlinger counters twice, N seconds apart,
# and prints the missed-frame rate. Changes nothing on the TV box and writes
# no files: output goes to the terminal only.
#
# Usage: frame-pacing-snapshot.sh [seconds=60] [adb-serial]
set -euo pipefail
export LC_ALL=C
SECS=${1-60}
if [[ ! $SECS =~ ^[0-9]+$ || $SECS =~ ^0+$ ]]; then
  echo 'seconds must be a positive whole number' >&2
  exit 2
fi
ADB=(adb)
[ -n "${2:-}" ] && ADB=(adb -s "$2")

read_counters() {
  "${ADB[@]}" shell dumpsys SurfaceFlinger | awk '
    { sub(/\r$/, "") }
    $1 ~ /^(Total|HWC|GPU)$/ && $2 == "missed" && $3 == "frame" && $4 == "count:" {
      # Reject values outside the exact integer range of double-precision awk.
      if (NF != 5 || $5 !~ /^[0-9]+$/ || ($1 in value) || 9007199254740991 < $5) bad=1
      value[$1]=$5
    }
    END {
      if (bad || !("Total" in value && "HWC" in value && "GPU" in value)) exit 1
      print value["Total"], value["HWC"], value["GPU"]
    }' || { echo 'Failed to read SurfaceFlinger: missing or invalid counters or adb error' >&2; return 1; }
}

echo "== context"
"${ADB[@]}" shell uptime
# Drain the entire dump so truncating optional context cannot cause SIGPIPE.
"${ADB[@]}" shell dumpsys SurfaceFlinger | awk '
  tolower($0) ~ /refresh-rate|activemode|usesclientcomposition/ && n++ < 10'
"${ADB[@]}" shell 'cat /sys/class/thermal/thermal_zone*/temp' | tr '\n' ' '; echo " (thermal, milli-degC)"

first=$(read_counters)
read -r t1 h1 g1 <<< "$first"
echo "== counters at start: total=$t1 hwc=$h1 gpu=$g1 ; waiting ${SECS}s (keep the screen idle)"
sleep "$SECS"
last=$(read_counters)
read -r t2 h2 g2 <<< "$last"
echo "== counters at end:   total=$t2 hwc=$h2 gpu=$g2"
if (( 10#$t2 < 10#$t1 || 10#$h2 < 10#$h1 || 10#$g2 < 10#$g1 )); then
  echo 'SurfaceFlinger counter decreased (reset or wrap); discard this interval' >&2
  exit 1
fi
awk -v seconds="$SECS" '
  { printf "== missed per minute: total=%.3f hwc=%.3f gpu=%.3f\n",
      ($4-$1)*60/seconds, ($5-$2)*60/seconds, ($6-$3)*60/seconds }
' <<< "$first $last"
