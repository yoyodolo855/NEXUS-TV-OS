#!/usr/bin/env bash
# Synthetic trees only; keep this expected set independent of the helper.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
lab=(bash "$root/scripts/build/lab-isolation.sh")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
nodes=(sdhci@fe310000 dwmmc@fe000000 dwmmc@fe2b0000 dwmmc@fe2c0000 vendor-storage
  wireless-wlan wireless-bluetooth ethernet@fe010000 usbdrd usbhost usb@fd800000
  usb@fd840000 usb@fd880000 usb@fd8c0000 sata@fc400000 sata@fc800000 pcie@fe260000
  spi@fe300000 nand-controller@fe330000 nandc@fe330000)
{
  echo '/dts-v1/; / { serial { status = "okay"; };'
  printf '%s { };\n' "${nodes[@]}"
  echo '};'
} > source.dts
dtc -qq -I dts -O dtb -o source.dtb source.dts
fdtput -t s source.dtb /sdhci@fe310000 status okay
cp source.dtb original.dtb
reject() {
  local reason=$1
  shift
  if "${lab[@]}" "$@" > log 2>&1 || ! grep -Fq "$reason" log; then
    cat log >&2
    echo "Expected failure mentioning $reason" >&2
    exit 1
  fi
}
"${lab[@]}" apply source.dtb edited.dtb
cmp source.dtb original.dtb
dtc -qq -I dtb -O dtb -o lab.dtb edited.dtb
"${lab[@]}" check lab.dtb
[[ $(fdtget lab.dtb /serial status) == okay ]]
for node in "${nodes[@]}"; do
  [[ $(fdtget lab.dtb "/$node" status) == disabled ]]
  cp lab.dtb changed.dtb
  fdtput -t s changed.dtb "/$node" status okay
  reject "/$node" check changed.dtb
  [[ $(fdtget changed.dtb "/$node" status) == okay ]]
done
cp lab.dtb missing.dtb
fdtput -r missing.dtb /usbhost
# libfdt can resolve /usbhost to /usbhost@1 when the exact name is absent.
fdtput -c missing.dtb /usbhost@1
fdtput -t s missing.dtb /usbhost@1 status disabled
reject /usbhost check missing.dtb
reject /usbhost apply missing.dtb rejected.dtb
[[ ! -e rejected.dtb ]]
fdtput -c lab.dtb /usbhost@1
reject 'ambiguous /usbhost' check lab.dtb
fdtput -r lab.dtb /usbhost@1
fdtput -d lab.dtb /vendor-storage status
reject /vendor-storage check lab.dtb
fdtput -t s lab.dtb /vendor-storage status disabled okay
reject /vendor-storage check lab.dtb
reject 'exists' apply original.dtb source.dtb
cmp source.dtb original.dtb
echo 'Lab isolation checks passed'
