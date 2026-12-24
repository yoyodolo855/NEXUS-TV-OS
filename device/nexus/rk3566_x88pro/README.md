# device/nexus/rk3566_x88pro

AOSP device configuration. The source tree and host-side application work can be prepared offline. A buildable board product, vendor integration and bootable Android image remain blocked on hardware evidence, validated recovery, accessible/licensed vendor components and a sufficiently large build host.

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

- A full Android platform build needs at least the documented 64 GB physical RAM and 400 GB free-space baseline; the current VM does not meet it.
- Vendor graphics, media, Bluetooth, Wi-Fi power and board-init behavior need source/licensing review and eventually physical runtime evidence.
- Do not register a default HOME handler, create release images or claim Android compatibility until the product and Phase 4 boot/recovery gates pass.

To build it, copy the file into a kernel tree's `arch/arm64/boot/dts/rockchip/` and add it to the Makefile there, or compile it outside the tree with `cpp` + `dtc` and the tree's include paths (method in `NEXUS_DT_NOTES.md`).
