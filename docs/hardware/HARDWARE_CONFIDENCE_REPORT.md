# Hardware Confidence Report

Confidence levels: **CONFIRMED** · **REPORTED** · **INFERRED** · **UNKNOWN** · **CONFLICTING** (`docs/project/ENGINEERING_POLICY.md`).

Date: 2026-12-20 · Evidence: inventory E4 (non-root, 41 sections), maintainer ADB diagnostics (E1, E2), seller page (S1). Full inventory runs: **1** (non-root).

| Area | Confidence | Blocking? | What would raise it |
|---|---|---|---|
| SoC = RK3566, 4 × A55 1.8 GHz | CONFIRMED | No | |
| RAM size | **6 GiB INFERRED (strong)**: live DT `/memory` ends at 6 GiB, kernel map agrees; MemTotal 7.5 GiB is falsified | No for Phase 2 | Chip photo or UART DDR banner |
| DRAM type | **DDR3/DDR4 ruled out; one of LPDDR2/3/4/4X remains** (measured 2026-12-28). The unit's own loader carries a contiguous four-entry name table `LPDDR2`/`LPDDR3`/`LPDDR4`/`LPDDR4X` and the error string `unsupported dram type`, so it selects the type at runtime from that set. The unit boots with this loader, so its DRAM is one of those four. The maintainers' `DDR3` is contradicted rather than merely unconfirmed | **Reduced: no longer blocks loader or recovery work**, because the unit's own loader is type-agnostic at build time | UART banner, chip markings |
| eMMC (Kioxia 128 GB, 116 GiB, eMMC 5.1, healthy) | CONFIRMED | No | |
| Partition layout (GPT, 15 partitions, non-A/B, dynamic) | CONFIRMED | No | Pre-partition area read in Phase 2 |
| Bootloader / AVB state (unlocked, orange) | CONFIRMED | No | U-Boot version via UART |
| Secure-boot fuses | UNKNOWN | Yes (signing design) | UART log |
| PCB model / revision | UNKNOWN | Yes (DT) | Board photo |
| Wi-Fi RTL8821CS (SDIO) | CONFIRMED | No | |
| Bluetooth Realtek H5 on ttyS1 | CONFIRMED | No | |
| Ethernet RTL8211F | CONFIRMED | No | Link test |
| Audio HDMI I2S + SPDIF | CONFIRMED (hardware); passthrough UNKNOWN | No | Passthrough test |
| USB controllers | CONFIRMED; physical port mapping UNKNOWN | **Yes, MaskROM backup (T19)** | Plug a USB stick into each port and re-runs the `usb` section |
| GPU / display / HDR10 + HLG | CONFIRMED | No | |
| Video decode (HEVC/VP9 4K60, AVC 4K30, no AV1) | CONFIRMED (declared by codec list); playback NOT TESTED | No | Playback tests |
| Widevine level | UNKNOWN | No | DRM info app |
| Kernel 4.19.172 + config | CONFIRMED | No | |
| SELinux permissive, ADB open | CONFIRMED | No (baseline fact) | |
| RTC HYM8563 | CONFIRMED present in DT, not responding | No | |
| PMIC / regulators | No PMIC; PWM vdd_cpu/vdd_logic, fixed 0.95 V GPU/NPU/DDR (CONFIRMED as DT content, E5) | Yes (DT) | Done for DT purposes |
| Thermal trips 70/85/115 °C | CONFIRMED | No | Load test |

## Conclusion

Phase 2 (backup) inputs are now available: partition layout, eMMC size, non-A/B state and bootloader state. The remaining Phase 2 blocker is identifying the OTG port for MaskROM (T19). Phase 4 still needs DRAM type, PCB identity and the stock DTB.
