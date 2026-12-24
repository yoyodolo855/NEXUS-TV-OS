#!/usr/bin/env bash
# Transform only the private lab copy, before normalization and packing.
set -euo pipefail
src=${1:?input DTB}
dst=${2:?new lab DTB}
uart=/serial@fe660000
pins=/pinctrl/uart2/uart2m0-xfer
get() { fdtget -t "$1" "$src" "$2" "$3"; }
[[ $(get s / compatible) == 'nexus,x88pro20 rockchip,rk3566' ]]
[[ $(get s /aliases serial2) == "$uart" ]]
[[ $(get s "$uart" compatible) == 'rockchip,rk3568-uart snps,dw-apb-uart' ]]
[[ $(get x "$uart" reg) == '0 fe660000 0 100' ]]
[[ $(get u "$uart" reg-shift) == 2 && $(get u "$uart" reg-io-width) == 4 ]]
[[ $(get s "$uart" status) == disabled && $(get s /fiq-debugger status) == okay ]]
[[ $(get u /fiq-debugger rockchip,serial-id) == 2 && $(get u /fiq-debugger rockchip,baudrate) == 1500000 ]]
handle=$(get u "$pins" phandle)
[[ $handle =~ ^[1-9][0-9]*$ && $(get u "$uart" pinctrl-0) == "$handle" && $(get u /fiq-debugger pinctrl-0) == "$handle" ]]
map=$(get u "$pins" rockchip,pins)
[[ $map =~ ^0\ 24\ 1\ ([1-9][0-9]*)\ 0\ 25\ 1\ ([1-9][0-9]*)$ && ${BASH_REMATCH[1]} == "${BASH_REMATCH[2]}" ]]
early=earlycon=uart8250,mmio32,0xfe660000
[[ $(get s /chosen bootargs) == "$early console=ttyFIQ0" ]]
set -C
cat "$src" > "$dst"
put() {
  fdtput -t s "$dst" "$1" "$2" "$3"
  [[ $(fdtget -t s "$dst" "$1" "$2") == "$3" ]]
}
put /fiq-debugger status disabled
put "$uart" status okay
put /chosen stdout-path serial2:1500000n8
put /chosen bootargs "$early console=ttyS2,1500000n8"
