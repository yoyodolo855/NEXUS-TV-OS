#!/usr/bin/env bash
# Build an ARM64 initramfs containing only the diagnostic init and console.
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
aarch64-linux-gnu-readelf -h init | grep 'Machine:.*AArch64'
aarch64-linux-gnu-readelf -l init > program-headers.txt
if grep -q INTERP program-headers.txt; then echo 'Unexpected dynamic loader' >&2; exit 1; fi
touch -d @0 init
cat > list <<'EOF'
dir /dev 0755 0 0
nod /dev/console 0600 0 0 c 5 1
file /init init 0755 0 0
EOF
./gen_init_cpio -t 0 list | gzip -n -9 > ramdisk.cpio.gz
gzip -dc ramdisk.cpio.gz | cpio -it --quiet > contents
diff -u <(printf 'dev\ndev/console\ninit\n') contents
sha256sum init ramdisk.cpio.gz
echo RAMDISK_DONE
