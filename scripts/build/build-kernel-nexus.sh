#!/usr/bin/env bash
# Compile only. See scripts/build/README.md for inputs and outputs.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:-$HOME/nexus/kernel-hk-a14}")
fragment=$root/kernel/configs/nexus_x88pro.config
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
[[ -z ${NEXUS_FRAGMENT:-} ]] || { echo 'Unset NEXUS_FRAGMENT; this build uses the repository fragment' >&2; exit 1; }
[[ -s $fragment ]] || { echo 'Missing or empty kernel fragment' >&2; exit 1; }
export ARCH=arm64 LLVM=1 LLVM_IAS=1 CCACHE_DIR=${CCACHE_DIR:-$HOME/.ccache}
unset KCONFIG_CONFIG
if [[ -n ${2:-} ]]; then
  mkdir -p -- "$(dirname -- "$2")"
  mkdir -- "$2"
  out=$(realpath "$2")
else
  mkdir -p "$HOME/nexus/out"
  out=$(mktemp -d "$HOME/nexus/out/nexus-a14.XXXXXXXX")
fi
log=${3:-$out.build.log}
echo "Kernel output: $out; log: $log"
set -C
[[ ! -e $log && ! -L $log ]] || { echo 'Refusing to replace a build log' >&2; exit 1; }
exec 3> "$log"
# Match scripts/kconfig/Makefile's %.config rule without writing the source tree.
make -C "$kernel" O="$out" rockchip_defconfig android-14.config
(cd "$out" && sh "$kernel/scripts/kconfig/merge_config.sh" -m .config "$fragment")
make -C "$kernel" O="$out" olddefconfig
while IFS= read -r line || [[ -n $line ]]; do
  case $line in
    CONFIG_*=*|'# CONFIG_'*' is not set')
      grep -Fxq -- "$line" "$out/.config" || { echo "Unmet kernel setting: $line" >&2; exit 1; } ;;
  esac
done < "$fragment"
grep -Fxq '# CONFIG_ROCKCHIP_RKNPU is not set' "$out/.config" || { echo 'Expected NPU disabled' >&2; exit 1; }
nice -n 10 make -C "$kernel" O="$out" -j4 CC='ccache clang' Image modules >&3 2>&1
image=$out/arch/arm64/boot/Image
[[ -s $image && -s $out/include/config/kernel.release && -s $out/Module.symvers ]] || { echo 'Missing kernel output' >&2; exit 1; }
cat "$out/include/config/kernel.release"
sha256sum "$image"
echo KERNEL_DONE
