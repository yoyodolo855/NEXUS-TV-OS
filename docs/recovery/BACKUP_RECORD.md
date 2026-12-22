# eMMC backup record (Phase 2, T6)

Date: 2026-12-22 (UTC). Method A from `BACKUP_PLAN.md`: `adb root` on the running stock system, then read-only `dd` streamed over network ADB to a workstation. Maintainer approval: 2026-12-21. Script: `scripts/backup/backup-emmc-adb.sh` (super was read in 128 MiB pieces with the same check). Root was dropped again with `adb unroot` (shell uid 2000 afterwards). Nothing was written to the box.

## Result: PASS (backup taken and verified). Restore: NOT TESTED.

Checks for every item:
1. The SHA-256 computed on the box equals the SHA-256 of the copy on the host.
2. The size equals the sysfs sector count × 512.
3. Re-read: head, tail, uboot, trust, security, boot, vbmeta, dtbo, misc and recovery were hashed again on the box later. All matched.
4. super (3,263,168,512 bytes): the joined pieces hash to the same value as `sha256sum /dev/block/by-name/super` on the box, checked on the workstation and again on the build server.
5. On the build server, `sha256sum -c` over all 39 compressed files gave 0 failures.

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
- Next is T15: a restore test on a harmless partition (`misc`). This needs a separate WRITE approval.
