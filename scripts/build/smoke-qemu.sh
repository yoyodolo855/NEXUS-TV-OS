#!/usr/bin/env bash
# Boot on QEMU virt only. No block devices, user networking, firmware or board DTB.
set -euo pipefail
kernel=${1:?ARM64 diagnostic Image}
ramdisk=${2:?diagnostic ramdisk.cpio.gz}
log=${3:?new console log}
set -C
rc=0
timeout -k 5 75 qemu-system-aarch64 -no-user-config -nodefaults -machine virt,gic-version=3 \
  -cpu cortex-a55 -smp 2 -m 1024 -display none -monitor none -serial stdio \
  -nic none -no-reboot -kernel "$kernel" -initrd "$ramdisk" \
  -append 'console=ttyAMA0 earlycon=pl011,0x9000000 rdinit=/init panic=-1' \
  </dev/null > "$log" 2>&1 || rc=$?
# PID 1 deliberately idles. Reject a crash, early shutdown, or silent timeout.
if [[ $rc != 124 ]] || grep -Eq 'Kernel panic|Oops:|BUG:' "$log"; then
  tail -15 "$log" >&2
  exit 1
fi
grep -F 'NEXUS_DIAG: PID=1 machine=aarch64 release=6.1.172-nexus-diagnostic' "$log"
grep -F 'NEXUS_DIAG: IDLE' "$log"
echo 'QEMU virt smoke: PASS (emulation only)'
