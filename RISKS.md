# Risks

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Board is a different X88 Pro variant from public reports | High | High | Inventory + photos before any design |
| R2 | Wrong DDR blob or loader bricks the box | Medium | Critical | Never touch idblock/uboot before verified backup and tested MaskROM recovery |
| R3 | No root and locked bootloader prevent a full backup | Medium | High | Try `adb root` (userdebug), then rkdeveloptool `rl` in loader mode (approval needed) |
| R4 | No Mali kbase/userspace pair for a modern kernel without ION | Medium | High | Evaluate Rockchip 6.1/6.6 Android SDK blobs; Panfrost as research fallback |
| R5 | RK3566 HEVC/VP9 decode only in Rockchip downstream drivers | High | High | Choose a Rockchip BSP-based kernel; keep MPP |
| R6 | Play Store expectations | High | Medium | Documented limitation (GMS_AND_PLAY_STORE.md) |
| R7 | Secure-boot fuses state unknown | Low | High | Never run fuse tools; read-only checks only |
| R8 | No local workstation large enough for builds | Certain | Medium | Builds run on a remote Linux build server and CI (ADR-005) |
| R9 | Inventory archives leak serial numbers / MAC addresses | Medium | Low | `.gitignore` raw reports; review before committing |
| R10 | No legally obtainable Mali Android userspace matching a 6.1/6.6 kbase | Medium | High | T12; Panfrost research track (ADR-001 option C, GPU only) |
| R11 | Stock vendor HALs depend on ION and HIDL composer 2.1, which Android 17 does not accept | Certain | High | Use Rockchip's newer vendor HALs (DMA-BUF heaps, AIDL composer); intermediate Android baseline |
| R12 | Wi-Fi driver choice | Low | Medium | **Resolved 2026-12-20:** RTL8821CS CONFIRMED by SDIO ID `024C:C821` (E4); the DT `ap6398s` value is ignored |
| R14 | Seller spec text is generic marketing copy shared between products; it may not match this unit | Medium | Medium | Seller data kept at REPORTED; device data overrides it |
| R15 | 5 V / 2 A power supply is marginal under load with USB devices | Medium | Medium | Power/thermal test in Phase 7; recommend a quality 5 V 3 A supply if brownouts appear |
| R13 | Raw device diagnostics contain private data (network addresses, app list, serials) | Medium | Medium | Raw data stays in git-ignored folders; publish only derived facts; privacy check before every commit |
| R16 | Community reports for the same board family (S2) conflict with this unit (Wi-Fi, USB, HDR) | High | Medium | Device data (E1/E4) overrides community data; never copy their DT, firmware or DDR blobs |
| R17 | Some projects in the Radxa Android 14 rkr6 manifest may not be publicly downloadable | Medium | High | T13: test a full `repo sync` on the build host before Phase 4 |
| R18 | OTA or AVB signing key is leaked or lost | Low | High | Offline keys, backups in two places, rotation procedure (ADR-002, KEY_MANAGEMENT.md) |
| R19 | A bootloader update bricks the box (non-A/B, no fallback copy) | Medium | High | Bootloader excluded from OTA (ADR-002); manual update only after a tested MaskROM restore (T15) |
| R20 | Private repo blocks OTA download from the box | Certain (while private) | Medium | Mitigated by decision: low-profile public releases repo (ADR-002 Q1). Residual: repo can still be found; signing, not secrecy, protects the box |
| R21 | GPL-3.0 obligations of the SD Maid SE fork are missed when images are shared | Low | Medium | Separate repo with full source and LICENSE; NOTICE entry (ADR-003) |
| R22 | Stock vendor daemon `/vendor/bin/abc` with `persist.sys.rootservice=1` acts as a root service on a permissive-SELinux, open-ADB box | Medium (INFERRED) | High | Treat stock as untrusted: no secrets on stock, never reuse stock vendor binaries outside the documented HALs; NEXUS ships without it |
| R23 | Stock OEM OTA/FOTA clients (Rockchip update service, Adups) can change the box without the user's consent | Medium | High | Do not install vendor OTAs before the Phase 2 backup; NEXUS removes them (ADR-002) |
| R24 | Stock MemTotal is inflated (about 7.5 GiB reported vs 6 GiB in the live DT `/memory` and kernel map). Cause identified 2026-12-26: the >4 GiB bank (2,097,152 kB) is counted twice | Certain (value conflict, cause known) | Medium | Size RAM budgets on the kernel map; the maintenance app reads its own kernel, not stock values |
| R25 | `super` (3.1 GB) may be too small for Android 14+ images | Medium | High | Size check in Phase 4; repartition only with its own ADR after tested restore |
| R26 | Stock is a userdebug build with SELinux permissive, unauthenticated network ADB (5555) and a spoofed Pixel fingerprint | Certain | High | Keep the box on a trusted LAN until NEXUS; disable network ADB when not in use; NEXUS baseline in SECURITY_ARCHITECTURE.md |
