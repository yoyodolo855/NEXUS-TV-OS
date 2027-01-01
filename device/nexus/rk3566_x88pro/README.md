# device/nexus/rk3566_x88pro

AOSP device configuration for the NEXUS TV OS on the X88 Pro 20 (RK3566).

## Current status (2027-01-01)

- **ADR-009 accepted:** the upgraded build VM (64 GB class RAM, sufficient disk) is
  the build host; the Android platform direction continues and Phase 5 is unblocked.
- **Hardware boot proven:** the script-built 6.1 diagnostic kernel with our 6.1 DTB
  reaches PID 1 over UART2 on the unit; the root cause of earlier loader failures was
  the missing boot-image header SHA-1 recomputation (fixed).
- **Hardened kernel + modules ready:** `6.1.172-nexus-x88-test` built with all pinned
  hardening options; matching RTL8821CS modules pass the ABI check and the SDIO card
  enumerates under 6.1.

Remaining work is the board product: product/BoardConfig makefiles, prebuilt
kernel+DTB and boot/initramfs packaging with the fixed header id, reviewed vendor
HAL/firmware integration, and hardware validation of display, GPU, remote and Wi-Fi.

## Contents

| Path | Status |
|---|---|
| `dts/rk3566-nexus-x88pro.dts` | Board device tree, DRAFT. Compile PASS (2026-12-21), boot NOT TESTED. Do not flash. Notes: `docs/hardware/NEXUS_DT_NOTES.md` |
| `diagnostic/init.c` | Minimal Phase 4 host/emulator PID 1 probe; not an Android init or product init implementation |

## Work that can proceed without the box

- Research and pin source manifests, compare VINTF/HAL interfaces, audit licenses and prepare product makefiles with every hardware assumption marked unresolved.
- Compile standalone apps and navigation logic against pinned public Android APIs; the [launcher](../../../launcher/README.md) has host-tested focus/catalog logic and an unsigned API 34 Leanback APK.
- Add host-side checks for image size, package contents, permissions, boot layouts and kernel/module ABI.

## Gates still requiring external prerequisites

- Vendor graphics, media, Bluetooth, Wi-Fi driver/runtime behavior and board-init need source/licensing review and physical runtime evidence on the unit.
- Do not register a default HOME handler, create release images or claim Android compatibility until the product and boot/recovery gates pass.

To build it, copy the file into a kernel tree's `arch/arm64/boot/dts/rockchip/` and add it to the Makefile there, or compile it outside the tree with `cpp` + `dtc` and the tree's include paths (method in `NEXUS_DT_NOTES.md`).
