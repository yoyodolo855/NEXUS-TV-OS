#!/usr/bin/env bash
# Host experiment: derive a console-only candidate from a resolved diagnostic config.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel source}")
base=$(realpath "${2:?diagnostic .config}")
out=$(realpath -m "${3:?fresh output}")
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
mkdir -- "$out"
export ARCH=arm64 LLVM=1 LLVM_IAS=1 KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_USER=nexus KBUILD_BUILD_HOST=diagnostic
export KBUILD_BUILD_TIMESTAMP='Thu Dec 24 00:00:00 UTC 2026'
unset KCONFIG_CONFIG KBUILD_OUTPUT MAKEFLAGS
# The base config hash pins the recorded 2026-12-25 diagnostic build artifact.
# Rebuild and update this pin before using a config from newer fragments.
cp "$base" "$out/.config"
echo "afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9  $out/.config" | sha256sum -c -
policy=$root/kernel/configs/isolated-off.txt
args=()
while read -r key || [[ -n $key ]]; do
  [[ $key =~ ^[A-Z0-9_]+$ ]] || exit 1
  args+=(-d "$key")
done < "$policy"
"$kernel/scripts/config" --file "$out/.config" "${args[@]}"
build() { nice -n 18 make -C "$kernel" O="$out" LOCALVERSION=-diagnostic "$@"; }
build olddefconfig
check() { python3 -I -B "$root/scripts/build/check-x88-config.py" --isolated "$out/.config"; }
check
build -j2 CC='ccache clang' Image
check
grep -Fx '6.1.172-nexus-diagnostic' "$out/include/config/kernel.release"
sha256sum "$out/.config" "$out/arch/arm64/boot/Image"
