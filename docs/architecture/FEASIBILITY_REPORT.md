# Feasibility report (initial, 2026-12-18)

This is a desk study. **No result here has been tested on the device.**

## Available now

- AOSP `android17-qpr2-release` source (pinned in `docs/research/SOURCES.md`).
- Android Common Kernels 6.1 / 6.12 / 6.18; Rockchip BSP 5.10 / 6.1 / 6.6 source.
- Rockchip U-Boot `next-dev`, upstream U-Boot with RK3566/RK3568 support, TF-A, OP-TEE.
- Rockchip MPP userspace source; rkdeveloptool for MaskROM access.
- Mainline RTL8821CS Wi-Fi (rtw88) and Realtek BT (btrtl/hci_uart) drivers.

## Needs modification

- Device tree for this exact PCB (derived from the stock DTB).
- Kernel config and patch series for the selected kernel.
- AOSP device product (`device/nexus/rk3566_x88pro/`), SELinux policy, fstab, init scripts.
- Graphics HAL integration (gralloc + HWC) for the selected GPU stack.
- Codec2 integration of MPP for hardware decode.

## Needs new or ported drivers

- If the final kernel is ACK 6.12/6.18: Rockchip VOP2/HDMI, RGA, MPP service, Mali kbase as vendor modules.
- Any vendor userspace that still uses ION must move to DMA-BUF heaps (Android 17 requirement).

## Depends on proprietary binaries

| Binary | Needed for | Replaceable? |
|---|---|---|
| DDR init (`rk3566_ddr_*.bin`) | Booting at all | **No** open replacement |
| SPL/miniloader, BL31, BL32 (rkbin) | Boot chain | BL31/BL32 partly (upstream TF-A/OP-TEE), SPL via U-Boot TPL+DDR blob |
| Mali userspace (`libGLES_mali.so`) | GPU on Android | Panfrost possible but unproven on Android |
| Realtek Wi-Fi/BT firmware | Connectivity | No (firmware), but redistributable via linux-firmware terms |
| Widevine, GMS/Play Store | DRM, Play Store | Requires Google licence; not shipped |

## Can use upstream

U-Boot proper (candidate), TF-A BL31 (candidate), OP-TEE (candidate), rtw88 Wi-Fi, BT stack, RTC, Ethernet, USB, thermal, eMMC.

## Uncertain

- Exact board, DRAM type and Wi-Fi module (inventory pending).
- Whether the bootloader enforces AVB and supports rollback protection (RPMB/OP-TEE).
- Whether a Mali kbase + userspace pair exists that supports Android 17 and our kernel without ION.
- Whether Rockchip `develop-6.1`/`6.6` fully support RK3566 TV features (HDMI CEC, IR, audio).
- Play Store: an individual project cannot obtain GMS certification in practice. The OS will be built GMS-ready but ships without Google apps.

## Recommended path (to be confirmed in Phase 3)

1. Phase 2: full verified backup of our box.
2. Intermediate target: Android 16/17 on Rockchip `develop-6.1` (KMI `android14-6.1`), which is supported by Android 17 and closest to Rockchip's tested drivers.
3. Then evaluate moving to `android16-6.12` / `android17-6.18` if Rockchip drivers can be carried as vendor modules.
