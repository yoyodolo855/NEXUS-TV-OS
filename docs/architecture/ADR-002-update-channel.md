# ADR-002: Update channel (OS, kernel, bootloader from the project repo only)

- Status: **Proposed, 2026-12-20; channel revised 2026-12-22.** Design only. Nothing here has been built or tested, and nothing may be run on the box without per-operation maintainer approval ([Engineering policy: device safety](../project/ENGINEERING_POLICY.md#1-device-safety)).
- Deciders: NEXUS TV OS maintainers.
- Requirement (2026-12-20): the OS, kernel and bootloader get updates only from the project's own git repository.

## Context

- The stock box runs a Rockchip Android 11 SDK build. The partition layout is reported as non-A/B (S2, metajemo/x88pro-android16, REPORTED). This unit's A/B status is UNKNOWN until the inventory `boot_props` and `partitions` sections are parsed (T21).
- Android verifies OTA packages by signature. update_engine (A/B) and recovery (non-A/B) reject packages not signed with the key built into the image. The download URL only decides where packages come from. The signature decides what the box accepts.
- The project repository `yoyodolo855/NEXUS-TV-OS` is public. A box can download its GitHub Release assets and raw files without a token, so no credential is stored on the box.
- Rockchip boot chain: BootROM, then idbloader (DDR init + SPL from rkbin), then U-Boot + trust (TF-A, OP-TEE), then boot/vbmeta. A bad idbloader or U-Boot write leaves only MaskROM recovery (rkdeveloptool over USB). [Engineering policy: device safety](../project/ENGINEERING_POLICY.md#1-device-safety) forbids touching bootloader partitions until backup, verified layout, tested recovery and rollback exist.

## Decision

1. **Update client:** LineageOS Updater (`LineageOS/android_packages_apps_Updater`, Apache-2.0, branch `lineage-24.0`, pinned `e04a2632…` in `docs/research/SOURCES.md`). It reads a JSON build list from the URL in the `lineage.updater.uri` system property or the `updater_server_url` resource, downloads the package, checks SHA-256 and hands it to update_engine. Rename the package and set the URL at build time. The user cannot change the URL.
2. **Channel:** the main repository hosts the signed OTA zips as GitHub Release assets and the JSON build list. The box fetches the JSON from a fixed `raw.githubusercontent.com` path of this repository and the zips from Release asset URLs. These URLs are the only update source compiled into the image.
3. **Trust:** every OTA is signed with the project OTA release key (`sign_target_files_apks` + `ota_from_target_files`), and images are covered by AVB with the project AVB key. Private keys never enter the repository or the build server (ADR-006, `docs/security/KEY_MANAGEMENT.md`). The OTA certificate and AVB public key are committed once generated.
4. **No other update paths:** remove the Rockchip vendor OTA app (`RKUpdateService` or similar; confirm the name from the inventory package list) and ship no Google update client (D5). Sideload via recovery stays available for maintainer recovery only.
5. **Anti-rollback:** set `ro.build.date.utc` monotonic and use AVB rollback indexes, so an older signed build cannot be installed over a newer one.
6. **Kernel:** ships inside `boot`/`vendor_boot` in the same signed OTA. It needs no separate channel.
7. **Bootloader (idbloader, U-Boot, trust) is excluded from OTA by default.** It updates only through a separate manual procedure that requires maintainer approval and a tested MaskROM restore. Bootloader OTA is reconsidered only after Phase 2 backup and a tested restore (T15) exist, and only on an A/B layout that keeps the previous copy.
8. **Layout target:** A/B (or Virtual A/B) so a failed update boots the old slot. Changing the partition table is a flash operation. It needs its own ADR and maintainer approval after Phase 2.

## Alternatives considered

| Option | Trust | Effort | Verdict |
|---|---|---|---|
| LineageOS Updater + GitHub Releases of the main repo (chosen) | OTA signature + AVB; URL fixed in image | Low: maintained client, simple JSON | Chosen |
| Write our own updater | Same signature checks | High; duplicates a maintained app | Rejected (YAGNI) |
| Rockchip RKUpdateService | Vendor server URL; weak checks on old SDKs | Low, but vendor-controlled | Rejected: violates "own repo only" |
| Manual sideload only | Signature only; no auto-check | None | Kept as recovery fallback |
| Bootloader inside every OTA | Brick risk on non-A/B; no fallback copy | Medium | Rejected for now |

## Consequences

- Security comes from the signing keys, not from secrecy. A leaked OTA or AVB key lets an attacker sign updates; rotation needs a new image signed with both keys (RISKS.md R18).
- GitHub availability decides update availability. Signed packages could be mirrored without loss of trust if this changes.
- No automatic bootloader fixes. Bootloader security fixes need a manual, maintainer-approved procedure.

## Open questions

- **Q1: where releases are hosted. Answered 2026-12-22: a single public repository.** The main repository is public and hosts the signed OTA zips (GitHub Release assets) and the JSON build list. Anyone can download the files. That is acceptable because safety comes from signing: the box installs only OTAs signed with the project key and accepts no downgrade (AVB rollback index), so a copied or tampered file is useless or rejected.
  - **Alternatives considered:** a token on the box, rejected (extractable); Cloudflare R2 or a small VPS. That adds an account, cost and a second place to maintain, and is outside "updates only from our git repo". Kept as a fallback if GitHub hosting becomes a problem.
- Q2: A/B status of this unit. **Answered 2026-12-20 (E4, CONFIRMED): non-A/B** (`slot_suffix` empty, no `ab_update`, no virtual A/B). Moving to A/B needs a repartition and its own ADR; until then OTAs install through recovery.
- Q3: Updater changes needed for a TV remote (D-pad focus, leanback theme).
