#!/bin/bash
# Build the rtw88 SDIO modules for the RTL8821CS against a built NEXUS kernel.
# Usage: build-wifi-rtw88.sh <kernel-output-dir> <rtw88-checkout> <Kbuild.nexus>
set -euo pipefail
O=${1:?kernel output dir}; R=${2:?rtw88 checkout}; KB=${3:?Kbuild.nexus}
PIN=f1dd7c3a5b87478ab23c3dbb1f8f0d6b82f3f71c
export ARCH=arm64 LLVM=1 LLVM_IAS=1
cd "$R"; git checkout -q "$PIN"; git clean -qfdx
echo "rtw88 commit: $(git rev-parse HEAD)"
cp "$KB" Kbuild
make -C "$O" M="$R" -j"$(nproc)" modules
rm -f Kbuild
for m in rtw_core rtw_sdio rtw_8821c rtw_8821cs; do
  ls -l "$m.ko"; sha256sum "$m.ko"
done
modinfo rtw_8821cs.ko | grep -E "^(alias|vermagic|license|depends):"
