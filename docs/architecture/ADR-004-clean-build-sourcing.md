# ADR-004: Clean build from the best upstream parts; stock software is reference only

- Status: **Accepted (direction), 2026-12-21.** Component choices below are candidates until each one is tested on this unit.
- Deciders: NEXUS TV OS maintainers.

## Context

Project direction (2026-12-21): the stock box was analysed only to learn exactly what hardware it has. The stock bootloader, kernel, vendor partition and apps are assumed buggy and insecure (R26, R22, R23) and are **not reused**. NEXUS is assembled from the best maintained open projects plus only those vendor binaries that have no open replacement.

Hardware facts used: `docs/hardware/HARDWARE_INVENTORY.md` and `DEVICE_TREE_ANALYSIS.md` (E4, E5).

## Rules

1. **Stock is a reference, never a source.** We copy facts (GPIO numbers, voltages, delays, partition sizes), never stock binaries, DTBs or configs.
2. **Prefer open source; accept a binary only where no open part exists**, and record it in `vendor/firmware-inventory/` with source, version, SHA-256 and licence.
3. **Every part is pinned by commit** in `docs/research/SOURCES.md` and reviewed before use ([Engineering policy: external sources](../project/ENGINEERING_POLICY.md#7-external-sources)).
4. **Licence first.** A repo without a licence is read for ideas only; its code is not copied.
5. **Nothing is claimed working until tested on this unit.**

## Component plan

| Layer | Stock (dropped) | NEXUS candidate | Why | Binary left |
|---|---|---|---|---|
| DDR init (TPL) | Vendor 2021 blob | Rockchip `rkbin` `rk3568_ddr_*_v1.26` (RK3566/RK3568) | No open DDR init exists for RK356x; newest release fixes capacity and type detection bugs | Yes (unavoidable) |
| BL31 (secure monitor) | Vendor TF-A blob | **Open-source TF-A**, `PLAT=rk3568` (upstream supports RK3566/RK3568) | Source we can audit and patch | No |
| BL32 (TEE) | OP-TEE 3.6 (2019) | Upstream OP-TEE, or rkbin `rk3568_bl32_v2.18` if keystore needs it | 3.6 is years out of date | Maybe |
| Bootloader | Vendor U-Boot | Rockchip U-Boot from the Android 14 SDK first; mainline U-Boot as a later step | Rockchip U-Boot knows Android boot images and the existing layout | No |
| Kernel | 4.19.172 | Rockchip 6.1 + ACK `android14-6.1` LTS (D11) | Supported to 2029-07 | No |
| Device tree | Demo DT with leftovers | Our own `rk3566-nexus-x88pro.dts` written from E5 facts | Removes cameras, wrong Wi-Fi type, unused nodes | No |
| GPU | Mali blob for kbase on 4.19 | Track A: Rockchip Mali blob matching 6.1 kbase. Track B: **Mesa Panfrost + drm_hwcomposer + minigbm** | Track B is fully open and already runs Android 17 on an RK3566 (see evidence) | A: yes, B: no |
| Video decode | OMX on MPP | Rockchip Codec2 (`c2.rk.*`) on MPP, built from source | Codec2 is required by modern Android | No (MPP is source) |
| Wi-Fi | Vendor `8821cs.ko` | Upstream **rtw88** `rtw88_8821cs` (SDIO), or the Realtek vendor driver if rtw88 is unstable | rtw88 is in mainline; known SDIO crash on 6.1 to check (lwfinger/rtw88 #288) | Firmware only |
| Bluetooth | rtkbt userspace | Kernel `hci_uart` + `btrtl` with AOSP BT stack | Standard path | Firmware only |
| Android | Android 11 userdebug, spoofed Pixel fingerprint | **LineageOS ATV** (`lineage-24.0` = Android 17), with AOSP as fallback | Maintained TV base, monthly security merges, Updater app already in it | No |
| Updates | Adups FOTA, RKUpdateService | LineageOS Updater + our signed OTA (ADR-002) | Project requirement A | No |
| Maintenance | none | SD Maid SE fork (ADR-003) | Project requirement B | No |

## Evidence that this path works on RK3566 (REPORTED, not tested here)

- `mateusseiboth/android_device_hy300_rk3566` (HEAD `3c557ac5`, checked 2026-12-21): LineageOS 24.0 (Android 17) TV build for an RK3566 projector on an ACK 6.1 kernel. It reports Panfrost GPU (GLES 3.1), drm_hwcomposer, minigbm, Rockchip Codec2 on MPP built from source, booting on the stock U-Boot with boot image header v2, non-A/B. It found that the stock U-Boot needs a special header ID and a resource image. Different board (AIC8800 Wi-Fi, LVDS panel), so only the method transfers. **Licence not yet checked: read only, no copying** until confirmed.
- Rockchip `rkbin` (HEAD `3e288fe8`), TF-A (HEAD `87cc2300`), LineageOS `android_device_lineage_atv` (HEAD `1f347f95`), LineageOS Updater (HEAD `c5f34c1f`), rtw88 (HEAD `f1dd7c3a`) all reachable 2026-12-21.

## Consequences

- **ADR-001 is updated in spirit:** the Android base becomes LineageOS ATV on the 6.1 kernel, and an open GPU stack (Panfrost) is now a real option, not only research. ADR-001 gets a revision once T28 is done.
- Panfrost trade-off: GLES 3.1 instead of 3.2 and an immature Vulkan. Games and apps needing GLES 3.2/Vulkan may fail. The vendor Mali track stays open for "high graphics"; we pick by measured results on this box.
- Bootloader replacement still follows [Engineering policy: device safety](../project/ENGINEERING_POLICY.md#1-device-safety): not before a verified backup and a tested MaskROM restore.

## Open tasks

| Task | What |
|---|---|
| T28 | Study HY300 tree method (boot header ID, resource image, Panfrost, Codec2 patches), check its licence |
| T29 | Pick GPU track by test: Panfrost vs Mali blob on this unit |
| T30 | rtw88 8821CS SDIO stability on 6.1 (issue #288) vs Realtek vendor driver |
| T31 | Open TF-A + rkbin v1.26 DDR as the future boot chain (after T15 MaskROM restore is proven) |

## RAM type support (2026-12-21)

Question: can NEXUS support DDR3, DDR4 and LPDDR (LPDDR3/LPDDR4/LPDDR4X).

- Memory type matters only in the **DDR init blob** (first boot stage). Kernel, Android and apps do not care which type it is.
- RK3566's memory controller supports DDR3, DDR4, LPDDR3 and LPDDR4/4X. Rockchip's `rk3568_ddr_*` blob (used for RK3566 too) detects the fitted type and size at power-on; v1.25/v1.26 fixed type and capacity detection bugs (rkbin `doc/release/RK3568_EN.md`).
- So the boot chain can be built with one blob that handles all types. **Corrected 2026-12-28**: this text previously said only DDR3 could ever be present on this box. That is wrong. The unit's own DDR init carries a four-entry table (`LPDDR2`/`LPDDR3`/`LPDDR4`/`LPDDR4X`) and fails with `unsupported dram type` for anything else, and the unit boots with it, so its memory is one of those four and DDR3/DDR4 are excluded (`EVIDENCE_LOG.md`, 2026-12-28). Which of the four it is remains unknown without a DDR banner, and the other three stay NOT TESTED because they cannot be fitted here.
- Until a new boot chain is proven (T15, T31), NEXUS keeps the stock DDR init, which already works with this unit's LPDDR memory.

## Rewrite policy (2026-12-21, D17)

Policy: evaluate the implementation language and available engineering tools for every part of the project. If a new or existing part needs stronger safety, responsiveness or performance, use the safest suitable language, such as Rust, without forcing unnecessary changes to the kernel, bootloader or platform ABI.

How we apply it:

1. **Review every part**: before implementation or refactoring, compare Rust, C++, Kotlin, Java, Python and shell against ABI compatibility, latency, memory, toolchain, security, licensing and maintenance requirements.
2. **Rust is the first choice for suitable new code** where the toolchain supports it: our own Android services and daemons (AOSP builds Rust natively), the updater helper, the maintenance app's native parts, security-sensitive parsers and host tools. It is a candidate for refactoring existing code when there is evidence of a security, reliability or measured performance benefit.
3. **Limits today (to recheck per layer):**
   - DDR init is a closed Rockchip binary. It cannot be rewritten; there is no public spec of the RK3566 memory controller training.
   - Kernel 6.1 has only basic Rust support and no Rust driver APIs for SDIO, DRM or sound. Rust kernel drivers become realistic on a newer kernel (6.12+), which Rockchip also ships (`develop-6.12`). Revisit when moving kernel.
   - U-Boot and TF-A are C with no Rust support for RK3566. Instead we cut them down to the minimum (drop unused drivers and commands), enable their hardening options, and fuzz-test the parts that read outside data (boot image parsing, USB, network).
4. **A rewrite replaces the original only after it passes the same tests on this unit**, so we never trade a working part for an untested one.
