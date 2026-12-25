#!/usr/bin/env bash
# Host-only packing test. No flashable release, device commands or stock data.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel checkout}")
image=$(realpath "${2:?ARM64 Image}")
ram=$(realpath "${3:?diagnostic ramdisk}")
out=${4:?new directory}
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
mkdir -- "$out"
cd "$out"
echo "ffc5c236f742b6f22a27e6c522f8d6571f5dd4f02d95f3ed4fffabb86b29afac  $kernel/scripts/mkbootimg" | sha256sum -c -
echo "a44445f675d446809a5ac582056080d5bf1c1f52c1a3a9b7739a759c3c7a19cc  $kernel/scripts/resource_tool.c" | sha256sum -c -
bash "$root/scripts/build/build-nexus-dtb.sh" "$kernel" dt >dt.log 2>&1
case ${5:-original} in
  original) src=dt/rk3566-nexus-x88pro.dtb ;;
  uart2) src=console.dtb
    bash "$root/scripts/build/diagnostic-console.sh" dt/rk3566-nexus-x88pro.dtb "$src" ;;
  *) echo 'Expected original or uart2 console profile' >&2; exit 2 ;;
esac
# Optional relocated placement (profile ${6:-default|relocated}). The live
# main bank 0x09400000-0xefffffff has only small reservations, and these
# addresses are 2 MiB aligned below every one of them. Host model only.
placement=${6:-default}
case $placement in
  default) addresses=() ;;
  relocated) addresses=(--base 0x14000000 --kernel_offset 0 --ramdisk_offset 0x06000000
                        --second_offset 0x07000000 --tags_offset 0 --dtb_offset 0x08000000) ;;
  *) echo 'Expected default or relocated placement' >&2; exit 2 ;;
esac
bash "$root/scripts/build/lab-isolation.sh" apply "$src" rk-kernel.dtb
# fdtput can leave nonzero alignment padding after changing a string's length.
# Re-serialize the lab copy and require unchanged decoded content and stable bytes.
dtc -q -I dtb -O dts -o edited.dts rk-kernel.dtb
dtc -q -I dtb -O dtb -o normalized.dtb rk-kernel.dtb
dtc -q -I dtb -O dts normalized.dtb | cmp edited.dts -
dtc -q -I dtb -O dtb normalized.dtb | cmp normalized.dtb -
mv normalized.dtb rk-kernel.dtb
cc -O2 "$kernel/scripts/resource_tool.c" -o resource_tool
./resource_tool --pack --image=resource.img rk-kernel.dtb
python3 -I -B "$kernel/scripts/mkbootimg" --kernel "$image" --ramdisk "$ram" \
  --second resource.img --dtb rk-kernel.dtb --board NEXUS-LAB --cmdline rdinit=/init \
  --header_version 2 --pagesize 2048 "${addresses[@]}" --output layout.img
python3 -I -B "$root/scripts/build/verify-boot-layout.py" layout.img "$image" "$ram" rk-kernel.dtb
# Both embedded copies just matched this normalized tree byte for byte.
bash "$root/scripts/build/lab-isolation.sh" check rk-kernel.dtb
sha256sum layout.img resource.img rk-kernel.dtb "$image" "$ram" > SHA256SUMS
sha256sum -c SHA256SUMS
echo LAYOUT_ONLY_DONE
