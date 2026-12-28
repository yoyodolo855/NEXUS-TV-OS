#!/usr/bin/env bash
# Resolve an experimental config without building or provisioning any keys.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel checkout required}")
out=$(realpath -m "${2:?new output directory required}")
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
mkdir -- "$out"
export ARCH=arm64 LLVM=1 LLVM_IAS=1
unset KCONFIG_CONFIG
fragments=("$root/kernel/configs/"{nexus_x88pro,g52,x88-hardening}.config)
make -C "$kernel" O="$out" rockchip_defconfig android-14.config
(cd "$out" && sh "$kernel/scripts/kconfig/merge_config.sh" -m .config "${fragments[@]}")
make -C "$kernel" O="$out" olddefconfig
python3 -I -B "$root/scripts/build/check-x88-config.py" "$out/.config" "${fragments[@]}"
sha256sum "$out/.config"
echo X88_CONFIG_DONE
