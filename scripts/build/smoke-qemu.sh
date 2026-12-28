#!/usr/bin/env bash
# Boot on QEMU virt only. No block devices, user networking, firmware or board DTB.
set -euo pipefail
kernel=${1:?ARM64 diagnostic Image}
ramdisk=${2:?diagnostic ramdisk.cpio.gz}
log=${3:?new console log}
case ${4:-diagnostic} in
  diagnostic) release=6.1.172-nexus-diagnostic ;;
  fcm8-pl011) release=6.1.172-nexus-x88-test ;;
  *) exit 2 ;;
esac
if [[ -e $log || -L $log ]]; then
  echo "Refusing existing console log: $log" >&2
  exit 1
fi
set -C
rc=0
# Expose EL2 so virt uses SMC for PSCI. The BSP issues SMC during DRM init.
timeout -k 5 75 qemu-system-aarch64 -no-user-config -nodefaults -machine virt,gic-version=3,virtualization=on \
  -cpu cortex-a55 -smp 2 -m 1024 -display none -monitor none -serial stdio \
  -nic none -no-reboot -kernel "$kernel" -initrd "$ramdisk" \
  -append 'console=ttyAMA0 earlycon=pl011,0x9000000 rdinit=/init panic=0' \
  </dev/null > "$log" 2>&1 || rc=$?
# PID 1 deliberately idles. Require one complete boot and scan past IDLE
# for late crashes. The init writes the two NEXUS_DIAG lines to fd 1 and also
# mirrors them into /dev/kmsg, so each may appear twice (console + printk).
# Accept one or two ordered copies, then require the completion markers.
if [[ $rc != 124 ]] || ! LC_ALL=C awk -v release="$release" '
  BEGIN {
    marker[1] = "NEXUS_DIAG: PID=1 machine=aarch64 release=" release
    marker[2] = "NEXUS_DIAG: IDLE"
    seq = 0
    pid = 0
    idle = 0
    outcome = 0
  }
  # The diagnostic init panics by design after a bounded idle so a failed boot
  # returns to the normal path with its pstore record. That panic is expected
  # only when NEXUS_DIAG_TRIGGERING_PANIC was announced first; any other panic,
  # and any oops or BUG, stays fatal.
  /NEXUS_DIAG_TRIGGERING_PANIC/ { triggered = 1 }
  /Kernel panic|Oops:|BUG:|Internal error:|Unable to handle kernel/ {
    if ($0 ~ /Kernel panic/ && triggered) designed = 1
    else bad = 1
  }
  /NEXUS_DIAG:/ {
    sub(/\r$/, "")
    sub(/^.*\] NEXUS_DIAG:/, "NEXUS_DIAG:")
    sub(/^<[0-9]>NEXUS_DIAG:/, "NEXUS_DIAG:")
    # The PID line must come first; IDLE must follow it. The kmsg mirror may
    # repeat the pair, so lines may duplicate but may not go backwards:
    # IDLE before PID, or a PID line after a fresh IDLE, is an error.
    if (index($0, marker[1]) == 1) {
      if (index(marker[1], $0) != 1) outcome = 2
      pid++
      if (seq < 2) seq = 1
      next
    }
    if ($0 == marker[2]) {
      idle++
      if (seq < 1) outcome = 2
      seq = 2
      next
    }
    outcome = 2
  }
  /NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC/ { early++ }
  /NEXUS_DIAG_PROOF_END/ { proof = 1 }
  END {
    if (bad || outcome == 2 || pid < 1 || pid > 2 || idle < 1 || idle > 2 || !early || !proof || seq != 2) exit 1
    print marker[1]
    print marker[2]
  }
' < "$log"; then
  tail -n 15 < "$log" >&2
  exit 1
fi
echo 'QEMU virt smoke: PASS (emulation only)'
