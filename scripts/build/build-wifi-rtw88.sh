#!/usr/bin/env bash
# Compile the pinned sources in a fresh directory. Leave the input checkout alone.
set -euo pipefail
out=$(realpath "${1:?kernel output dir}")
repo=${2:?rtw88 checkout}
kb=${3:?Kbuild.nexus}
pin=f1dd7c3a5b87478ab23c3dbb1f8f0d6b82f3f71c
export ARCH=arm64 LLVM=1 LLVM_IAS=1
release=$(cat "$out/include/config/kernel.release")
[[ -n $release && -s $out/Module.symvers ]] || { echo 'Build the kernel and modules first' >&2; exit 1; }
work=$(mktemp -d "$out.rtw88.XXXXXXXX")
echo "rtw88 $pin build directory: $work"
git -C "$repo" archive "$pin" | tar -xf - -C "$work"
cp "$kb" "$work/Kbuild"
make -C "$out" M="$work" -j4 modules
for m in rtw_core rtw_sdio rtw_8821c rtw_8821cs; do
  module=$work/$m.ko
  version=$(modinfo -F vermagic "$module")
  [[ ${version%% *} == "$release" ]] || { echo "Wrong kernel release: $m" >&2; exit 1; }
  sha256sum "$module"
done
modinfo -F alias "$work/rtw_8821cs.ko" | grep -ixF 'sdio:c*v024CdC821*'
python3 -I -B "$(dirname "$0")/check-wifi-abi.py" "$out" "$work"
echo WIFI_DONE
