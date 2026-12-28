# Device Tree Analysis

Status: **Live DT captured 2026-12-21 (E5, non-root).** Stock DTB from the boot/resource partition still to be extracted in Phase 2 for comparison.

## Reference design behind the DT name

The unit reports DT model `RK3566 BOX DEMO V10`. Rockchip's BSP kernel (`develop-4.19` @ `f39b590e`) has `rk3566-box-demo-v10.dts` with `model = "Rockchip RK3566 BOX DEMO V10 ANDROID Board"`. The same file exists in `develop-5.10`, `develop-6.1` and `develop-6.6`. Box makers usually start from this file and edit it, so it describes the **reference** board, not ours (INFERRED).

| Reference node | Reference value | Our unit |
|---|---|---|
| Wi-Fi | `dwmmc@fe2c0000` SDIO 4-bit, 150 MHz, SDR104, non-removable; pwrseq reset GPIO2_B1 (active low); host-wake GPIO2_B2; `wifi_chip_type = "ap6398s"` (wrong: chip is RTL8821CS) | Set the chip type correctly |
| Bluetooth | uart1 `serial@fe650000`; reset GPIO2_B7, wake GPIO2_C1, host-wake GPIO2_C0, RTS GPIO2_B5 | |
| Ethernet | `gmac1` RGMII, tx_delay 0x4f, rx_delay 0x2d, reset GPIO4_C2 (active low), external clock input `gmac1_clkin` | Delays must be copied for gigabit |
| CPU / logic supply | PWM regulators `vdd_cpu` (PWM0), `vdd_logic` (PWM1); no RK809 PMIC | UNKNOWN |
| Audio | hdmi-sound and spdif-sound (`spdif@fe460000`); `i2s@fe410000` (i2s1) also okay, no sound card found using it yet | Check, then disable if unused |
| IR | `pwm@fe700030` remotectl; 13 remote usercode tables (several vendor remotes) | Keep only our remote's table plus a generic one |
| Video | `rkvdec`, `rkvenc`, `jpegd`, `iep`, `mpp_srv`, `rk_rga` enabled | Matches, plus vdpu2/vepu2 (CONFIRMED) |
| Camera | GC8034/GC4C33 sensors on I2C2 (leftover from the demo board) | Not relevant to a TV box; should be disabled in our DT |
| RTC | No external RTC node in the reference DT | Stock DT adds HYM8563 on i2c-3 0x51; chip does not answer (CONFIRMED) |

None of these values may be copied into a NEXUS DT without the stock DTB from our unit.

## Sources of the stock device tree

| Source | Needs root? | How | Notes |
|---|---|---|---|
| `/proc/device-tree` (live) | No | `devicetree_strings`, `devicetree_props` sections | Reflects what the kernel actually uses, after U-Boot fixups |
| `/sys/firmware/fdt` (flattened blob) | Yes | `fdt` section → `dtc -I dtb -O dts` | Best source for a full decompile |
| `resource` / `boot` / `dtbo` partition images | Backup needed | Phase 2 | Rockchip packs DTBs in a `resource` image (RSCE format) or in boot v2+ `dtb` section |

## Live device tree of this unit (E5, 2026-12-21)

Source: the full `/sys/firmware/devicetree/base` read without root over ADB (4,559 entries), then decompiled with `dtc -I fs`. It is the running kernel's view after U-Boot fixups, so it is the best non-root source. The raw tree and DTS stay private in `backups/` (they contain the serial number and MAC). Values below are CONFIRMED as DT content. Whether hardware is fitted and working is noted separately.

GPIO notation: `GPIOn_Xm` with active high (H) or active low (L).

