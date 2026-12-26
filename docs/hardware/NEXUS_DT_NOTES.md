# NEXUS device tree notes (`rk3566-nexus-x88pro.dts`)

Source file: `device/nexus/rk3566_x88pro/dts/rk3566-nexus-x88pro.dts`.

**Status: DRAFT. Compiled: PASS. Booted: NOT TESTED. Must not be flashed.**

2026-12-25: the compiled DTB (`96838dc9f11fa99d1511eea7db5f912b7bb97282ae60dc2471e8761283a00568`,
158,427 bytes) adds the live three-bank `/memory`, drm-logo/LUT reserved
ranges and `supports-emmc`, and checks inherited console, alias, ramoops/CMA
and OTG quirk values. See
[LIVE_DT_RECONCILIATION.md](../recovery/LIVE_DT_RECONCILIATION.md).

2026-12-24: the compiled DTB (`bfc3942e81a016516a1f720d59fb8ec9233ae8ba86ae1c767933188904322144`)
passed the E6 serial1, GPIO2, Bluetooth and Wi-Fi checks. The E6 live tree
maps Wi-Fi host wake to GPIO2 offset 10 flags 0 and SDIO reset to offset 9
flags 1. The host tests reject altered reset polarity, wake line or UART alias.
These checks use the existing dtc/fdtget tools and fixed-size shell comparisons;
there is no new target dependency. Resolve electrical behavior independently.

## How it was written

- It is written for NEXUS. It is not a copy of the stock DTB and not a copy of the Rockchip box-demo board files.
- Board values come from the stock live DT of this unit (E5, see `DEVICE_TREE_ANALYSIS.md`). Each value is tagged in a comment:
  - `[E5]`: read from this unit.
  - `[SOC]`: kept from the SoC dtsi.
  - `[NX]`: a NEXUS decision, explained below.
- It includes only the SoC files `rk3566.dtsi` and `rk3568-android.dtsi` from the kernel tree (Hardkernel `rk35_14.0.0_master`, see `docs/kernel/KERNEL_EVALUATION.md`).
- **The box-demo board files are not included on purpose.** `rk3566-box-demo-v10.dtsi` sets every IO domain to 3.3 V. This board uses 1.8 V on vccio1, vccio4 and vccio6 (E5). A wrong IO-domain voltage can damage the SoC.

## Compile check (2026-12-21, build server)

- Tools: `cpp` + `dtc` 1.7.0 with `-@` (keeps symbols for overlays). A build script on the build server. The kernel tree is not modified.
- Result: **PASS**. Exit 0. The output DTB is 158,305 bytes.
- dtc warnings: 16. All 16 come from the SoC dtsi files and none from the NEXUS file. The Rockchip box-demo DTS gives 17 warnings with the same command.
- The DTB was decompiled and compared with the stock live DT:

| Check | Result |
|---|---|
| IO domains: pmuio1/2, vccio3/5/7 on the 3.3 V rail; vccio1/4/6 on the 1.8 V rail | PASS (same as stock) |
| gmac1 `tx_delay` 0x4f, `rx_delay` 0x2d | PASS |
| SDIO and eMMC settings, Wi-Fi 150 MHz | PASS |
| tsadc hardware shutdown 120 °C | PASS |
| Only one node enabled that is off on stock (`vendor-storage`, RAM vendor storage from `rk3568-android.dtsi`) | Expected |

## Nodes that differ from stock, and why

| Stock node (enabled on stock) | NEXUS | Reason |
|---|---|---|
| `dmc` (DDR frequency scaling) | Disabled | The 6.1 SoC dtsi only has a 1560 MHz LPDDR4 point. Stock DDR runs 324–920 MHz. RAM type is DDR3 (REPORTED). DDR stays at the rate the loader trained until a table is proven on this board |
| `npu`, `bus-npu`, `rknpu` IOMMU | Disabled | Unused. Its 512 MiB memory pool was already disabled on stock (K9) |
| `rkisp`, `rkisp-vir0`, MIPI D-PHYs, `i2c2` (camera bus), camera regulator | Disabled / removed | The box has no camera |
| `i2c3` + HYM8563 RTC | Disabled | The chip does not answer (K7) |
| `combphy2` (`phy@fe840000`) | Disabled | It serves SATA2/PCIe2; neither is wired on a TV box (INFERRED, to verify on first boot) |
| `sfc` (SPI NAND controller) | Disabled | The box boots from eMMC |
| `i2s1` | Disabled | No analog codec |
| `skykirin-ht1628` front display | Removed | Vendor driver only. A small new driver is a D17 (Rust-first) candidate |
| IR remote tables (13 on stock) | 1 kept (Rockchip reference remote 0x4040) | Q-DT1: capture the test unit's remote code and add its table |
| `wifi_chip_type = "ap6398s"` | `"rtl8821cs"` | This unit has an RTL8821CS (CONFIRMED). The Wi-Fi driver binds by SDIO ID, so other variants still work (ADR-005) |
| `hdmi-sound`, `spdif-sound`, `wireless-*`, `vdd-cpu`, `vdd-logic` | Present, no `status` line | Nodes without `status` are enabled by default; the compare script counts only explicit `status = "okay"` |

Kept from the SoC dtsi instead of stock:
- **CPU OPPs:** The SoC table is binned per chip (leakage and PVTM select L0–L3 voltages) and its maximum is 1.8 GHz, the same top speed as stock. The stock table used lower fixed voltages (0.825–1.05 V). Which is right for this chip's bin is NOT TESTED; check it on first boot by reading `/sys/kernel/debug/opp` or the cpufreq voltage.
- **GPU OPPs:** The SoC table up to 700 MHz. The 800 MHz point is deleted because the GPU rail is fixed at 0.95 V.
- **Thermal:** The first trip point is set to 70 °C as on stock; the SoC default is 75 °C.

## Open questions

- **Q-DT1:** The test unit's remote control code is UNKNOWN. Read it with a read-only `getevent` capture on the stock system.
- **Q-DT2:** Does anything other than the camera use GPIO0_C5 (stock `vcc_camera`, always on)? If a peripheral fails on first boot, restore this regulator first.
- **Q-DT3:** Is the CPU voltage table right for this chip's bin? See above.
- **Q-DT4:** Multi-variant (ADR-005): AP6255/AP6398S boards need the Broadcom `brcmfmac` path. The rfkill glue reads `wifi_chip_type`. Check whether one DT can serve both chip families, or whether a DT overlay per Wi-Fi family is needed.

## Next step

Use the [out-of-tree compiler and checks](../../scripts/build/README.md). Resolve [stock DTB selection](BOOT_CHAIN_ANALYSIS.md#stock-boot-image-layout-2026-12-24-offline) and verify a recovery path before proposing a RAM-only test with maintainer approval and observable boot output. Writing the recovery partition is a separate WRITE operation.
