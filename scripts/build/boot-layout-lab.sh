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
console_profile=${5:-original}
case $console_profile in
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
# loader: the addresses this board's normal boot path uses, so the handoff
# artifact's declared fields match the loader instead of contradicting it
# (docs/recovery/UBOOT_LOAD_PATH_AUDIT.md, "boot_android disassembly"). The
# loader rounds kernel_addr_r=0x00a80000 down to 0x00a00000 (declared kernel),
# and the ramdisk and DTB land on ramdisk_addr_r/fdt_addr_r at
# 0x0a200000/0x0a100000. Those declarations are the environment destinations,
# which the loader does not take from the header; they agree because they are
# the same values, not because the header is applied. The second component is
# malloc'd by the loader and is placed at 0x0a800000, after the kernel. The
# declared fields are inert; what this profile fixes is that an artifact reads
# the same whether the header or the environment is consulted.
placement=${6:-default}
case $placement in
  default) addresses=() ;;
  relocated) addresses=(--base 0x14000000 --kernel_offset 0 --ramdisk_offset 0x06000000
                        --second_offset 0x07000000 --tags_offset 0 --dtb_offset 0x08000000) ;;
  loader)
    # mkbootimg's base model (pinned scripts/mkbootimg, write_header):
    #   kernel/ramdisk/second/tags = (base + offset) truncated to 32 bits
    #   dtb                        = (base + offset), no dependence on the others
    # It also parses via int(x, 0), so a value without 0x is decimal. The free
    # addresses are the kernel and second: the loader overwrites the ramdisk and
    # DTB fields with ramdisk_addr_r and fdt_addr_r, so those fields are set to
    # those values. Derived from the loader base 0x00a00000
    # (round_down(kernel_addr_r=0x00a80000, 2 MiB)):
    #   kernel  = 0x00a00000 + 0x00000000 = 0x00a00000
    #   ramdisk = 0x00a00000 + 0x09800000 = 0x0a200000  (ramdisk_addr_r)
    #   dtb     = 0x00a00000 + 0x0f700000 = 0x0a100000  (fdt_addr_r)
    #   tags    = 0x00a00000 + 0x00000100 = 0x00a00100
    # second is left at its default (0x00a00000 + 0x00f00000 = 0x0af00000, which
    # the loader discards in favour of a malloc buffer): reaching 0x0a800000 from
    # this base needs a 33-bit offset (0x100e00000), so base+offset cannot express
    # it, and 0x09f00000 lies below the kernel, which no base+offset sum can
    # produce either. The default is kept unstated so the value is auditable.
    addresses=(--base 0x00a00000 --kernel_offset 0 \
               --ramdisk_offset 0x09800000 --tags_offset 0x00000100 --dtb_offset 0x09700000) ;;
  stock)
    # The addresses this board's own recovery image declares, read from
    # `recovery-stock.img` on 2026-12-29. That image boots here; an artifact built
    # with the `loader` placement does not, and its kernel address 0x00a00000 is
    # where U-Boot itself is loaded. Testing the stock addresses is therefore the
    # direct way to find out whether the header fields are consulted at all for a
    # partition boot.
    #   base 0x10000000
    #   kernel  = 0x10000000 + 0x008000 = 0x10008000   (stock: 0x10008000)
    #   ramdisk = 0x10000000 + 0x1000000 = 0x11000000  (stock: 0x11000000)
    #   second  = 0x10000000 + 0x0f00000 = 0x10f00000  (stock: 0x10f00000)
    #   tags    = 0x10000000 + 0x0000100 = 0x10000100  (stock: 0x10000100)
    # The stock image carries header v2 with dtb_size 0, so its dtb_addr is unused;
    # the DTB travels in the resource container as `second`, as it does here.
    addresses=(--base 0x10000000 --kernel_offset 0x8000 --ramdisk_offset 0x1000000
               --second_offset 0xf00000 --tags_offset 0x100 --dtb_offset 0x8000000) ;;
  *) echo 'Expected default, relocated, loader or stock placement' >&2; exit 2 ;;
