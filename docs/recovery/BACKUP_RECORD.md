# eMMC backup record (Phase 2, T6)

Date: 2026-12-22 (UTC). Method A from `BACKUP_PLAN.md`: `adb root` on the running stock system, then read-only `dd` streamed over network ADB to a workstation. Maintainer approval: 2026-12-21. Script: `scripts/backup/backup-emmc-adb.sh` (super was read in 128 MiB pieces with the same check). Root was dropped again with `adb unroot` (shell uid 2000 afterwards). Nothing was written to the box.

## Result: PASS (backup taken and verified). Restore: PASS on `misc` only; full restore NOT TESTED.

Checks for every item:
1. The SHA-256 computed on the box equals the SHA-256 of the copy on the host.
2. The size equals the sysfs sector count × 512.
3. Re-read: head, tail, uboot, trust, security, boot, vbmeta, dtbo, misc and recovery were hashed again on the box later. All matched.
4. super (3,263,168,512 bytes): the joined pieces hash to the same value as `sha256sum /dev/block/by-name/super` on the box, checked on the workstation and again on the build server.
5. On the build server, `sha256sum -c` over all 39 compressed files gave 0 failures.

2026-12-24 offline recheck: PASS. All 39 compressed archives matched `FILES.sha256`. Streaming decompression on the server reproduced all 18 sizes and SHA-256 values below, including `super` assembled in memory from 22 contiguous pieces in offset order. No device access or restore was performed.

## Where the copy is

- A private folder on the project's build server (chmod 700, files 600), gzip-compressed, about 1.2 GB.
- The workstation copy was deleted after verification on the build server (2026-12-22). Only the manifest and checksums stay in the git-ignored `backups/emmc/`.
- **Single copy risk (accepted):** the build server holds the only copy. See B3.
- Not backed up: `userdata` (user data, about 115 GiB) and RPMB.

## Hashes (raw, uncompressed images)

| Item | Bytes | SHA-256 |
|---|---|---|
| head | 8388608 | `83886cc29765bc85e8866b0783389e82aa0816dfcda9a28f1aab10221a8b28db` |
| tail | 16896 | `74a5a552b9361edc276b9ec68336280dfccc777d585d506e9834fea8e4993503` |
| uboot | 4194304 | `b797a2d68ee7b6ba05cde4cc382354e199cf5d9bec2456a32117a7b3f039998c` |
| trust | 4194304 | `bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8` |
| security | 4194304 | `eabde7f688d869dafb9abbae12da96850114674e72d72ee3a9cb2441fcdb75bb` |
| misc | 4194304 | `c2ab93407bfab2e256943f9e3400c7a806e4b63716061d6ee1c9d6d92fd8e1ee` |
| vbmeta | 1048576 | `76ff77959f2451ee3838de5b2d90a0e21017345cac4f7ce56c9da7a630edc752` |
| dtbo | 4194304 | `59b971b4300092de56164904d6a1747276eb569acfc31c09dda6569aa5c8e57d` |
| boot | 67108864 | `23819e21961248597dfd3fe99c48d5b60687dd248ec9289a4fbf16044602c33a` |
| recovery | 100663296 | `9304fc42b95d17d47f10e4dcb3f885d0f876227a6a25916f830397c8d05caa51` |
| baseparameter | 1048576 | `9c2e2602ed3f77245cd000a44fa8f48b8ed20b4fa494c6e472fc0226ee3e0386` |
| logo | 16777216 | `080acf35a507ac9849cfcba47dc2ad83e01b75663a516279c8b9d243b719643e` |
| metadata | 16777216 | `b51684ecac042da284f92c1eab4275c971a85fa374dc53a4bc9e67e65a47b58c` |
| mmcblk2boot0 | 4194304 | `bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8` |
| mmcblk2boot1 | 4194304 | `bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8` |
| backup | 402653184 | `3201548f7070f0ae5adf2c869b15df99b5f85ca51feda443c1597c130976619a` |
| cache | 402653184 | `f1f8ac774b8609d869576e6afff72fa4042b74a89e3f0247607f6460d494402d` |
| super (whole) | 3263168512 | `0a032f558ffa178cc0de0e311c1da179eae47e95038cddf6ea3478e27c4d7718` |

`head` = sectors 0–16383 (GPT + idblock). `tail` = the last 33 sectors (backup GPT).

## What the backup shows (CONFIRMED from the images)

- **Sector 64 starts with `RKNS`.** That is the Rockchip idblock header (DDR init + SPL loader) at the standard place. It confirms the INFERRED note in `PARTITION_ANALYSIS.md`.
- **The `uboot` partition starts with `d00dfeed` (FIT image).** On RK356x SDKs this FIT normally holds U-Boot plus TF-A BL31 and OP-TEE (INFERRED).
- **`trust`, `mmcblk2boot0` and `mmcblk2boot1` are all zeros.** Their hash equals that of 4 MiB of zeros. So TF-A/OP-TEE are not in `trust` on this box, and the eMMC hardware boot areas are unused.
- super above about 2,432 MiB is empty (zero pieces).

