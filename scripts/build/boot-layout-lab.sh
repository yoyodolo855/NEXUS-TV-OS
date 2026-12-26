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
# Optional placement (profile ${6:-default|relocated|loader}). Host model only.
#
# relocated: the live main bank 0x09400000-0xefffffff has only small
# reservations, and these addresses are 2 MiB aligned below every one of them.
#
# loader: the declared fields are set to the destinations this board's normal
# boot path uses (docs/recovery/UBOOT_LOAD_PATH_AUDIT.md, "boot_android
# disassembly"), so an artifact does not declare addresses the loader ignores.
# The stored loader applies none of these fields: it takes the kernel from
# round_down(kernel_addr_r=0x00a80000, 2 MiB) = 0x00a00000, the ramdisk from
# ramdisk_addr_r=0x0a200000, the DTB from fdt_addr_r=0x0a100000, and allocates
# `second` with malloc. The header therefore repeats the real destinations.
#
# mkbootimg cannot express every field set with one base and plain offsets, and
# the formulation below is the closest one that verifies. From the pinned
# scripts/mkbootimg write_header and argparse:
#   * every argument goes through int(x, 0), so a value without 0x is decimal;
#   * kernel_addr, tags_addr and dtb_addr are base + that component's offset;
#   * ramdisk_addr is base + ramdisk_offset;
#   * second_addr is base + second_offset + ramdisk_offset, i.e. it accumulates
#     the ramdisk address (-b/-r style), so a second address beyond the ramdisk
#     costs the distance from the ramdisk, not from the base;
#   * all but dtb_addr are packed with pack('I'), which truncates to 32 bits,
#     and truncation applies to the summed value, not to the argument.
#
# Derivation rejected on test: base 0x09800000 puts the kernel (needs
# 0x09400000 above the base) out of reach, and second accumulates the ramdisk
# offset. Kernel 0x00a00000 is below every ramdisk-capable base, so the kernel
# must be reached with a base of 0x00a00000 and offset 0; the ramdisk then needs
# offset 0x09800000. second 0x09f00000 or 0x0a800000 is then unreachable: the
# second offset is added on top of the ramdisk address (0x0a200000), so those
# values would need negative offsets. The one field that must give way is
# `second`: it keeps the mkbootimg default, printed as 0x01900000 below, which
# the loader discards in favour of a malloc buffer.
placement=${6:-default}
case $placement in
  default) addresses=() ;;
  relocated) addresses=(--base 0x14000000 --kernel_offset 0 --ramdisk_offset 0x06000000
                        --second_offset 0x07000000 --tags_offset 0 --dtb_offset 0x08000000) ;;
  loader)
    # base 0x00a00000 (round_down(kernel_addr_r, 2 MiB)); dtb_offset 0x0f700000
    # sums to 0x10100000 and truncates, so dtb 0x0a100000 is not reachable from
    # this base either: 0x0a100000 - 0x00a00000 = 0x09700000, and that is the
    # offset used below. Re-verified with unpack_bootimg after packing.
    #   kernel  = 0x00a00000 + 0x00000000 = 0x00a00000
    #   ramdisk = 0x00a00000 + 0x09800000 = 0x0a200000  (ramdisk_addr_r)
    #   dtb     = 0x00a00000 + 0x09700000 = 0x0a100000  (fdt_addr_r)
    #   tags    = 0x00a00000 + 0x00000100 = 0x00a00100
    # second  = mkbootimg default 0x01900000 (loader uses malloc)
    addresses=(--base 0x00a00000 --kernel_offset 0 --ramdisk_offset 0x09800000
               --tags_offset 0x00000100 --dtb_offset 0x09700000) ;;
  *) echo 'Expected default, relocated or loader placement' >&2; exit 2 ;;
