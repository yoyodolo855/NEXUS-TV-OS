# Boot Chain Analysis: RK3566

Status: **Generic RK3566 chain documented; this board's binaries are UNKNOWN.**

## Generic RK3566 boot flow (documented by Rockchip)

| Stage | What it is | Open source? | Where it lives | This board |
|---|---|---|---|---|
| BootROM | Mask ROM inside the SoC, cannot be changed | No (immutable) | SoC | n/a |
| MaskROM mode | BootROM USB download mode (VID:PID `2207:350a` for RK3566) when no valid loader is found or eMMC is bypassed | n/a | SoC | NOT TESTED |
| DDR init (TPL) | Trains DRAM. Rockchip binary `rk3566_ddr_*.bin` matched to DRAM type + frequency | **No**, binary only (rkbin) | idblock on eMMC (sector 64) | UNKNOWN version |
| SPL / miniloader | Loads next stages; Rockchip `rk356x_spl_*.bin` or U-Boot SPL | U-Boot SPL is open; Rockchip miniloader is binary | idblock | UNKNOWN |
| BL31 (TF-A) | EL3 runtime: PSCI, power, SMC | Upstream TF-A supports RK3568/RK3566; Rockchip ships binary `rk3568_bl31_*.elf` | `uboot`/`trust` FIT image | UNKNOWN |
| BL32 (OP-TEE) | Secure OS for keystore/DRM (optional) | Upstream OP-TEE has RK3568 support; Rockchip ships binary `rk3568_bl32_*.bin` | FIT image | UNKNOWN |
| U-Boot proper | Loads kernel, DTB, handles AVB, fastboot/rockusb | Yes: Rockchip `next-dev` and upstream U-Boot | `uboot` partition | UNKNOWN |
| Android boot image | Kernel + ramdisk (+ DTB) | Yes | `boot` / `vendor_boot` / `init_boot` | UNKNOWN header version |

Note: the newest rkbin RK3566 release notes (master at `3e288fe814e0`, checked 2026-12-18) list several DDR blobs for different DRAM types and board templates (LPDDR4/4X mixed-mode v1.26, LP3 2x178ball v1.25, DDR3/LP3/DDR4/LP4 test bins v1.24). **The correct blob depends on this board's DRAM, which is UNKNOWN.**

## What we need from this board

| Question | How | Status |
|---|---|---|
| DDR blob version and DRAM type | UART boot log banner (`DDR Version ... LPDDR4 ...`) | NOT TESTED |
| SPL/miniloader vs U-Boot SPL | UART log, idblock dump (Phase 2) | NOT TESTED |
| TF-A and OP-TEE versions | UART log, `uboot`/`trust` partition backup | NOT TESTED |
| U-Boot version | `ro.bootloader`, UART log | NOT TESTED |
| Fastboot available? | UART log / `adb reboot bootloader` **(needs approval: reboots box)** | NOT TESTED |
| AVB enforced? | `ro.boot.verifiedbootstate`, `vbmeta` presence | NOT TESTED |
| Secure-boot fuse burned? | UART log; Rockchip SecureBootTool not to be used | UNKNOWN, may not be determinable safely |
| MaskROM entry method (button, shorting pads, or `reboot loader`) | Board photo; hands-on test **(needs maintainer approval)** | NOT TESTED |

## Recovery path (why MaskROM matters)

MaskROM is in the immutable BootROM, so it is the last-resort recovery if eMMC contents are damaged. It only helps if we have: (1) a loader binary that matches this board's DRAM, (2) a verified full backup, (3) a tested restore procedure. Until all three exist, no bootloader partition is touched.

## Candidate long-term chain (Phase 4 decision, not decided)

| Option | Pros | Cons |
|---|---|---|
| Keep stock chain, replace only boot/vendor_boot | Lowest risk | Old U-Boot, unknown AVB behaviour |
| Rockchip `next-dev` U-Boot + rkbin DDR/BL31/BL32 | Matches Rockchip Android SDK; Android AVB/fastboot support | Downstream tree |
| Upstream U-Boot + upstream TF-A + rkbin DDR only | Maintained, auditable | Android/AVB/display integration for this board unproven |
