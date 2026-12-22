#!/usr/bin/env bash
# NEXUS TV OS: frame-pacing snapshot (READ-ONLY).
# Runs on the host PC. Reads SurfaceFlinger counters twice, N seconds apart,
# and prints the missed-frame rate. Changes nothing on the TV box and writes
# no files: output goes to the terminal only.
#
# Usage: frame-pacing-snapshot.sh [seconds=60] [adb-serial]
set -eu
SECS=${1:-60}
case "$SECS" in ''|*[!0-9]*) echo "seconds must be a whole number" >&2; exit 2 ;; esac
ADB=(adb)
[ -n "${2:-}" ] && ADB=(adb -s "$2")

read_counters() {
  "${ADB[@]}" shell dumpsys SurfaceFlinger 2>/dev/null | awk '
    /Total missed frame count:/ {t=$NF}
    /HWC missed frame count:/   {h=$NF}
    /GPU missed frame count:/   {g=$NF}
    END {printf "%s %s %s\n", t+0, h+0, g+0}'
}

echo "== context"
"${ADB[@]}" shell uptime
"${ADB[@]}" shell dumpsys SurfaceFlinger 2>/dev/null | grep -iE 'refresh-rate|activeMode|usesClientComposition' | head -10
"${ADB[@]}" shell 'cat /sys/class/thermal/thermal_zone*/temp' 2>/dev/null | tr '\n' ' '; echo " (thermal, milli-degC)"

read -r t1 h1 g1 < <(read_counters)
echo "== counters at start: total=$t1 hwc=$h1 gpu=$g1 ; waiting ${SECS}s (keep the screen idle)"
sleep "$SECS"
read -r t2 h2 g2 < <(read_counters)
echo "== counters at end:   total=$t2 hwc=$h2 gpu=$g2"
echo "== missed per minute: total=$(( (t2-t1)*60/SECS )) hwc=$(( (h2-h1)*60/SECS )) gpu=$(( (g2-g1)*60/SECS ))"
