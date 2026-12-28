#!/usr/bin/env bash
# Exercise the wrappers with fake build tools, no downloads or actual kernel.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
REAL_PYTHON=$(command -v python3)
export REAL_PYTHON
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p bin kernel/scripts/kconfig kernel/arch/arm64/configs old/arch/arm64/boot wifi
echo keep > kernel/arch/arm64/configs/nexus_x88pro.config
echo keep > wifi/Kbuild
echo keep > wifi/untracked
echo stale > old/arch/arm64/boot/Image
echo keep > old.build.log
cat > kernel/scripts/kconfig/merge_config.sh <<'SH'
if [ -z "${DIAG_CONFIG:-}" ]; then cp "$3" .config; fi
SH
cat > bin/git <<'SH'
case "$3" in
  rev-parse)
    if [[ $4 == --show-toplevel ]]; then realpath "$2"; else echo "${PIN:-3d9a2eac47af7496d54715c33045d89e9a27213b}"; fi ;;
  status) echo "${DIRTY:-}" ;;
  archive) tar -cf - -C "$2" Kbuild ;;
  *) exit 2 ;;
esac
SH
cat > bin/make <<'SH'
set -eu
out=${3#O=}
case "$*" in
  *rockchip_defconfig*)
    if [[ -n ${DIAG_CONFIG:-} ]]; then cp "$DIAG_CONFIG" "$out/.config"; fi
    exit "${CONFIG_RC:-0}" ;;
  *olddefconfig*) if [[ ${DRIFT:-0} == 1 ]]; then : > "$out/.config"; fi ;;
  *Image*)
    if [[ -n ${BUILD_RC:-} ]]; then exit "$BUILD_RC"; fi
    mkdir -p "$out/arch/arm64/boot" "$out/include/config"
    echo fresh > "$out/arch/arm64/boot/Image"
    echo "${DIAG_RELEASE:-6.1.172-nexus}" > "$out/include/config/kernel.release"
    echo symbols > "$out/Module.symvers" ;;
  *M=*) for m in rtw_core rtw_sdio rtw_8821c rtw_8821cs; do echo ok > "${3#M=}/$m.ko"; done ;;
  *) exit 2 ;;
