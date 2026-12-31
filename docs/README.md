# Documentation index

Entry point for all NEXUS TV OS documentation. Start with the heading that
matches what you want to do.

Every document states its own evidence status. Treat claims as follows:

| Status | Meaning |
|---|---|
| **CONFIRMED** | Verified against the device, a recorded artifact, or a hash |
| **INFERRED** | Derived from indirect evidence; not directly observed |
| **NOT TESTED** | Written or compiled but never validated on hardware |

## Understand the project

| Document | Purpose |
|---|---|
| [Project status](../PROJECT_STATUS.md) | What exists, what works, what does not |
| [Roadmap](../ROADMAP.md) | Phases and exit criteria |
| [Decisions](../DECISIONS.md) | Architecture decision record index |
| [Risks](../RISKS.md) | Open risks and mitigations |
| [Known issues](../KNOWN_ISSUES.md) | Defects and limitations |
| [Build history](../BUILD_HISTORY.md) | Current build state and artifact tables |
| [Build ledger](kernel/BUILD_LEDGER.md) | Chronological record of every build and measurement |
| [Hardware test results](../HARDWARE_TEST_RESULTS.md) | On-device test outcomes |

## Design and architecture

| Document | Purpose |
|---|---|
| [Architecture overview](architecture/ARCHITECTURE.md) | System layers and boundaries |
| [Feasibility report](architecture/FEASIBILITY_REPORT.md) | Component-level viability |
| [ADR-001 Platform strategy](architecture/ADR-001-platform-strategy.md) | Kernel and platform choice |
| [ADR-002 Update channel](architecture/ADR-002-update-channel.md) | OTA and delivery model |
| [ADR-003 Maintenance app](architecture/ADR-003-maintenance-app.md) | On-device maintenance boundary |
| [ADR-004 Clean-build sourcing](architecture/ADR-004-clean-build-sourcing.md) | Where sources come from |
| [ADR-005 Build infrastructure](architecture/ADR-005-build-infrastructure-and-variants.md) | Builders and variants |
| [ADR-006 Release signing](architecture/ADR-006-release-signing.md) | Keys and signing boundary |
| [ADR-007 Rust artifact guard](architecture/ADR-007-rust-artifact-guard.md) | Pre-signing artifact validation |
| [ADR-008 Rust maintenance service](architecture/ADR-008-rust-maintenance-service.md) | Maintenance service language choice |
| [ADR-009 Platform feasibility on the available host](architecture/ADR-009-platform-feasibility-on-the-available-host.md) | Whether the current builder can produce the platform |
| [ADR-010 De-Googled distribution and app store](architecture/ADR-010-degoogled-distribution-and-app-store.md) | F-Droid only, no Play, and what that costs |
| [Product profile](android/PRODUCT_PROFILE.md) | Package and product definition |
| [GMS and Play Store](android/GMS_AND_PLAY_STORE.md) | Why Play and GMS are withdrawn |
| [App store integration](android/APP_STORE_INTEGRATION.md) | How F-Droid is bundled into the ROM |
| [Platform bringup](android/PLATFORM_BRINGUP.md) | Android platform integration plan |

## Hardware

| Document | Purpose |
|---|---|
| [Hardware inventory](hardware/HARDWARE_INVENTORY.md) | Confirmed component list with evidence |
| [Hardware confidence](hardware/HARDWARE_CONFIDENCE_REPORT.md) | Evidence grade per component |
| [Gap analysis](hardware/HARDWARE_GAP_ANALYSIS.md) | Unresolved hardware questions |
| [Boot chain](hardware/BOOT_CHAIN_ANALYSIS.md) | Stored loader stages and FIT layout |
| [Partition analysis](hardware/PARTITION_ANALYSIS.md) | GPT and partition extents |
| [Device tree analysis](hardware/DEVICE_TREE_ANALYSIS.md) | Board tree values |
| [Driver compatibility](hardware/DRIVER_COMPATIBILITY.md) | Driver status per peripheral |
| [Device tree notes](hardware/NEXUS_DT_NOTES.md) | Board tree authoring notes |
| [Stock ROM analysis](hardware/STOCK_ROM_ANALYSIS.md) | Vendor image contents |
| [Inventory reports](hardware/inventory/README.md) | Report storage and sanitising rules |
| [Inventory tool](hardware/inventory/HOW_TO_RUN_INVENTORY.md) | Collecting evidence from a unit |
| [Read-only intake](hardware/READ_ONLY_INTAKE_PACKET.md) | Procedure for collecting evidence |

## Kernel

| Document | Purpose |
|---|---|
| [Kernel evaluation](kernel/KERNEL_EVALUATION.md) | Candidate trees and trade-offs |
| [Build ledger](kernel/BUILD_LEDGER.md) | Chronological build and measurement record |
| [Kernel base](android/KERNEL_BASE.md) | Stock kernel facts |
| [Config fragments](../kernel/README.md) | Product and diagnostic profiles |
| [Wi-Fi driver](../kernel/wifi/README.md) | RTL8821CS module build and ABI check |
| [Bluetooth](../kernel/bluetooth/README.md) | RTL8821CS UART identification |