esac
bash "$root/scripts/build/lab-isolation.sh" apply "$src" rk-kernel.dtb
# fdtput can leave nonzero alignment padding after changing a string's length.
# Re-serialize the lab copy and require unchanged decoded content and stable bytes.
dtc -q -I dtb -O dts -o edited.dts rk-kernel.dtb
dtc -q -I dtb -O dtb -o normalized.dtb rk-kernel.dtb
dtc -q -I dtb -O dts normalized.dtb | cmp edited.dts -
dtc -q -I dtb -O dtb normalized.dtb | cmp normalized.dtb -
mv normalized.dtb rk-kernel.dtb
# Optional two-copy tree marker (NEXUS_LAB_TREE_MARKER=1). The default build is
# byte-for-byte unchanged, so recorded fixture hashes and both previously
# verified profiles keep their meaning. When set, the header DTB and the DTB
# inside the Rockchip resource entry are tagged "head" and "second" so a boot
# can say which of the two the loader passed (see init.c NEXUS_DIAG_TREE and
# docs/recovery/BOOT_LOG_CAPTURE.md). The two copies differ only in that tag.
second_dtb=
if [[ ${NEXUS_LAB_TREE_MARKER:-0} == 1 ]]; then
  bash "$root/scripts/build/lab-tree-marker.sh" apply rk-kernel.dtb head.dtb head
  bash "$root/scripts/build/lab-tree-marker.sh" apply rk-kernel.dtb second.dtb second
  bash "$root/scripts/build/lab-tree-marker.sh" check head.dtb head
  bash "$root/scripts/build/lab-tree-marker.sh" check second.dtb second
  rm -f rk-kernel.dtb
  mv head.dtb rk-kernel.dtb
  second_dtb=second.dtb
fi
cc -O2 "$kernel/scripts/resource_tool.c" -o resource_tool
if [[ -n $second_dtb ]]; then
  ./resource_tool --pack --image=resource.img "$second_dtb"
else
  ./resource_tool --pack --image=resource.img rk-kernel.dtb
fi
# The diagnostic command line the artifact must carry. `reboot=panic_warm` is
# not optional: on arm64 a panic resets cold unless panic_reboot_mode is warm, and
# a cold reset can discard the ramoops record the panic exists to preserve
# (docs/recovery/BOOT_LOG_CAPTURE.md). `panic=5` bounds the wait; `rdinit=/init`
# starts the diagnostic init; the console lines let the loader's own output and
# the init's markers appear on UART2 / FIQ.
# The console= token must name the device the chosen tree enables. The original
# profile keeps the live ttyFIQ0 FIQ console; the uart2 fallback disables the FIQ
# debugger and enables /serial@fe660000, which is ttyS2 at 1,500,000 baud. Naming
# ttyFIQ0 in a uart2 pack would point printk at a device that tree removes.
case $console_profile in
  original) console_token='console=ttyFIQ0,1500000n8' ;;
  uart2)    console_token='console=ttyS2,1500000n8' ;;
esac
DIAG_CMDLINE=${NEXUS_DIAG_CMDLINE:-"$console_token earlycon=uart8250,mmio32,0xfe660000 rdinit=/init panic=5 reboot=panic_warm"}
python3 -I -B "$kernel/scripts/mkbootimg" --kernel "$image" --ramdisk "$ram" \
  --second resource.img --dtb rk-kernel.dtb --board NEXUS-LAB --cmdline "$DIAG_CMDLINE" \
  --header_version 2 --pagesize 2048 "${addresses[@]}" --output layout.img
if [[ -n $second_dtb ]]; then
  python3 -I -B "$root/scripts/build/verify-boot-layout.py" \
    layout.img "$image" "$ram" rk-kernel.dtb --second-dtb "$second_dtb"
else
  python3 -I -B "$root/scripts/build/verify-boot-layout.py" layout.img "$image" "$ram" rk-kernel.dtb
fi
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
# Both embedded copies matched the build that produced them: the same normalized
# tree in the default profile, or the two tagged copies under the marker.
bash "$root/scripts/build/lab-isolation.sh" check rk-kernel.dtb
if [[ -n $second_dtb ]]; then
  bash "$root/scripts/build/lab-isolation.sh" check "$second_dtb"
  sha256sum layout.img resource.img rk-kernel.dtb "$second_dtb" "$image" "$ram" > SHA256SUMS
else
  sha256sum layout.img resource.img rk-kernel.dtb "$image" "$ram" > SHA256SUMS
fi
sha256sum -c SHA256SUMS
echo LAYOUT_ONLY_DONE
