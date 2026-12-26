#!/usr/bin/env bash
# Round-trip our own lab output. QEMU uses its virt DT, never the board DT.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel checkout}")
lab=$(realpath "${2:?diagnostic layout lab directory}")
image=$(realpath "${3:?original diagnostic Image}")
ram=$(realpath "${4:?original initramfs}")
out=${5:?fresh output path}
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
# Only execute the reviewed diagnostic ramdisk. Comparing to a caller-provided
# file alone cannot distinguish an unrelated init from our console probe.
echo "933e627656109b4f7141df1809ffa00dc7ba66ffb35e787362c35403a704363c  $ram" | sha256sum -c -
echo "a9d260978a63bd06a24b6347e7dee8a28ff96639793caea15dff6aa491316308  $kernel/scripts/unpack_bootimg" | sha256sum -c -
mkdir -- "$out"
cd "$out"
python3 -I -B "$root/scripts/build/verify-boot-layout.py" "$lab/layout.img" "$image" "$ram" "$lab/rk-kernel.dtb"
python3 -I -B "$kernel/scripts/unpack_bootimg" --boot_img "$lab/layout.img" --out parts > unpack.log
cmp "$image" parts/kernel
cmp "$ram" parts/ramdisk
cmp "$lab/resource.img" parts/second
cmp "$lab/rk-kernel.dtb" parts/dtb
sha256sum parts/{kernel,ramdisk,second,dtb} > SHA256SUMS
bash "$root/scripts/build/smoke-qemu.sh" parts/kernel parts/ramdisk serial.log
sha256sum -c SHA256SUMS
echo 'PACKED_PAYLOADS_DONE (virt only)'
