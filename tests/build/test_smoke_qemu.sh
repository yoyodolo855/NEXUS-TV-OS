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
early='NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC'
proof='NEXUS_DIAG_PROOF_END'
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

# A complete boot: early marker, the pair, then the proof terminator.
complete=('booting' "$early" "$pid" 'kernel message' "$idle" "$proof")

check valid pass 124 "${complete[@]}"
# The init mirrors the pair into /dev/kmsg, so each line can appear twice.
# kmsg mirror: the whole block can repeat a second time.
check mirrored pass 124 "${complete[@]}" "${complete[@]}"
check mirrored-interleaved pass 124 'booting' "$early" "$pid" "$idle" "$proof" \
  "$early" "$pid" 'kernel message' "$idle" "$proof"
check prefix-in-kmsg pass 124 'booting' '[    1.0] NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC' \
  '[    1.1] NEXUS_DIAG: PID=1 machine=aarch64 release=6.1.172-nexus-diagnostic' \
  '[    1.2] NEXUS_DIAG: IDLE' '[    1.3] NEXUS_DIAG_PROOF_END'
profile=fcm8-pl011 check hardened pass 124 'booting' "$early" "${pid/diagnostic/x88-test}" "$idle" "$proof"
profile=fcm8-pl011 check hardened-wrong fail 124 'booting' "$early" "$pid" "$idle" "$proof"
check default-wrong fail 124 'booting' "$early" "${pid/diagnostic/x88-test}" "$idle" "$proof"
check serial pass 124 'booting' "$early" "$pid"$'\r' "$idle"$'\r' "$proof"$'\r'
check reversed fail 124 'booting' "$early" "$idle" "$pid" "$proof"
check prefix fail 124 'booting' "$early" "noise $pid" "$idle" "$proof"
check suffix fail 124 'booting' "$early" "$pid" "${idle}x" "$proof"
check wrong-release fail 124 'booting' "$early" "${pid/172/173}" "$idle" "$proof"
check extended-release fail 124 'booting' "$early" "$pid-dirty" "$idle" "$proof"
check mixed fail 124 'booting' "$early" "$pid-dirty" "$pid" "$idle" "$proof"
check duplicate fail 124 'booting' "$early" "$pid" "$pid" "$pid" "$idle" "$proof"
check missing-early fail 124 "$pid" "$idle" "$proof"
check missing-proof fail 124 'booting' "$early" "$pid" "$idle"
check silent fail 124
check missing-idle fail 124 'booting' "$early" "$pid" "$proof"
check missing-pid fail 124 'booting' "$early" "$idle" "$proof"
# The init panics by design after a bounded idle. That panic is acceptable only
# when NEXUS_DIAG_TRIGGERING_PANIC was announced first; without it, fatal.
check designed-panic pass 124 'booting' "$early" "$pid" "$idle" "$proof" \
  '[ 63.4] NEXUS_DIAG_TRIGGERING_PANIC' \
  '[ 63.4] Kernel panic - not syncing: Attempted to kill init! exitcode=0x0000000b'
check panic-without-trigger fail 124 'booting' "$early" "$pid" "$idle" "$proof" \
  '[ 63.4] Kernel panic - not syncing: Attempted to kill init!'
check trigger-then-oops fail 124 'booting' "$early" "$pid" "$idle" "$proof" \
  '[ 1.1] NEXUS_DIAG_TRIGGERING_PANIC' '[ 1.2] Oops: fault'
check oops fail 124 'booting' "$early" "$pid" 'Oops: fault' "$idle" "$proof"
check bug fail 124 'BUG: fault' 'booting' "$early" "$pid" "$idle" "$proof"
check fault fail 124 'booting' "$early" "$pid" "$idle" "$proof" 'Internal error: synchronous exception'
check paging fail 124 'booting' "$early" "$pid" 'Unable to handle kernel paging request' "$idle" "$proof"
check shutdown fail 0 'booting' "$early" "$pid" "$idle" "$proof"
check error fail 1 'booting' "$early" "$pid" "$idle" "$proof"
printf '%s\n' "$early" "$pid" "$idle" "$proof" > existing.log
cp existing.log original
check existing fail 124 "$early" "$pid" "$idle" "$proof"
cmp original existing.log
ln -s missing dangling.log
check dangling fail 124 "$early" "$pid" "$idle" "$proof"
[[ ! -e missing ]]
echo 'QEMU smoke wrapper tests: PASS'