## Recovery and bring-up

The first row is the authoritative statement of the RAM-boot question; the others
are supporting pages that each cover one narrow topic and defer to it.

| Document | Purpose |
|---|---|
| [RAM boot readiness](recovery/RAM_BOOT_READINESS.md) | **Authoritative:** status, six gates, measured facts, handoff requirements, proven versus unproven |
| [Evidence log](recovery/EVIDENCE_LOG.md) | Dated measurement records, commands and artifact hashes |
| [U-Boot load path audit](recovery/UBOOT_LOAD_PATH_AUDIT.md) | Supporting: disassembly evidence trail for the loader |
| [Hardware handoff](recovery/HARDWARE_HANDOFF_STEPS.md) | Supporting: ordered next actions before a handoff |
| [Loader decision tree](recovery/LOADER_DECISION_TREE.md) | Supporting: turns the `printenv` output into an accept / reject decision and lists what must hold before a boot |
| [Cable procedure](recovery/CABLE_RAM_BOOT_PROCEDURE.md) | Route analysis, operator procedure and prohibited operations |
| [Failed handoff recovery](recovery/FAILED_HANDOFF_RECOVERY.md) | Operator decision branches for a RAM-boot attempt that goes wrong: before-you-start checklist, symptoms, last resort, accepted risks |
| [Windows operator guide](recovery/WINDOWS_OPERATOR_GUIDE.md) | Step-by-step evidence collection from a Windows 11 PC: fastboot, ADB, the BCB check, the inventory collector |
| [Live hardware state](recovery/LIVE_HARDWARE_STATE.md) | Reference set of measured device facts |
| [Live DT reconciliation](recovery/LIVE_DT_RECONCILIATION.md) | Repo tree versus live tree |
| [Boot log capture](recovery/BOOT_LOG_CAPTURE.md) | pstore, netconsole and marker reference |
| [Backup plan](recovery/BACKUP_PLAN.md) | What to capture before any write |
| [Backup record](recovery/BACKUP_RECORD.md) | Verified backup evidence |
| [Restore stock firmware](recovery/RESTORE_STOCK_FIRMWARE.md) | Recovery path |
| [Installation guide](installation/INSTALLATION_GUIDE.md) | End-user installation |

## Build and test

| Document | Purpose |
|---|---|
| [Build scripts](../scripts/build/README.md) | Reproducible host builds |
| [Markdown link checker](../scripts/docs/check_markdown_links.py) | Verifies every relative link and anchor resolves |
| [Host requirements](setup/HOST_REQUIREMENTS.md) | Toolchain and dependencies |
| [Language and tool review](project/LANGUAGE_AND_TOOL_REVIEW.md) | Choosing a language per component |
| [Backup scripts](../scripts/backup/README.md) | eMMC capture tooling |
| [Recovery scripts](../scripts/recovery/README.md) | Restore helpers |
| [Flash scripts](../scripts/flash/README.md) | Persistent-write tooling (restricted) |
| [Signing scripts](../scripts/signing/README.md) | Release signing tooling |
| [Engineering policy](project/ENGINEERING_POLICY.md) | What is permitted and what is not |
| [Implementation plan](project/IMPLEMENTATION_PLAN.md) | Work packages and dependencies |
| [Status baseline](project/STATUS_BASELINE.md) | Method and current measured baseline |
| [Repository map](../docs/REPOSITORY_MAP.md) | Every tracked file and what it is for |

## Security

| Document | Purpose |
|---|---|
| [Security architecture](security/SECURITY_ARCHITECTURE.md) | Threat model and controls |
| [Key management](security/KEY_MANAGEMENT.md) | Key custody and rotation |
| [Security policy](../SECURITY.md) | How to report a vulnerability |

## Performance

| Document | Purpose |
|---|---|
| [Frame pacing](performance/FRAME_PACING_INVESTIGATION.md) | Stock display pacing baseline |
| [Memory profile](performance/MEMORY_PROFILE.md) | RAM accounting |
| [Performance library](../platform/performance/README.md) | Host-tested observation logic |

## Research

| Document | Purpose |
|---|---|
| [Sources](research/SOURCES.md) | Pinned upstream sources |
| [Firmware candidates](research/FIRMWARE_CANDIDATES.md) | Vendor image candidates |

## Provenance and tooling

| Document | Purpose |
|---|---|
| [Firmware inventory](../vendor/firmware-inventory/README.md) | Firmware names and SHA-256 |
| [Licences](../vendor/licenses/README.md) | Third-party licence texts |
| [Repo manifests](../vendor/manifests/README.md) | Source manifests |
| [Artifact guard](../tools/nexus-artifact-guard/README.md) | Release artifact validation |
| [Device configuration](../device/nexus/rk3566_x88pro/README.md) | Board product definition |

## Contributing

[CONTRIBUTING.md](../CONTRIBUTING.md) explains the workflow, commit style and
review expectations.
