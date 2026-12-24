#!/usr/bin/env bash
# Simulate the serial console and timeout status without launching an emulator.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
tmp=$(cd "$tmp" && pwd)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/bin"
cd "$tmp"
printf '#!%s\n' "$(command -v bash)" > bin/timeout
cat >> bin/timeout <<'SH'
[[ $1 == -k && $2 == 5 && $3 == 75 && $4 == qemu-system-aarch64 ]] || exit 2
shift 3
exec "$@"
SH
printf '#!%s\n' "$(command -v bash)" > bin/qemu-system-aarch64
cat >> bin/qemu-system-aarch64 <<'SH'
touch launched
[[ " $* " == *' -machine virt,gic-version=3,virtualization=on '* ]] || exit 2
[[ " $* " == *' -nic none -no-reboot '* ]] || exit 2
cat console
exit "$STATUS"
SH
chmod +x bin/*
export PATH="$PWD/bin:$PATH"
touch Image ramdisk
pid='NEXUS_DIAG: PID=1 machine=aarch64 release=6.1.172-nexus-diagnostic'
idle='NEXUS_DIAG: IDLE'
pass='QEMU virt smoke: PASS (emulation only)'

check() {
  local name=$1 expected=$2 status=$3 actual=fail marker=fail fresh=yes
  if [[ -e $name.log || -L $name.log ]]; then fresh=no; fi
  shift 3
  : > console
  if (( $# )); then printf '%s\n' "$@" > console; fi
  rm -f launched
  if STATUS=$status bash "$root/scripts/build/smoke-qemu.sh" Image ramdisk "$name.log" "${profile:-diagnostic}" > result 2>&1; then
    actual=pass
  fi
  if grep -Fxq "$pass" result; then marker=pass; fi
  if [[ $actual != "$expected" || $marker != "$expected" ||
        ( $fresh == yes && ! -e launched ) || ( $fresh == no && -e launched ) ]]; then
    cat result >&2
    echo "$name: expected $expected, got $actual" >&2
    exit 1
  fi
}

check valid pass 124 'booting' "$pid" 'kernel message' "$idle"
profile=fcm8-pl011 check hardened pass 124 "${pid/diagnostic/x88-test}" "$idle"
profile=fcm8-pl011 check hardened-wrong fail 124 "$pid" "$idle"
check default-wrong fail 124 "${pid/diagnostic/x88-test}" "$idle"
check serial pass 124 "$pid"$'\r' "$idle"$'\r'
check reversed fail 124 "$idle" "$pid"
check prefix fail 124 "noise $pid" "$idle"
check suffix fail 124 "$pid" "${idle}x"
check wrong-release fail 124 "${pid/172/173}" "$idle"
check extended-release fail 124 "$pid-dirty" "$idle"
check mixed fail 124 "$pid-dirty" "$pid" "$idle"
check duplicate fail 124 "$pid" "$idle" "$idle"
check silent fail 124
check missing-idle fail 124 "$pid"
check missing-pid fail 124 "$idle"
check panic fail 124 "$pid" "$idle" '[ 1.1] Kernel panic - not syncing'
check oops fail 124 "$pid" 'Oops: fault' "$idle"
check bug fail 124 'BUG: fault' "$pid" "$idle"
check fault fail 124 "$pid" "$idle" 'Internal error: synchronous exception'
check paging fail 124 "$pid" 'Unable to handle kernel paging request' "$idle"
check shutdown fail 0 "$pid" "$idle"
check error fail 1 "$pid" "$idle"
printf '%s\n' "$pid" "$idle" > existing.log
cp existing.log original
check existing fail 124 "$pid" "$idle"
cmp original existing.log
ln -s missing dangling.log
check dangling fail 124 "$pid" "$idle"
[[ ! -e missing ]]
echo 'QEMU smoke wrapper tests: PASS'
