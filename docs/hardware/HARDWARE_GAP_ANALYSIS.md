# Hardware gap analysis

Date: 2026-12-20 (revised after inventory E4)

"Blocks" names the first phase that cannot start without it. Evidence IDs are defined in `HARDWARE_INVENTORY.md`.

| Area | Known (confidence) | Gap | How to close it (read-only) | Blocks | Workstream |
|---|---|---|---|---|---|
| PCB | DT is Rockchip reference `rk3566-box-demo-v10` (CONFIRMED) | Real board marking, revision, UART header | Board photos | Phase 4 | Hardware |
| Storage | Kioxia 128 GB eMMC 5.1, healthy (CONFIRMED) | None for Phase 2 | | none | Hardware |
| Bootloader | Unlocked, AVB orange, non-A/B (CONFIRMED) | U-Boot version, loader type, eFuse state | UART log | Phase 4 | Bootloader |
| DDR | About 6 GB (CONFLICTING with MemTotal) | Type, frequency table, vendor | UART DDR banner, chip photo | Phase 4 | Hardware, bootloader |
| Partitions | Full GPT layout (CONFIRMED) | Pre-partition area contents | Loader-mode read-only `rl` in Phase 2 (maintainer approval) | none | Bootloader |
| Device tree | Full live DT captured and analysed (E5, 2026-12-21): regulators, GPIOs, OPPs, thermal, reserved memory | Stock DTB file from the resource partition, to compare | Phase 2 backup | Phase 2 | Device tree |
| Wi-Fi / BT | RTL8821CS SDIO + Realtek H5 BT (CONFIRMED) | GPIOs for power/wake | DT props | Phase 4 | Wireless |
| Ethernet | RTL8211F RGMII (CONFIRMED) | Delay values (tx/rx_delay) | DT props | Phase 4 | Wireless |
| Audio | HDMI I2S + SPDIF (CONFIRMED) | Passthrough support | Playback test on stock | Phase 4 | GPU and media |
| Video codecs | Declared codec list (CONFIRMED) | Real playback, Widevine level | Playback tests | Phase 4 | GPU and media |
| USB | Mapped (E5): blue USB 3.0 = host `fd000000`; normal USB 2.0 = OTG `fcc00000` | MaskROM on that port NOT TESTED | First MaskROM entry (T15) | Phase 2 | Bootloader |
| Recovery | Recovery partition exists (CONFIRMED) | MaskROM button/pads | Photos, hands-on check of a reset hole (no flashing) | **Phase 2** | Bootloader |
| PMIC / regulators | No PMIC; PWM + fixed regulators (E5 DT) | Nothing for DT; DRAM type still UNKNOWN | UART DDR banner | Phase 2 | Device tree |
| RTC | HYM8563 node, not responding (CONFIRMED) | Is the chip populated? | Board photo | none | Device tree |

## Summary

- E4 closed storage, partitions, bootloader state, Wi-Fi, BT, Ethernet, codecs and thermal.
- Phase 2 still needs the MaskROM entry method. Candidates: the reset button next to LAN (REPORTED, probably the ADC recovery key, INFERRED) and the normal USB 2.0 port (INFERRED OTG).
- A second run without `--skip-large` gives the live DT properties (`devicetree_props`), which cover most Phase 4 DT gaps without root.
