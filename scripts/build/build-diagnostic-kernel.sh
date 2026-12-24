#!/usr/bin/env bash
# Phase 4 only. This kernel intentionally cannot mount an eMMC root filesystem.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel source}")
out=$(realpath -m "${2:?new output directory}")
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
mkdir -- "$out"
export ARCH=arm64 LLVM=1 LLVM_IAS=1 KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_USER=nexus KBUILD_BUILD_HOST=diagnostic
export KBUILD_BUILD_TIMESTAMP='Thu Dec 24 00:00:00 UTC 2026'
unset KCONFIG_CONFIG
fragments=("$root/kernel/configs/nexus_x88pro.config" "$root/kernel/configs/diagnostic.config")
make -C "$kernel" O="$out" rockchip_defconfig android-14.config
(cd "$out" && sh "$kernel/scripts/kconfig/merge_config.sh" -m .config "${fragments[@]}")
make -C "$kernel" O="$out" olddefconfig
for f in "${fragments[@]}"; do
  while IFS= read -r line || [[ -n $line ]]; do
    case $line in
      CONFIG_*=*|'# CONFIG_'*' is not set')
        grep -Fxq -- "$line" "$out/.config" || { echo "Unmet: $line" >&2; exit 1; } ;;
    esac
  done < "$f"
done
nice -n 15 make -C "$kernel" O="$out" LOCALVERSION=-diagnostic -j2 CC='ccache clang' Image
grep -Fx '6.1.172-nexus-diagnostic' "$out/include/config/kernel.release"
sha256sum "$out/.config" "$out/arch/arm64/boot/Image"
echo DIAGNOSTIC_KERNEL_DONE
