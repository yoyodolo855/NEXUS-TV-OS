# NEXUS TV OS

NEXUS TV OS is a custom Android TV operating system for the **X88 Pro 20 TV box** (Rockchip RK3566). It is built from pinned open-source parts (AOSP/LineageOS for Android TV, the Rockchip 6.1 kernel, open Trusted Firmware-A) for one specific board, after that board has been identified with evidence.

> **Status: early development.** There is **no firmware image** in this repository. Nothing here is bootable.
> Do not flash anything to your TV box based on this repository.

## Target hardware

| Part | Value | Confidence |
|---|---|---|
| SoC | Rockchip RK3566 (4× Cortex-A55, Mali-G52) | CONFIRMED |
| Storage | 128 GB eMMC (Kioxia) | CONFIRMED |
| Wi-Fi / Bluetooth | Realtek RTL8821CS (SDIO) / Realtek BT | CONFIRMED |
| Ethernet PHY | Realtek RTL8211F | CONFIRMED |
| RAM | 6 GiB (INFERRED from the device tree; the stock kernel reports a false 8 GB); DDR3 REPORTED | see [HARDWARE_INVENTORY](docs/hardware/HARDWARE_INVENTORY.md) |

Other X88 Pro 20 units ship with different RAM and Wi-Fi parts. Only the unit above is tested.

## Design goals

- **Fast and lightweight:** a small system image, a custom TV launcher, no background bloat.
- **Secure:** `user` build, SELinux enforcing, no root, ADB off by default, Verified Boot (AVB) where the hardware can enforce it.
- **De-Googled, F-Droid only:** no Google Play, no Google Mobile Services, no vendor or advertising services; the release ships [F-Droid](https://f-droid.org/) as its only app store. See [GMS_AND_PLAY_STORE](docs/android/GMS_AND_PLAY_STORE.md) and [ADR-010](docs/architecture/ADR-010-degoogled-distribution-and-app-store.md).
- **Signed updates from this repository only:** OTA packages signed with project keys; the box rejects anything else. Bootloader updates are excluded from OTA.
- **Maintenance app:** a built-in app for storage cleanup, RAM/performance status and a security check.
- **Recoverable:** installation and stock-restore guides written for non-programmers.

## Current status

- Hardware research: most components CONFIRMED from the device; see [PROJECT_STATUS.md](PROJECT_STATUS.md).
- A full backup of the stock eMMC was taken and verified on 2026-12-22. The restore procedure is NOT TESTED.
- The Rockchip 6.1 kernel (Hardkernel Android 14 BSP) compiles on the build server; the host-only diagnostic profile reaches PID 1 and IDLE under QEMU. A board device tree draft compiles. Physical boot is NOT TESTED.
- No bootable image, bootloader or Android platform build exists yet. A minimal launcher APK compiles offline but is untested on a device.

Kernel builds run on a remote Linux build host; see [host requirements](docs/setup/HOST_REQUIREMENTS.md). Every artifact referenced here is reproducible from a pinned source tree.

## Documentation

**Full index:** [docs/README.md](docs/README.md) — every document grouped by purpose, with an evidence-status legend.

**Project:** [PROJECT_STATUS](PROJECT_STATUS.md) · [ROADMAP](ROADMAP.md) · [DECISIONS](DECISIONS.md) · [RISKS](RISKS.md) · [KNOWN_ISSUES](KNOWN_ISSUES.md) · [HARDWARE_TEST_RESULTS](HARDWARE_TEST_RESULTS.md) · [BUILD_HISTORY](BUILD_HISTORY.md) · [Engineering policy](docs/project/ENGINEERING_POLICY.md) · [Implementation plan](docs/project/IMPLEMENTATION_PLAN.md)

**Architecture:** [Architecture](docs/architecture/ARCHITECTURE.md) · [Feasibility report](docs/architecture/FEASIBILITY_REPORT.md) · [ADR-001 Platform](docs/architecture/ADR-001-platform-strategy.md) · [ADR-002 Update channel](docs/architecture/ADR-002-update-channel.md) · [ADR-003 Maintenance app](docs/architecture/ADR-003-maintenance-app.md) · [ADR-004 Sourcing](docs/architecture/ADR-004-clean-build-sourcing.md) · [ADR-005 Build infrastructure](docs/architecture/ADR-005-build-infrastructure-and-variants.md) · [ADR-006 Release signing](docs/architecture/ADR-006-release-signing.md)

**Hardware:** [Inventory](docs/hardware/HARDWARE_INVENTORY.md) · [Confidence report](docs/hardware/HARDWARE_CONFIDENCE_REPORT.md) · [Gap analysis](docs/hardware/HARDWARE_GAP_ANALYSIS.md) · [Boot chain](docs/hardware/BOOT_CHAIN_ANALYSIS.md) · [Partitions](docs/hardware/PARTITION_ANALYSIS.md) · [Device tree analysis](docs/hardware/DEVICE_TREE_ANALYSIS.md) · [NEXUS DT notes](docs/hardware/NEXUS_DT_NOTES.md) · [Driver compatibility](docs/hardware/DRIVER_COMPATIBILITY.md) · [Stock ROM analysis](docs/hardware/STOCK_ROM_ANALYSIS.md) · [Running the inventory tool](docs/hardware/inventory/HOW_TO_RUN_INVENTORY.md)

**Kernel and research:** [Kernel evaluation](docs/kernel/KERNEL_EVALUATION.md) · [Firmware candidates](docs/research/FIRMWARE_CANDIDATES.md) · [Sources](docs/research/SOURCES.md)

**Security:** [Security architecture](docs/security/SECURITY_ARCHITECTURE.md) · [Key management](docs/security/KEY_MANAGEMENT.md) · [SECURITY.md](SECURITY.md)

**Recovery and installation:** [Backup plan](docs/recovery/BACKUP_PLAN.md) · [Backup record](docs/recovery/BACKUP_RECORD.md) · [Restore stock firmware](docs/recovery/RESTORE_STOCK_FIRMWARE.md) · [Installation guide](docs/installation/INSTALLATION_GUIDE.md)

**Other:** [Host requirements](docs/setup/HOST_REQUIREMENTS.md) · [Frame-pacing investigation](docs/performance/FRAME_PACING_INVESTIGATION.md)

## Repository layout

| Path | Contents |
|---|---|
| `docs/` | Documentation: hardware, boot chain, kernel, Android, security, installation, recovery |
| `device/nexus/rk3566_x88pro/` | AOSP device configuration (not started; waits for hardware verification) |
| `kernel/` | Kernel patch series and config fragments (no full kernel tree) |
| `bootloader/` | Bootloader configs and patches |
| `vendor/` | Repo manifests, firmware **inventory** (names + SHA-256, no blobs), licences |
| `launcher/` | TV launcher source (Phase 6) |
| `release/` | Release notes and checksums |
| `scripts/` | Host, device, backup, build and diagnostic scripts |
| `tests/` | Test plans and automated tests |

## For contributors

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [engineering policy](docs/project/ENGINEERING_POLICY.md). Report security issues as described in [SECURITY.md](SECURITY.md).

## Licence

Original project code and documentation: Apache License 2.0 (see [LICENSE](LICENSE)). Third-party components keep their own licences; see [NOTICE](NOTICE).
