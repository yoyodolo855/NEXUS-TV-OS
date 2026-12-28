# Partition Analysis

Status: **CONFIRMED from E4/E5 and both saved GPTs.** On 2026-12-24 the [offline validator](../../scripts/recovery/README.md) confirmed the RKNS marker, both GPT headers and table CRCs, matching entries and all 15 sector ranges.

Device: `mmcblk2` (eMMC, `fe310000.sdhci`), 244,277,248 sectors of 512 bytes (116 GiB). GPT. Layout is **non-A/B** with dynamic partitions in `super`.

## Table (CONFIRMED, E4 `/proc/partitions` + sysfs `start`)

Sizes from `/proc/partitions` (1 KiB blocks). Sector = 512 bytes.

| # | Partition | Start (sector) | Size (KiB) | Size (MiB) | Role | Backup priority |
|---|---|---|---|---|---|---|
| none | GPT + idblock (DDR init + SPL) | 0–16383 | 8192 | 8 | Loader; idblock `RKNS` header at sector 64 (CONFIRMED, backup 2026-12-22) | **Critical** |
| p1 | uboot | 16384 | 4096 | 4 | U-Boot | **Critical** |
| p2 | trust | 24576 | 4096 | 4 | All zeros in backup; TF-A and OP-TEE are in the U-Boot FIT | **Critical** |
| p3 | misc | 32768 | 4096 | 4 | Bootloader message | High |
| p4 | dtbo | 40960 | 4096 | 4 | DT overlays | High |
| p5 | vbmeta | 49152 | 1024 | 1 | AVB metadata | High |
| p6 | boot | 51200 | 65536 | 64 | Kernel + ramdisk | High |
| p7 | security | 182272 | 4096 | 4 | Rockchip secure storage | **Critical** |
| p8 | recovery | 190464 | 98304 | 96 | Recovery | High |
| p9 | backup | 387072 | 393216 | 384 | Rockchip backup | Medium |
| p10 | cache | 1173504 | 393216 | 384 | Cache | Low |
| p11 | metadata | 1959936 | 16384 | 16 | FBE metadata | Medium |
| p12 | baseparameter | 1992704 | 1024 | 1 | Display settings | Medium |
| p13 | logo | 1994752 | 16384 | 16 | Boot logo | Low |
| p14 | super | 2027520 | 3186688 | 3112 | Dynamic partitions | High |
| p15 | userdata | 8400896 | 117938159 | about 115,174 | User data | Optional |

Notes:

- Exact sectors (E5 and saved GPTs): partitions are contiguous. `userdata` is 235,876,319 sectors and ends at sector 244,277,214; the last 33 sectors (244,277,215–244,277,247) hold the backup GPT. The KiB value for userdata omits its final half KiB. Recheck the live layout before any recovery operation.
- eMMC hardware partitions `mmcblk2boot0`, `mmcblk2boot1` and `mmcblk2rpmb` are 4 MiB each (CONFIRMED). Back up boot0/boot1; RPMB cannot be backed up meaningfully.
- Matches the S2 sister-board layout in shape (REPORTED there).

## Inside `super` (CONFIRMED, device-mapper mounts)

| Logical partition | Size | Used |
|---|---|---|
| system | 1.1 GB | 100 % |
| system_ext | 51 MB | 100 % |
| vendor | 501 MB | 100 % |
| product | 776 MB | 100 % |
| odm | 0.6 MB | 100 % |

Read-only images are full by design. `/data` is 111 GB with 82 GB used (user data). Fstab: `/vendor/etc/fstab.rk30board`.

## Facts recorded

- [x] eMMC size: 244,277,248 sectors
- [x] Partition table type: GPT
- [x] A/B: **no** (`slot_suffix` empty, no `ab_update`, no virtual A/B). Answers ADR-002 Q2
- [x] Dynamic partitions: yes
- [x] Hardware boot partitions: boot0/boot1 4 MiB each
- [ ] Boot image header version (needs the Phase 2 backup)
- [x] Contents of the pre-partition area: backed up 2026-12-22 (`docs/recovery/BACKUP_RECORD.md`); idblock at sector 64. `trust`, `mmcblk2boot0/1` are empty (all zeros)

## Consequences

- A/B for NEXUS (ADR-002) needs a repartition of `super`/`userdata`. That is prohibited until backup and tested restore exist, and needs its own ADR.
- `super` is 3.1 GB. Android 14 system + vendor images must fit or the layout must change.
- Full backup of everything except `userdata` is about 4.5 GB. `userdata` is 115 GB with 82 GB used; backing it up is optional.