esac
SH
cat > bin/modinfo <<'SH'
if [[ $2 == vermagic ]]; then echo "${RELEASE:-6.1.172-nexus} SMP"; else echo "${ALIAS:-sdio:c*v024CdC821*}"; fi
SH
cat > bin/python3 <<'SH'
if [[ $3 == */check-x88-config.py ]]; then exec "$REAL_PYTHON" "$@"; fi
[[ $3 == */check-wifi-abi.py && -s $4/Module.symvers && -s $5/rtw_8821cs.ko ]] || exit 2
exit "${ABI_RC:-0}"
SH
for f in bin/*; do
  sed -i "1i#!$(command -v bash)" "$f"
  chmod +x "$f"
done
export PATH="$tmp/bin:$PATH"
unset NEXUS_FRAGMENT
kernel=(bash "$root/scripts/build/build-kernel-nexus.sh" kernel)
wifi=(bash "$root/scripts/build/build-wifi-rtw88.sh" out wifi "$root/kernel/wifi/rtw88/Kbuild.nexus")
reject() {
  if env "$@" > result 2>&1 || grep -q '_DONE' result; then
    cat result >&2
    echo "Unexpected success for $1" >&2
    exit 1
  fi
}
reject PIN=wrong "${kernel[@]}" wrong
reject DIRTY=modified "${kernel[@]}" dirty
fcm=(bash "$root/scripts/build/build-x88-fcm8.sh" kernel old)
mkdir -p refs old/certs
echo invalid > old/test-cert.pem
reject "${fcm[@]}" old/nested refs
[[ ! -e old/nested ]]
reject "${fcm[@]}" trial refs
grep -qi 'certificate' result
[[ ! -e trial ]]
ln -s absent old/certs/signing_key.pem
reject "${fcm[@]}" trial refs
[[ ! -e trial && ! -e old/nested ]]
reject NEXUS_FRAGMENT=other "${kernel[@]}" other
reject "${kernel[@]}" old
reject "${kernel[@]}" new old.build.log
grep -Fxq stale old/arch/arm64/boot/Image
grep -Fxq keep old.build.log
reject CONFIG_RC=2 "${kernel[@]}" config
reject DRIFT=1 "${kernel[@]}" drift
grep -q 'Unmet kernel setting' result
reject BUILD_RC=2 "${kernel[@]}" failed
reject BUILD_RC=0 "${kernel[@]}" noop
grep -q 'Missing kernel output' result
"${kernel[@]}" out > result
grep -Fx KERNEL_DONE result
reject RELEASE=wrong "${wifi[@]}"
reject ALIAS=wrong "${wifi[@]}"
reject ABI_RC=1 "${wifi[@]}"
"${wifi[@]}" > result
grep -Fx WIFI_DONE result
for f in kernel/arch/arm64/configs/nexus_x88pro.config wifi/Kbuild wifi/untracked; do grep -Fxq keep "$f"; done

# Real cpp/dtc/fdtget, with a small fixture in place of the downstream DTS.
board=rk3566-nexus-x88pro
mkdir -p fixture/{scripts/build,device/nexus/rk3566_x88pro/dts}
cp "$root"/scripts/build/{build-nexus-dtb,check-kernel-tree}.sh fixture/scripts/build/
dts=fixture/device/nexus/rk3566_x88pro/dts/$board.dts
dt=(bash fixture/scripts/build/build-nexus-dtb.sh kernel)
cat > template.dts <<'DTS'
/dts-v1/;
/ {
  #address-cells = <2>;
  #size-cells = <2>;
  compatible = "nexus,x88pro20", "rockchip,rk3566";
  aliases { gpio2 = &gpio2; serial1 = &uart1; serial2 = &uart2; };
  pinctrl { gpio2: gpio@fe750000 { gpio-controller; #gpio-cells = <2>; }; };
  memory { device_type = "memory";
    reg = <0 0x200000 0 0x8200000 0 0x9400000 0 0xe6c00000 1 0 0 0x80000000>; };
  chosen { bootargs = "earlycon=uart8250,mmio32,0xfe660000 console=ttyFIQ0"; };
  fiq-debugger { status = "okay"; rockchip,serial-id = <2>; rockchip,baudrate = <1500000>; };
  reserved-memory {
    #address-cells = <2>; #size-cells = <2>; ranges;
    drm-logo@0 { reg = <0 0xedf00000 0 0x547036>; };
    drm-cubic-lut@0 { reg = <0 0xeff00000 0 0x8000>; };
    linux,cma { reg = <0 0x10000000 0 0x800000>; };
    ramoops@110000 { reg = <0 0x110000 0 0xf0000>;
      record-size = <0x20000>; console-size = <0x80000>; pmsg-size = <0x50000>; };
  };
  sdhci@fe310000 { status = "okay"; supports-emmc; };
  usbdrd_dwc3: usb@fcc00000 {
    status = "okay";
    snps,dis_enblslpm_quirk;
    snps,dis-u2-freeclk-exists-quirk;
    snps,dis-del-phy-power-chg-quirk;
    snps,dis-tx-ipgap-linecheck-quirk;
    snps,dis_u2_susphy_quirk;
  };
  uart1: serial@fe650000 { status = "okay"; };
  uart2: serial@fe660000 { status = "disabled"; };
  wireless-bluetooth {
    status = "okay";
    BT,reset_gpio = <&gpio2 15 0>;
    BT,wake_gpio = <&gpio2 17 0>;
    BT,wake_host_irq = <&gpio2 16 0>;
    uart_rts_gpios = <&gpio2 13 1>;
  };
  wireless-wlan { status = "okay"; WIFI,host_wake_irq = <&gpio2 10 0>; };
  sdio-pwrseq { reset-gpios = <&gpio2 9 1>; };
  dmc: memory-controller { status = "disabled"; };
  rknpu: npu { status = "disabled"; };
  vcc_1v8: rail18 { regulator-min-microvolt = <1800000>; regulator-max-microvolt = <1800000>; };
  vcc_3v3: rail33 { regulator-min-microvolt = <3300000>; regulator-max-microvolt = <3300000>; };
  pmu_io_domains: domains {
    status = "okay";
    vccio1-supply = <&vcc_1v8>; vccio4-supply = <&vcc_1v8>; vccio6-supply = <&vcc_1v8>;
    pmuio1-supply = <&vcc_3v3>; pmuio2-supply = <&vcc_3v3>; vccio3-supply = <&vcc_3v3>;
    vccio5-supply = <&vcc_3v3>; vccio7-supply = <&vcc_3v3>;
  };
};
DTS
for edit in 's/15 0/15 1/' 's/17 0/16 0/' 's/9 1/9 0/' 's/fe650000/fe660000/' \
    's/vccio1-supply = <&vcc_1v8>/vccio1-supply = <\&vcc_3v3>/' '/rknpu:/s/disabled/okay/' '/dmc:/s/disabled/okay/' 's/pmu_io_domains://' 's/1800000/1900000/' 's/dts-v1/invalid/' \
    's/0x9400000/0x9500000/' 's/0xedf00000/0xee000000/' 's/0xeff00000/0xeff10000/' \
    's/console-size = <0x80000>/console-size = <0x40000>/' 's/record-size = <0x20000>/record-size = <0x10000>/' \
    's/pmsg-size = <0x50000>/pmsg-size = <0x40000>/' 's/0x800000>/0x1000000>/' 's/0x110000/0x120000/' \
    's/rockchip,serial-id = <2>/rockchip,serial-id = <1>/' 's/rockchip,baudrate = <1500000>/rockchip,baudrate = <115200>/' \
    's/console=ttyFIQ0/console=ttyS0/' '/fiq-debugger/s/okay/disabled/' '/supports-emmc/d' '/snps,dis_u2_susphy_quirk/d'; do
  sed "$edit" template.dts > "$dts"
  reject "${dt[@]}" dt
  [[ ! -e dt/$board.dtb ]]
done
cp template.dts "$dts"
"${dt[@]}" dt > result
grep -Fx DTB_DONE result
echo keep > "dt/$board.dtb"
reject "${dt[@]}" dt
grep -Fxq keep "dt/$board.dtb"
echo 'Build wrapper tests: PASS'
echo unrelated > wrong.gz
reject bash "$root/scripts/build/smoke-packed.sh" kernel fixture old/arch/arm64/boot/Image wrong.gz smoke
grep -q 'wrong.gz: FAILED' result
[[ ! -e smoke ]]
echo 'Packed ramdisk rejection: PASS'

cat > console.dts <<'DTS'
/dts-v1/;
/ {
  compatible = "nexus,x88pro20", "rockchip,rk3566";
  aliases { serial2 = &uart2; };
  chosen { bootargs = "earlycon=uart8250,mmio32,0xfe660000 console=ttyFIQ0"; };
  pinctrl { uart2 { pins: uart2m0-xfer { rockchip,pins = <0 24 1 42 0 25 1 42>; }; }; };
  uart2: serial@fe660000 { compatible = "rockchip,rk3568-uart", "snps,dw-apb-uart";
    reg = <0 0xfe660000 0 0x100>; reg-shift = <2>; reg-io-width = <4>; status = "disabled"; pinctrl-0 = <&pins>; };
  fiq-debugger { status = "okay"; rockchip,serial-id = <2>; rockchip,baudrate = <1500000>; pinctrl-0 = <&pins>; };
};
DTS
console=(bash "$root/scripts/build/diagnostic-console.sh" source.dtb lab.dtb)
for edit in 's/1500000/115200/' 's/0 24/0 23/' 's/serial2/serial3/' 's/ttyFIQ0/ttyS0/' '/fiq-debugger/s/<&pins>/<99>/' '/reg =/s/fe660000/fe650000/'; do
  sed "$edit" console.dts | dtc -q -I dts -O dtb -o source.dtb
  reject "${console[@]}"
  [[ ! -e lab.dtb ]]
done
dtc -q -I dts -O dtb -o source.dtb console.dts
"${console[@]}"
[[ $(fdtget source.dtb /serial@fe660000 status) == disabled ]]
[[ $(fdtget lab.dtb /serial@fe660000 status) == okay ]]
[[ $(fdtget lab.dtb /fiq-debugger status) == disabled ]]
[[ $(fdtget lab.dtb /chosen stdout-path) == serial2:1500000n8 ]]
reject "${console[@]}"
echo 'Lab UART ownership: PASS'

# Diagnostic kernel wrapper: real checker against a synthetic resolved config.
# The header is part of the contract: a real `.config` always has one, and the
# checker refuses a file without it because unknown provenance is not evidence.
{
  printf '#\n# Automatically generated file; DO NOT EDIT.\n'
  printf '# Linux/arm64 6.1.172 Kernel Configuration\n#\n'
  cat "$root/kernel/configs/nexus_x88pro.config"
  cat "$root/kernel/configs/diagnostic.config"
  cat <<'CFG'
CONFIG_ARCH_ROCKCHIP=y
CONFIG_ARM64=y
CONFIG_ROCKCHIP_FIQ_DEBUGGER=y
CONFIG_NET=y
CONFIG_NETPOLL=y
CONFIG_NET_POLL_CONTROLLER=y
CONFIG_INET=y
# CONFIG_DEVMEM is not set
# CONFIG_PSTORE_BLK is not set
# CONFIG_MODULE_FORCE_LOAD is not set
# CONFIG_MODULE_FORCE_UNLOAD is not set
# CONFIG_SECURITY_SELINUX_DISABLE is not set
# CONFIG_SECURITY_SELINUX_BOOTPARAM is not set
CFG
} > diag-good.config
DIAG_CONFIG="$tmp/diag-good.config" DIAG_RELEASE=6.1.172-nexus-diagnostic \
  bash "$root/scripts/build/build-diagnostic-kernel.sh" kernel diag-ok > result 2>&1
grep -Fx DIAGNOSTIC_KERNEL_DONE result
[[ -s diag-ok/arch/arm64/boot/Image ]]
sed 's/^CONFIG_KEXEC=y$/# CONFIG_KEXEC is not set/' diag-good.config > diag-bad.config
reject DIAG_CONFIG="$tmp/diag-bad.config" DIAG_RELEASE=6.1.172-nexus-diagnostic \
  bash "$root/scripts/build/build-diagnostic-kernel.sh" kernel diag-drift
grep -q 'CONFIG_KEXEC: fragment asks y, got n' result
[[ ! -e diag-drift/arch/arm64/boot/Image ]]
reject DIAG_CONFIG="$tmp/diag-good.config" DIAG_RELEASE=6.1.172-nexus-diagnostic \
  bash "$root/scripts/build/build-diagnostic-kernel.sh" kernel diag-ok
echo 'Diagnostic kernel wrapper: PASS'

# Isolated profile wrapper: reject a base config that does not match the pin
# before running make or creating an Image.
echo 'CONFIG_WRONG=y' > iso-bad.config
if bash "$root/scripts/build/build-isolated-diagnostic.sh" kernel iso-bad.config iso-bad > result 2>&1; then
  cat result >&2
  echo 'Unexpected isolated build success' >&2
  exit 1
fi
grep -q 'FAILED' result
[[ ! -e iso-bad/arch/arm64/boot/Image ]]
echo 'Isolated diagnostic config pin: PASS'
