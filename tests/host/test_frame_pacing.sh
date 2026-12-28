#!/usr/bin/env bash
# Host-only fixtures: never contact a device or wait for a real sample interval.
set -eu
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
export FIXTURE="$TMP"
printf '#!%s\n' "$(command -v bash)" > "$TMP/adb"
cat >> "$TMP/adb" <<'EOF'
set -eu
[[ $1 == -s && $2 == FAKE ]] || exit 9
shift 2
case "$*" in
  'shell uptime') echo uptime; stage=uptime ;;
  'shell cat /sys/class/thermal/thermal_zone*/temp') echo 42000; stage=thermal ;;
  'shell dumpsys SurfaceFlinger')
    if [[ ! -f $FIXTURE/context ]]; then
      stage=context
      : > "$FIXTURE/context"
    elif [[ -f $FIXTURE/waited ]]; then
      stage=end
    else
      stage=start
    fi
    cat "$FIXTURE/$stage" ;;
  *) exit 9 ;;
esac
if [[ $stage == "$FAIL_AT" ]]; then exit 7; fi
EOF
printf '#!%s\n' "$(command -v bash)" > "$TMP/sleep"
cat >> "$TMP/sleep" <<'EOF'
echo "$1" > "$FIXTURE/waited"
EOF
chmod +x "$TMP/adb" "$TMP/sleep"
export PATH="$TMP:$PATH"

sample() {
  printf '  Total missed frame count: %s\r\nHWC missed frame count: %s\r\nGPU missed frame count: %s\r\n' "$1" "$2" "$3"
}
fail() { echo "FAIL: $*"; cat "$TMP/log"; exit 1; }
check() {
  rm -f "$TMP/waited" "$TMP/context"
  rc=0
  FAIL_AT=${3:-} bash "$ROOT/scripts/diagnostics/frame-pacing-snapshot.sh" "$1" FAKE < /dev/null > "$TMP/log" 2>&1 || rc=$?
  if [[ $2 == reject ]]; then
    [[ $rc != 0 ]] || fail "accepted $1 seconds, failure stage ${3:-none}"
    if grep -q 'missed per minute' "$TMP/log"; then fail 'printed invalid rate'; fi
  else
    [[ $rc == 0 && $(cat "$TMP/waited") == "$1" ]] || fail 'valid interval'
    grep -Fxq "== missed per minute: $2" "$TMP/log" || fail 'wrong rate'
  fi
}

sample 10 8 3 > "$TMP/start"
sample 13 9 5 > "$TMP/end"
check 120 'total=1.500 hwc=0.500 gpu=1.000'
for seconds in 0 00 -1 1.5 ''; do check "$seconds" reject; done
for stage in uptime context thermal start end; do check 60 reject "$stage"; done
for counters in '9 9 5' '13 7 5' '13 9 2' '13 bad 5' '13 9 -1' '1.2 9 5'; do
  read -r t h g <<< "$counters"
  sample "$t" "$h" "$g" > "$TMP/end"
  check 60 reject
done
sample 13 9 5 | grep -v GPU > "$TMP/end"
check 60 reject
sample 13 9 9007199254740992 > "$TMP/end"
check 60 reject
sample 0 0 0 > "$TMP/end"
sample 0 0 0 > "$TMP/start"
check 08 'total=0.000 hwc=0.000 gpu=0.000'
printf 'GPU missed frame count: 0\n' >> "$TMP/start"
check 60 reject
: > "$TMP/start"
check 60 reject
echo 'PASS: frame-pacing snapshots and invalid samples'