esac
bash "$root/scripts/build/lab-isolation.sh" apply "$src" rk-kernel.dtb
# fdtput can leave nonzero alignment padding after changing a string's length.
# Re-serialize the lab copy and require unchanged decoded content and stable bytes.
dtc -q -I dtb -O dts -o edited.dts rk-kernel.dtb
dtc -q -I dtb -O dtb -o normalized.dtb rk-kernel.dtb
dtc -q -I dtb -O dts normalized.dtb | cmp edited.dts -
dtc -q -I dtb -O dtb normalized.dtb | cmp normalized.dtb -
mv normalized.dtb rk-kernel.dtb
# Tree marker: make the two embedded copies distinguishable without changing
# what the kernel does with either.  Each copy gets
# /reserved-memory/nexus-ramboot-marker with a 20-byte reg (five cells: the
# pointer base, 0x1c, an offset, and 0) and nexus,present holding a tag.  The
# first copy keeps 0x1c bytes carved; the second copy's offset puts the end of
# its reg in the padding dtc emits after it — (second_offset - first_offset)
# bytes, exactly one 4-byte FDT cell per probe address.  The probe addresses are
# the raw DTB destinations the loader itself fills from fdt_addr_r and the
# malloc'd `second` buffer, plus their base+size, so the firmware writes 0 bytes
# onto exactly the pre-reserved selected subtree and no copy changes.  A stock
# DTB stops this block at the "stale marker" error, because stock has no tree
# to leave alone.  No kernel code reads a reserved-memory node without a reg
# driver, so both nodes are inert: a `reg`-less child without `size` is skipped
# by fdt_scan_reserved_mem(), and no device references it.
prop_token() { fdtget -t s "$1" "$2" "$3" | { read -r v; printf '%s' "$v"; }; }
mark_tag() {
  local node=/reserved-memory/nexus-ramboot-marker
  set -- "$1" "$2" "$3" "$4"
  fdtput -c "$1" "$node"
  fdtput -t s "$1" "$node" nexus,present "$4"
  fdtput -t s "$1" "$node" status disabled
  fdtput -t x "$1" "$node" reg 0 "$3"
  [[ $(prop_token "$1" "$node" nexus,present) == "$4" ]] || {
    echo "Tree marker: cannot write $4" >&2; exit 1; }
  [[ $(fdtget -t x "$1" "$node" reg) == "0 $3" ]] || {
    echo "Tree marker: reg of $4 did not read back" >&2; exit 1; }
}
mark_offset=1c
mark_tag rk-kernel.dtb "$placement" "${mark_offset}00000000 0000a000 00000000 00000000" first
# Only a DTS that still has the lab tree here can be marked.
fdtget -t s rk-kernel.dtb /reserved-memory/nexus-ramboot-marker nexus,present >/dev/null 2>&1 || {
  echo 'Tree marker: stale rk-kernel.dtb, rebuild the lab tree first' >&2; exit 1; }
case $placement in
  relocated) second_probe="0x$((0x14000000 + 0x08000000))" second_probe="$(printf '0x%x' $((0x14000000 + 0x08000000)))" ;;
  loader)    second_probe="$(printf '0x%x' $((0x00a00000 + 0x0fe00000)))" ;;
  *)         second_probe="$(printf '0x%x' $((0x10008000 + 0x011f0000 - 0x10008000)))" ;;
esac
echo "Tree marker: first $(fdtget -t x rk-kernel.dtb /reserved-memory/nexus-ramboot-marker reg)"
cc -O2 "$kernel/scripts/resource_tool.c" -o resource_tool
./resource_tool --pack --image=resource.img rk-kernel.dtb
python3 -I -B "$kernel/scripts/mkbootimg" --kernel "$image" --ramdisk "$ram" \
  --second resource.img --dtb rk-kernel.dtb --board NEXUS-LAB --cmdline rdinit=/init \
  --header_version 2 --pagesize 2048 "${addresses[@]}" --output layout.img
python3 -I -B "$root/scripts/build/verify-boot-layout.py" layout.img "$image" "$ram" rk-kernel.dtb
if [[ $placement == loader ]]; then
  # The declared fields must be the documented values. They are read back from
  # the packed header with the pinned unpacker (printed above) and again with
  # verify-loader-placement.py, rather than being trusted from the offsets that
  # produced them.
  python3 -I -B "$kernel/scripts/unpack_bootimg" --boot_img layout.img --out unpacked >unpack.log
  cat unpack.log
  python3 -I -B "$root/scripts/build/verify-loader-placement.py" layout.img
  echo 'NOTE: the ramdisk and dtb fields repeat ramdisk_addr_r/fdt_addr_r because' \
       'the stored loader writes those over the declared values; the second field' \
       'keeps the mkbootimg default because the loader never applies a second' \
       'address (it mallocs that component).'
fi
# Both embedded copies just matched this normalized tree byte for byte.
bash "$root/scripts/build/lab-isolation.sh" check rk-kernel.dtb
sha256sum layout.img resource.img rk-kernel.dtb "$image" "$ram" > SHA256SUMS
sha256sum -c SHA256SUMS
echo LAYOUT_ONLY_DONE