| Area | Stock DT value | Notes for the NEXUS DT |
|---|---|---|
| Model / compatible | "Rockchip RK3566 BOX DEMO V10 ANDROID Board", `rockchip,rk3566-box-demo-v10`, `rockchip,rk3566` | Use our own model string |
| Memory (`/memory`) | 0x0020_0000 +130 MiB, 0x0940_0000 +3.605 GiB, 0x1_0000_0000 +2 GiB; top of DRAM 0x1_8000_0000 = **6 GiB** | Resolves the RAM conflict in favour of 6 GiB (see HARDWARE_INVENTORY) |
| Reserved memory | CMA 8 MiB at 0x1000_0000 (inactive); rknpu pool 512 MiB (**disabled**, explains the NPU probe failure K9); drm-logo at 0xEDF0_0000; drm-cubic-lut at 0xEFF0_0000; ramoops at 0x11_0000, 960 KiB | Keep ramoops (crash logs) |
| PMIC | **None**. No RK809/RK817 or I2C DCDC | Simple power tree |
| vdd_cpu | pwm-regulator (`pwm@fdd70000`), 0.80–1.20 V | Copy exactly; never raise limits |
| vdd_logic | pwm-regulator (`pwm@fdd70010`), 0.80–1.10 V | Copy exactly |
| vdd_fixed 0.95 V | Feeds GPU, NPU and DMC center | GPU and DDR cannot scale voltage |
| Other rails | dc_12v → vcc5v0_sys, vcc3v3_sys, vcc_3v3, vcc_1v8, vcc2v5-sys; vccio_sd 1.8/3.3 V (GPIO0_B6); vcc3v3_sd (GPIO0_A5); vcc5v0_host (GPIO0_A6, active high); vcc5v0_otg (GPIO0_C6, active high); vcc_camera (GPIO0_C5) | |
| IO domains | pmuio1/2 3.3 V; vccio1, 4, 6 1.8 V; vccio3, 5, 7 3.3 V | **Wrong IO-domain voltage can damage the SoC.** Copy exactly |
| CPU OPP | 408, 600, 816, 1104 MHz @ 0.825 V; 1416 @ 0.90; 1608 @ 0.975; 1800 @ 1.05 V | Stock maximum is 1.8 GHz; no overclock. Re-verified against `stock-live.dts` `cpu0-opp-table` 2026-12-21 |
| GPU OPP (table next to the GPU node) | 200, 300, 400, 600 MHz @ 0.825 V; 700 MHz @ 0.90 V; rail is fixed 0.95 V | Confirm table ownership against the DTB in Phase 2 |
| DMC | 324, 528, 780, 920 MHz; `auto-freq-en = 0` | DDR scaling follows system state, not load. Live `/sys/class/devfreq/dmc/available_frequencies` matches (CONFIRMED) |
| Thermal | soc trips 70, 85 and 115 °C; tsadc hardware shutdown 120 °C; cooling-map details to read from the DTB | Keep. Trips re-verified against `stock-live.dts` (0x11170, 0x14c08, 0x1c138 m°C) |
| eMMC | `sdhci@fe310000`, 8-bit, non-removable; no HS200/HS400 property in the live DT (kernel reports HS200) | |
| microSD | `dwmmc@fe2b0000`, 4-bit, 50 MHz max, SD high-speed only (no UHS) | Slot REPORTED by maintainers |
| Wi-Fi | `dwmmc@fe2c0000` (sdmmc1) SDIO 4-bit 150 MHz, non-removable; pwrseq reset GPIO2_B1 L; 32 kHz clock on GPIO2_C6; host-wake GPIO2_B2 H; `wifi_chip_type = "ap6398s"` (wrong, chip is RTL8821CS) | Set chip type correctly |
| Bluetooth | uart1 (`serial@fe650000`, m0 pins GPIO2_B3–B6); reset GPIO2_B7 H, wake GPIO2_C1 H, host-wake GPIO2_C0 H | |
| Ethernet | `gmac1` RGMII, tx_delay 0x4f, rx_delay 0x2d, reset GPIO4_C2 L (20 ms / 100 ms), external 125 MHz clock in, PHY at MDIO 0; gmac0 absent | Delays must be copied for gigabit |
| USB OTG | `dwc3@fcc00000` dr_mode **otg**, high-speed only (USB 2), VBUS GPIO0_C6 | Wired to the normal (non-blue) USB 2.0 port (E5 port test), so that is the MaskROM/recovery port |
| USB host | `dwc3@fd000000` dr_mode host, USB 3 via combphy1 (`fe830000`), VBUS GPIO0_A6 | |
| USB 2 host | EHCI/OHCI `fd800000` and `fd880000` on usb2phy1 | |
| HDMI | `hdmi@fe0a0000` with CEC (hdmitxm0-cec pin group) | VOP port and HPD details to read from the DTB in Phase 2 |
| Boot display | U-Boot/kernel logo 1280×720, 24 bpp, centered; overscan 100 on all sides | |
| Audio | hdmi-sound (i2s0_8ch → HDMI), spdif-sound (`spdif@fe460000`); i2s1 enabled but unused | Disable i2s1 |
| IR | `pwm@fe700030` (PWM15, GPIO4_C3) remotectl; 13 remote code tables (several vendor remotes) | Keep only our remote's table plus a generic one |
| Front display | vendor `skykirin-ht1628`, bit-banged on GPIO3_B3 (data), GPIO3_B4 (cs), GPIO3_A2 (clk) | Needs a vendor driver or a small new driver |
| LEDs | `gpio-leds`: ir-led GPIO4_C5, work-led GPIO0_C3 | |
| I2C | i2c3 with `hym8563@51` (not responding, K7); demo camera nodes present but disabled | Remove the camera nodes |
| Keys | `adc-keys` on saradc: vol-up (KEY_VOLUMEUP, ≈0 V) and vol-down; no gpio-keys | The reset button is the recovery key and holding it at power-on enters loader mode — **CONFIRMED** 2026-12-28: an operator held reset, connected USB to the port next to it, and RKDevTool reported a Loader device with working reads. This tree still cannot say which ADC channel the button is on; that part stays INFERRED |
| Debug UART | `fiq-debugger` on uart2, 1,500,000 baud | Matches the UART plan |
| Video | `mpp-srv`, `rkvdec` (rkvdec2), `vdpu` v2, `rkvenc`, `jpegd`, `iep` v2, `rga2` all okay | |
| NPU | `npu@` okay but its memory region is disabled | Disable the NPU in NEXUS (unused; its 512 MiB reservation is already disabled) |
| Watchdog | `snps,dw-wdt` okay | |

## Rule

A new DTS for this board is derived node-by-node from the stock DTB plus evidence, not copied from another RK3566 board. Upstream reference DTS files (e.g. `rk3566-quartz64-a.dts`, `rk3566-box-demo.dts`) are used only to learn binding syntax.
