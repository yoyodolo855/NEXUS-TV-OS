#!/usr/bin/env bash
# Opt-in object experiment. Never patch or configure the supplied checkout.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:-$HOME/nexus/kernel-hk-a14}")
pin=3d9a2eac47af7496d54715c33045d89e9a27213b
[[ $(git -C "$kernel" rev-parse HEAD) == "$pin" ]] || { echo 'Unexpected kernel revision' >&2; exit 1; }
work=$(mktemp -d "$HOME/nexus/work/bt-uart.XXXXXXXX")
echo "Experiment: $work ($pin)"
src=$work/src
out=$work/out
mkdir "$src" "$out"
nice -n 19 git -C "$kernel" archive "$pin" | nice -n 19 tar -x -C "$src"
bash "$root/tests/build/test_bt_uart.sh" "$src"
cd "$src"
git apply "$root/kernel/bluetooth/rtl8821cs-uart.patch"
export ARCH=arm64 LLVM=1 LLVM_IAS=1
unset KCONFIG_CONFIG MAKEFLAGS KBUILD_OUTPUT
build() { nice -n 19 make -j1 O="$out" "$@"; }
fragment=$root/kernel/configs/nexus_x88pro.config
build rockchip_defconfig android-14.config
(cd "$out" && sh "$src/scripts/kconfig/merge_config.sh" -m .config "$fragment")
scripts/config --file "$out/.config" -e SERIAL_DEV_BUS -e SERIAL_DEV_CTRL_TTYPORT -e BT_HCIUART_RTL
build olddefconfig
for opt in SERIAL_DEV_BUS SERIAL_DEV_CTRL_TTYPORT BT BT_HCIUART BT_HCIUART_SERDEV \
           BT_HCIUART_3WIRE BT_HCIUART_RTL BT_RTL RFKILL_RK; do
    grep -Fx "CONFIG_$opt=y" "$out/.config" || { echo "Missing CONFIG_$opt=y" >&2; exit 1; }
done
while IFS= read -r line; do
    case $line in
        CONFIG_*=*|'# CONFIG_'*' is not set') grep -Fx -- "$line" "$out/.config" || exit 1 ;;
    esac
done < "$fragment"
objects=(drivers/bluetooth/{btrtl,hci_h5,hci_ldisc,hci_serdev}.o)
build "${objects[@]}"
cd "$out"
sha256sum .config ../src/drivers/bluetooth/btrtl.c "${objects[@]}"
echo 'BT_UART_OBJECTS_DONE (compile only)'
