#!/bin/bash
# Usage: build-kernel-nexus.sh [kernel-tree] [output-dir] [log]  (NEXUS_FRAGMENT = path to nexus_x88pro.config)
# NEXUS kernel: Android 14 base + NEXUS fragment, then rtw88 SDIO out-of-tree modules.
set -uo pipefail
K=${1:-$HOME/nexus/kernel-hk-a14}; O=${2:-$HOME/nexus/out/nexus-a14}; LOG=${3:-$O.build.log}
export ARCH=arm64 LLVM=1 LLVM_IAS=1 CCACHE_DIR=${CCACHE_DIR:-$HOME/.ccache}
mkdir -p "$O"; cd "$K" || exit 1; echo "kernel commit: $(git rev-parse HEAD)"
cp "${NEXUS_FRAGMENT:-$HOME/nexus/nexus_x88pro.config}" arch/arm64/configs/nexus_x88pro.config
make O=$O rockchip_defconfig android-14.config nexus_x88pro.config >/dev/null
rm -f arch/arm64/configs/nexus_x88pro.config
for s in LOCALVERSION ROCKCHIP_RKNPU VIDEO_ROCKCHIP_CIF VIDEO_ROCKCHIP_ISP VIDEO_ROCKCHIP_ISPP MAC80211 CFG80211 BCMDHD; do grep -E "^(# )?CONFIG_${s}[= ]" "$O/.config"; done
/usr/bin/time -v nice -n 10 make O=$O -j4 CC="ccache clang" Image modules > $LOG 2>&1; echo "kernel make exit: $?"
grep -E "Elapsed|Maximum resident|Exit status" $LOG; grep -c "warning:" $LOG
ls -l $O/arch/arm64/boot/Image && sha256sum $O/arch/arm64/boot/Image; cat $O/include/config/kernel.release
echo "in-tree modules: $(find $O -name '*.ko' | wc -l)"
echo KERNEL_DONE
# Wi-Fi modules: scripts/build/build-wifi-rtw88.sh $O <rtw88 checkout> kernel/wifi/rtw88/Kbuild.nexus
