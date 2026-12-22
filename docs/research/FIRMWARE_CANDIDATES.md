# Stock firmware candidates

**None of these are confirmed to match the project's reference unit. Do not flash any of them.** A candidate becomes "matching" only when its board name, DTB, DDR blob, Wi-Fi driver and partition layout match the inventory and photos of our unit.

| # | Name | Source | Date | Reported hardware | Match status | Notes |
|---|---|---|---|---|---|---|
| 1 | X88 PRO 20 firmware 1.0.1, Android 11 | androidpctv.com/firmware-x88-pro-20-rk3566 (links to Google Drive) | 2021-05-14 | 4/8 GB "DDR3", dual-band ac, BT 4.2 | CANDIDATE, unverified | Third-party host; no checksum published |
| 2 | X88 PRO 20 stock firmware guide | getdroidtips.com/x88-pro-20-tv-box-firmware | n/a | 8 GB / 128 GB | CANDIDATE, unverified | Aggregator site |
| 3 | X88 Pro 20 Android 11 | chinagadgetsreviews.com | n/a | not stated | CANDIDATE, unverified | Aggregator site |
| 4 | Community AOSP 16 project for X88PRO-RK3566-4D32-V1.0 | github.com/metajemo/x88pro-android16 | active | 8 GB LPDDR4, AP6398S (Broadcom) | **DIFFERENT HARDWARE** (Broadcom Wi-Fi) | Useful for methodology only; its extraction scripts were not run or reviewed |

## Verification needed before a candidate can be considered

1. Unpack (on a host machine, never on the box) with reviewed tools; record SHA-256 of the archive and each image.
2. Compare: `parameter` / GPT layout, DTB `model`/`compatible`, DDR blob version in the loader, Wi-Fi firmware files, `ro.build.fingerprint`.
3. Only an exact fingerprint match with our inventory counts as CONFIRMED matching firmware.

The safest stock-restore source is a **verified backup of our own box** (Phase 2), not a download.
