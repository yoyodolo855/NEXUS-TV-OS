#!/usr/bin/env bash
# Host only. Apply the lab policy to a new copy, or audit a finished DTB.
set -euo pipefail
umask 077
nodes=(sdhci@fe310000 dwmmc@fe000000 dwmmc@fe2b0000 dwmmc@fe2c0000 vendor-storage
  wireless-wlan wireless-bluetooth ethernet@fe010000 usbdrd usbhost usb@fd800000 usb@fd840000
  usb@fd880000 usb@fd8c0000 sata@fc400000 sata@fc800000 pcie@fe260000 spi@fe300000
  nand-controller@fe330000 nandc@fe330000)
fail() { echo "Lab isolation: $*" >&2; exit 1; }
case ${1:-}:$# in
  apply:3|check:2) tree=$2 ;;
  *) fail 'expected apply INPUT.dtb NEW.dtb or check LAB.dtb' ;;
esac

# libfdt accepts omitted unit addresses. Require an unambiguous exact root child.
children=$(fdtget -l "$tree" /)
for node in "${nodes[@]}"; do
  grep -Fxq "$node" <<< "$children" || fail "missing /$node"
  if [[ $node != *@* ]] && grep -q "^$node@" <<< "$children"; then
    fail "ambiguous /$node"
  fi
done
if [[ $1 == apply ]]; then
  tree=$3
  [[ ! -e $tree && ! -L $tree ]] || fail "output exists: $tree"
  (set -C; cat -- "$2" > "$tree")
  for node in "${nodes[@]}"; do
    fdtput -t s "$tree" "/$node" status disabled
  done
fi

# Require the exact NUL-terminated string, including no additional values.
for node in "${nodes[@]}"; do
  status=$(fdtget -t bx "$tree" "/$node" status) || fail "cannot read /$node status"
  [[ $status == '64 69 73 61 62 6c 65 64 0' ]] || fail "/$node status must be disabled"
done
echo "Lab isolation: ${#nodes[@]} required nodes disabled"
