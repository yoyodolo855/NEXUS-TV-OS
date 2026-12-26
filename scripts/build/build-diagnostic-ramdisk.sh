#!/usr/bin/env bash
# Build an ARM64 initramfs containing only the diagnostic init and console.
#
# Opt-in: NEXUS_RAMDISK_KEXEC=1 also compiles the standalone /kexec-load
# helper (device/nexus/rk3566_x88pro/diagnostic/kexec-load.c) into the ramdisk.
# It is a validated argument parser + segment planner (dry-run only); it is NOT
# a working second-stage boot loader. The default build is unchanged so the
# recorded reproducibility hashes are preserved.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel source}")
out=${2:?new directory}
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
mkdir -- "$out"
cd "$out"
echo "8302922468824b8bfdf0402b36bcabfec75801f0ea9c6b19d5eadf18c3558e9c  $kernel/usr/gen_init_cpio.c" | sha256sum -c -
cc -O2 -o gen_init_cpio "$kernel/usr/gen_init_cpio.c"
aarch64-linux-gnu-gcc -Os -Wall -Wextra -Werror -static-pie -s -fstack-protector-strong \
  -D_FORTIFY_SOURCE=2 -Wl,-z,now,-z,relro,-z,noexecstack \
  -o init "$root/device/nexus/rk3566_x88pro/diagnostic/init.c"
export LC_ALL=C
aarch64-linux-gnu-readelf -h init > elf-header.txt
grep 'Machine:.*AArch64' elf-header.txt
grep 'Type:.*DYN ' elf-header.txt
aarch64-linux-gnu-readelf -lW init > program-headers.txt
awk '
  $1 == "INTERP" { bad = 1 }
  $1 == "GNU_RELRO" { relro++ }
  $1 == "GNU_STACK" { stack++; if ($7 != "RW" || NF != 8) bad = 1 }
  $1 == "LOAD" {
    if ($7 == "R" && $8 == "E" && NF == 9) code++
    else if ($7 == "RW" && NF == 8) data++
    else if ($7 != "R" || NF != 8) bad = 1
  }
  END { exit (bad || !code || !data || stack != 1 || relro != 1) }
' program-headers.txt || { echo 'Unexpected init segment permissions or loader' >&2; exit 1; }
touch -d @0 init
{
  cat <<'EOF'
dir /dev 0755 0 0
nod /dev/console 0600 0 0 c 5 1
nod /dev/kmsg 0600 0 0 c 1 11
dir /proc 0555 0 0
dir /sys 0555 0 0
file /init init 0755 0 0
EOF
  # Opt-in extra: the dry-run kexec_load planner. Keeps the default list byte
  # identical so the recorded init/ramdisk hashes are unchanged.
  if [ "${NEXUS_RAMDISK_KEXEC:-0}" = 1 ]; then
    aarch64-linux-gnu-gcc -Os -Wall -Wextra -Werror -static-pie -s \
      -fstack-protector-strong -D_FORTIFY_SOURCE=2 \
      -Wl,-z,now,-z,relro,-z,noexecstack \
      -o kexec-load "$root/device/nexus/rk3566_x88pro/diagnostic/kexec-load.c"
    aarch64-linux-gnu-readelf -h kexec-load | grep 'Machine:.*AArch64' >&2
    aarch64-linux-gnu-readelf -h kexec-load | grep 'Type:.*DYN ' >&2
    touch -d @0 kexec-load
    echo 'file /kexec-load kexec-load 0755 0 0'
  fi
} > list
./gen_init_cpio -t 0 list | gzip -n -9 > ramdisk.cpio.gz
gzip -dc ramdisk.cpio.gz | cpio -it --quiet > contents
if [ "${NEXUS_RAMDISK_KEXEC:-0}" = 1 ]; then
  expected=$(printf 'dev\ndev/console\ndev/kmsg\nproc\nsys\ninit\nkexec-load\n')
else
  expected=$(printf 'dev\ndev/console\ndev/kmsg\nproc\nsys\ninit\n')
fi
diff -u <(printf '%s\n' "$expected") contents
sha256sum init ramdisk.cpio.gz
if [ "${NEXUS_RAMDISK_KEXEC:-0}" = 1 ]; then sha256sum kexec-load; fi
echo RAMDISK_DONE
