# Boot Chain Analysis: RK3566

Status: **Stock boot image layout confirmed. Early loader versions and runtime DTB selection remain unknown.**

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
| Android boot image | Kernel + ramdisk (+ DTB) | Yes | `boot` | Header v2, 2,048-byte pages, two copies of the same DTB |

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

## Stock boot image layout (2026-12-24, offline)

**CONFIRMED** for this unit's 67,108,864-byte `boot` backup. The image SHA-256 matched the [backup record](../recovery/BACKUP_RECORD.md#hashes-raw-uncompressed-images). We decoded the `ANDROID!` header (version 2, header size 1,660, page size 2,048, recovery DTBO size zero), aligned each component to a page and compared each byte range with its unpacked file. Offsets below are absolute bytes from the start of the partition image.

| Component | Offset | Bytes |
|---|---:|---:|
| Kernel | 2,048 | 31,318,024 |
| gzip ramdisk | 31,322,112 | 822,484 |
| `second` (Rockchip `RSCE` resource container) | 32,145,408 | 5,641,728 |
| Header v2 DTB | 37,787,648 | 108,583 |

The resource entry `rk-kernel.dtb` starts 2,048 bytes into `second` (absolute offset 32,147,456). It is byte-identical to the header v2 DTB. Both hash to `faeae011c01e42c7e8e0e3b62950015c30dd313ab2fc36c255bb95ff5d1a5d6b` (SHA-256).

**UNKNOWN:** which copy the installed loader selects and whether it applies overlays. Before a RAM-only trial, verify both locations in the candidate and establish how to identify the active tree at runtime. The offsets above describe this particular stock image; recalculate them for every build. No device command was run for this check.
