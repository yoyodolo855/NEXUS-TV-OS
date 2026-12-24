#!/usr/bin/env bash
# Compile the Git board description and check the actual DTB before publishing it.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel checkout required}")
out=${2:?DT output directory required}
board=rk3566-nexus-x88pro
source_file=$root/device/nexus/rk3566_x88pro/dts/$board.dts
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
mkdir -p "$out"
work=$(mktemp -d "$out/.dtb.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
dtb=$work/$board.dtb
cpp -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
  -I "$kernel/arch/arm64/boot/dts/rockchip" -I "$kernel/include" \
  -I "$kernel/scripts/dtc/include-prefixes" -o "$work/board.dts" "$source_file"
dtc -@ -I dts -O dtb -W no-unit_address_vs_reg -o "$dtb" "$work/board.dts"

check() {
  local value
  value=$(fdtget -t "$1" "$dtb" "$2" "$3")
  if [[ $value != "$4" ]]; then
    echo "Unexpected $2 $3: $value (expected $4)" >&2
    exit 1
  fi
}
symbol() { fdtget -t s "$dtb" /__symbols__ "$1"; }
check s / compatible 'nexus,x88pro20 rockchip,rk3566'
io=$(symbol pmu_io_domains)
check s "$io" status okay
for domain in dmc rknpu; do
  node=$(symbol "$domain")
  check s "$node" status disabled
done
# E5: the reference board's all-3.3 V mapping is unsafe on this board.
for rail in vcc_1v8 vcc_3v3; do
  if [[ $rail == vcc_1v8 ]]; then
    uv=1800000
    pins=(vccio1 vccio4 vccio6)
  else
    uv=3300000
    pins=(pmuio1 pmuio2 vccio3 vccio5 vccio7)
  fi
  node=$(symbol "$rail")
  check u "$node" regulator-min-microvolt "$uv"
  check u "$node" regulator-max-microvolt "$uv"
  phandle=$(fdtget -t u "$dtb" "$node" phandle)
  for pin in "${pins[@]}"; do check u "$io" "$pin-supply" "$phandle"; done
done
# GNU mv -n can report success when it skips a destination. Check the source too.
mv -nT -- "$dtb" "$out/$board.dtb"
[[ ! -e $dtb ]] || { echo 'Refusing to replace an existing DTB' >&2; exit 1; }
sha256sum "$source_file" "$out/$board.dtb"
echo DTB_DONE
