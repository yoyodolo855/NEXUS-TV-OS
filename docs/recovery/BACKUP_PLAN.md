# Phase 2 backup plan (T6)

Status: **Method A run on 2026-12-22 with maintainer approval: PASS. See `BACKUP_RECORD.md`.** Method B and the restore test (T15) are still plans.
Date: 2026-12-21. Host constraint: development is done without a desktop PC (ADR-005). The tools are an Android workstation with a Linux shell and the remote build server.

## Why a backup comes first

Every later step (RAM boot test, new kernel, new bootloader) can leave the box unbootable. The only last-resort path is MaskROM, and it only helps if we hold a full copy of this box's eMMC start area and partitions. Safety rule 7 in `docs/project/ENGINEERING_POLICY.md` forbids bootloader or DDR changes until this backup exists, has been re-read and checked, and has a tested restore.

## Facts this plan relies on

| Fact | Class | Source |
|---|---|---|
| eMMC `mmcblk2`, 244,277,248 sectors, GPT, non-A/B | CONFIRMED | E4/E5, `PARTITION_ANALYSIS.md` |
| `/dev/block/by-name/*` links for all 15 partitions plus `mmcblk2`, `mmcblk2boot0/1` | CONFIRMED | ADB read 2026-12-21 |
| Block devices are `root:root 0600`; shell user (uid 2000) cannot read them | CONFIRMED | ADB read 2026-12-21 |
| Build is `userdebug` with `ro.debuggable=1` and `ro.adb.secure=0`, so `adb root` should work | INFERRED | E4 getprop; `adb root` NOT TESTED |
| Box has `dd`, `sha256sum` and `gzip` (toybox) | CONFIRMED | ADB `which` 2026-12-21 |
| Workstation free space: about 6 GB | CONFIRMED | `df` 2026-12-21 |
| MaskROM USB ID `2207:350a`; OTG port is the normal USB 2.0 port | REPORTED / INFERRED | `BOOT_CHAIN_ANALYSIS.md`, T19 |

## What to back up

| Part | Size | Priority | Note |
|---|---|---|---|
| Sectors 0–16383 (GPT + idblock: DDR init + SPL) | 8 MiB | Critical | Only part of the whole-disk device; read with `dd count=16384` |
| uboot, trust, security | 4 MiB each | Critical | `security` holds secure storage: private |
| misc, dtbo, vbmeta, boot, recovery, baseparameter, logo, metadata | 202 MiB total | High | `boot` and `recovery` hold the stock kernel and DT (resource) |
| mmcblk2boot0, mmcblk2boot1 | 4 MiB each | High | eMMC hardware boot areas |
| backup, cache | 384 MiB each | Medium/low | Rockchip backup image; cache is optional |
| super | 3,112 MiB | High | Stock system; needed for a full stock restore |
| Last 33 sectors (backup GPT) | 16.5 KiB | High | `dd skip=244277215` |
| userdata | about 112.5 GiB | Optional | Excluded; no guarantee of data preservation or decryption after restore |

Total without userdata: 4,309,664,256 bytes (about 4.014 GiB raw) across the 18 images in `BACKUP_RECORD.md`, counting `super` once. RPMB is excluded.

**Privacy:** the images contain the MAC, the serial number, keys in `security`, and Wi-Fi data in `metadata`. They must never go into git or onto a public service. Keep directories mode 0700 and files mode 0600 outside the public tree. See `BACKUP_RECORD.md` for current custody and single-copy risk.

## Method A (preferred): ADB root on the running stock system

Why: no button, no cable, no PC needed. It uses the existing network ADB link. Reading a block device does not change it. `adb root` only restarts the ADB service as root, and the next reboot undoes it.

Classification (`docs/project/ENGINEERING_POLICY.md`):
- `adb root` is RAM-ONLY and needs approval.
- `dd if=<partition>` to stdout is a READ.
- Nothing is written on the box. Output goes over the network to the workstation.

Steps (run from the workstation after maintainer approval):

1. **Approval 1:** run `adb root`. Expected output: `restarting adbd as root`. After reconnecting, `adb shell id -u` prints `0`. If it prints `adbd cannot run as root in production builds`, stop and use Method B.
2. For each partition `P`, run on the workstation:
   `adb exec-out "dd if=/dev/block/by-name/P bs=1M 2>/dev/null" | gzip > backups/emmc/P.img.gz`
   For the start area: `adb exec-out "dd if=/dev/block/mmcblk2 bs=512 count=16384 2>/dev/null"`.
3. Checksums on both ends: on the box `adb exec-out "sha256sum /dev/block/by-name/P"`, on the workstation `gunzip -c P.img.gz | sha256sum`. The two must match, and the byte count must match `/sys/class/block/<dev>/size × 512`.
4. **Re-read:** read every critical part a second time and compare the hashes. A mismatch means the transfer is unreliable. Stop and report.
5. Copy the folder to the build server (`scp`), check the hashes there, and set `chmod 600`.
6. Run `adb unroot`, or reboot normally, to leave root mode.
7. Write `backups/emmc/MANIFEST.txt` with name, sectors, bytes and SHA-256. Record only the hashes, not the contents, in `docs/recovery/BACKUP_RECORD.md`.

`super` (3 GiB) is streamed straight to the build server through the workstation (`adb exec-out … | ssh <build-server> 'cat > …'`), so the workstation's 6 GB is not filled.

Risk: low. The known failure is a dropped network link during a read, which only affects the copy. Fix: repeat that partition.

## Method B (fallback): Loader/MaskROM read over USB

Used only if `adb root` fails, or if the box no longer boots.
- It needs `rkdeveloptool` (read commands `rl`, `ppt`, `rid`) on a host with USB OTG, plus a USB A-to-A cable or OTG adapter. There is no packaged build for a Linux shell on Android (checked 2026-12-21: `libusb` is packaged, `rkdeveloptool` is not). A local build with Android USB host access is NOT TESTED.
- Entering loader mode with `adb reboot loader` (RAM-only, approval) is safer than MaskROM because the stock DDR init stays in use.
- Kept as a design only until Method A's result is known.

## After the backup: restore test (T15)

The backup does not count as usable until a restore is proven on a harmless partition:
1. Write the backed-up `misc` image back to itself and confirm the box still boots normally. This needs a WRITE approval. It is the smallest real restore test.
2. Write the full restore guide (`RESTORE_STOCK_FIRMWARE.md`) with exact commands, sizes and hashes from the manifest.
3. Only then is the RAM-only boot test of a NEXUS kernel allowed (`fastboot boot` is RAM-only, approval).

## Approvals

- **B1:** `adb root` for the read-only backup was approved by the maintainers on 2026-12-21.
- **B2:** Storing the backup on the build server, and deleting the workstation copy after verification, was approved by the maintainers on 2026-12-22.
