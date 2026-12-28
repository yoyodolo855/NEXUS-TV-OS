#!/usr/bin/env bash
# Compile just the GPU driver with the NEXUS baseline in a fresh directory.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel tree}")
out=$(realpath -m "${2:?new output directory}")
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
mkdir -- "$out"
export ARCH=arm64 LLVM=1 LLVM_IAS=1
unset KCONFIG_CONFIG
fragments=("$root/kernel/configs/nexus_x88pro.config" "$root/kernel/configs/g52.config")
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
nice -n 18 make -C "$kernel" O="$out" -j1 drivers/gpu/arm/
gpu=$out/drivers/gpu/arm/bifrost
llvm-ar t "$gpu/built-in.a" > "$out/gpu-objects.txt"
grep 'mali_kbase_core_linux.o' "$out/gpu-objects.txt"
grep 'platform/rk/' "$out/gpu-objects.txt"
grep -aFl 'g29p1-12eac0' "$gpu"/*.o
sha256sum "$out/.config"
echo G52_COMPILE_DONE