## Decisions and next steps

- **B3 (resolved):** a second copy was considered. By maintainer decision, the build server copy is the designated backup location. The single-copy risk is accepted.
- **Restore test on `misc`: PASS (2026-12-22).** See "Restore test" below.

## Restore test (2026-12-22): PASS

Goal: prove that a saved image can be written back to the eMMC and reads back bit-exact, on a partition where a mistake is harmless. Approved by the maintainers as a WRITE operation.

| Step | Result |
|---|---|
| Fetch `misc.img.gz` from the build server, check archive SHA-256 `5f692ecf…db65` and image SHA-256 `c2ab9340…e1ee` | PASS |
| Image content checked: a bootloader-control block at 0x800 and a stale `boot-recovery` / `--wipe_all` command at 0x4000, written by the factory; rest zeros | CONFIRMED |
| Box state before: Android booted, normal mode, `misc` = `/dev/block/mmcblk2p3`, 4,194,304 bytes | CONFIRMED |
| `adb root`; push image to `/data/local/tmp`; check its SHA-256 on the box | PASS |
| Guards before writing: by-name link resolves to `mmcblk2p3`, size matches, image hash matches | PASS |
| `dd if=image of=/dev/block/mmcblk2p3 bs=4096 conv=fsync` (1024 blocks, 0.07 s) | PASS |
| Read-back after `blockdev --flushbufs` and dropping caches: SHA-256 `c2ab9340…e1ee` | PASS (matches the backup) |
| Clean-up: temporary image deleted, `adb unroot` (shell uid 2000 again) | PASS |

Notes:
- The image written equals the content already on the partition, so the box state did not change. The test proves the write path (permissions, block device, `dd`, flush, read-back) on this unit.
- One `iflag=direct` read-back returned an empty stream (toybox `dd` direct-I/O on this block device). A normal read after flushing gave the correct hash. Use a normal read after `blockdev --flushbufs` for verification.
- No reboot was done. Booting with a restored `boot`/`uboot` is a separate, higher-risk test (NOT TESTED).

## What this backup already answers

This section exists because the same information was re-derived from scratch more than
once. **Before investigating the boot chain, the partition layout or the stock device
tree, read here first and read the images themselves** — the backup is the authoritative
source and it is already on the build server.

Every item below was read directly out of the gzip images in this backup, not inferred
from a datasheet or a vendor page.

### Boot chain

| Component | Value | Where it lives |
|---|---|---|
| U-Boot | `U-Boot 2017.09-gda9cccb-210610 #foxluo` built 2021-08-02, with `aarch64-linux-gnu-gcc (Linaro GCC 6.3-2017.05) 6.3.1` | inside the `uboot` FIT |
| ATF / BL31 | `v2.3():v2.3-134-gc2d509965-dirty`, SCMI over SMCCC | inside the `uboot` FIT |
| OP-TEE | present, same FIT | inside the `uboot` FIT |
| `trust` partition | **4,194,304 bytes of zeros** | its own partition |

The FIT describes itself as "FIT Image with ATF/OP-TEE/U-Boot" and holds two redundant
copies. **A change to ATF therefore means rebuilding and flashing the whole `uboot` FIT,
not the `trust` partition** — flashing `trust` would do nothing.

### Stock boot and recovery images

| | `boot` | `recovery` |
|---|---|---|
| kernel | 31,318,024 at `0x10008000` | same |
| ramdisk | 822,484 | **38,342,727** |
| `second` (resource image) | 5,641,728 | 5,641,728 |
| DTBO | **none** | 623 bytes |
| v2 `dtb` | 108,583 at `0x11f00000` | same |

The stock command line is in the header and reads
`console=ttyFIQ0 … init=/init rootwait ro loop.max_part=7 … buildvariant=userdebug`.

### Device tree

The board's tree is stored twice and the two copies are **byte-identical**: as
`rk-kernel.dtb` inside the `second` resource image, and as the v2 `dtb` block. It is
108,583 bytes and declares `rockchip,rk3566-box-demo-v10`.

### DTBO

`dtbo.img` holds exactly **one overlay with a 559-byte payload**. That is the whole
recovery-mode overlay; it is small enough to decompile and read if its contents ever
matter.

### What the backup cannot answer

- **The stock kernel configuration.** `IKCONFIG` is **not** enabled in this kernel, so no
  `.config` can be extracted from the image. If the vendor's configuration is needed it
  must come from `/proc/config.gz` on a running system, and that has to be checked rather
  than assumed.
- `userdata` and RPMB, as recorded above.

### Restore readiness

Re-verified 2026-12-31: `uboot`, `trust`, `head`, `boot` and `recovery` all match their
`FILES.sha256` entries, and `uboot.img.gz` decompresses to exactly 4,194,304 bytes — the
partition size. The restore path for the boot chain is therefore intact and the images
fit their partitions exactly. **Restore of `boot` or `uboot` has never been tested**;
only `misc` has.
