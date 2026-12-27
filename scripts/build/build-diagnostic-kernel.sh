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
check() {
  python3 -I -B "$root/scripts/build/check-x88-config.py" --diagnostic \
    "$out/.config" "${fragments[@]}"
}
check
nice -n 15 make -C "$kernel" O="$out" LOCALVERSION=-diagnostic -j2 CC='ccache clang' Image
[[ -s $out/arch/arm64/boot/Image ]] || { echo 'Missing diagnostic Image' >&2; exit 1; }
grep -Fx '6.1.172-nexus-diagnostic' "$out/include/config/kernel.release"
check
# The config must describe the build that produced this Image. A later run in the
# same directory can overwrite .config and autoconf.h with an unrelated build,
# leaving an Image that no configuration in the tree explains.
image=$out/arch/arm64/boot/Image
for config in "$out/.config" "$out/include/generated/autoconf.h"; do
  [[ -e $config ]] || continue
  if [[ $config -nt $image ]]; then
    echo "STALE_CONFIG: $config is newer than $image; it describes a later build" >&2
    exit 1
  fi
done
sha256sum "$out/.config" "$out/arch/arm64/boot/Image"
echo DIAGNOSTIC_KERNEL_DONE
