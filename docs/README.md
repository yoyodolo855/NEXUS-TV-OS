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
| [Build history](../BUILD_HISTORY.md) | Dated record of every build and measurement |

## Design and architecture

| Document | Purpose |
|---|---|
| [Platform strategy](architecture/ADR-001-platform-strategy.md) | Kernel and platform choice |
| [Update channel](architecture/ADR-002-update-channel.md) | OTA and delivery model |
| [Feasibility report](architecture/FEASIBILITY_REPORT.md) | Component-level viability |
| [Product profile](android/PRODUCT_PROFILE.md) | Package and product definition |
| [GMS and Play Store](android/GMS_AND_PLAY_STORE.md) | Why GMS is excluded |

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
| [Read-only intake](hardware/READ_ONLY_INTAKE_PACKET.md) | Procedure for collecting evidence |

## Kernel

| Document | Purpose |
|---|---|
| [Kernel evaluation](kernel/KERNEL_EVALUATION.md) | Candidate trees and trade-offs |
| [Kernel base](android/KERNEL_BASE.md) | Stock kernel facts |
| [Config fragments](../kernel/README.md) | Product and diagnostic profiles |
| [Wi-Fi driver](../kernel/wifi/README.md) | RTL8821CS module build and ABI check |
| [Bluetooth](../kernel/bluetooth/README.md) | RTL8821CS UART identification |

## Recovery and bring-up

| Document | Purpose |
|---|---|
| [Live hardware state](recovery/LIVE_HARDWARE_STATE.md) | Measured device facts |
| [Live DT reconciliation](recovery/LIVE_DT_RECONCILIATION.md) | Repo tree versus live tree |
| [Boot log capture](recovery/BOOT_LOG_CAPTURE.md) | pstore, netconsole and marker reference |
| [RAM boot readiness](recovery/RAM_BOOT_READINESS.md) | Gates and evidence for a RAM-only boot |
| [U-Boot load path audit](recovery/UBOOT_LOAD_PATH_AUDIT.md) | How the stored loader places components |
| [Hardware handoff](recovery/HARDWARE_HANDOFF_STEPS.md) | What a deliberate handoff requires |
| [Cable procedure](recovery/CABLE_RAM_BOOT_PROCEDURE.md) | Route analysis and prohibited operations |
| [Backup plan](recovery/BACKUP_PLAN.md) | What to capture before any write |
| [Backup record](recovery/BACKUP_RECORD.md) | Verified backup evidence |
| [Restore stock firmware](recovery/RESTORE_STOCK_FIRMWARE.md) | Recovery path |

## Build and test

| Document | Purpose |
|---|---|
| [Build scripts](../scripts/build/README.md) | Reproducible host builds |
| [Host requirements](setup/HOST_REQUIREMENTS.md) | Toolchain and dependencies |
| [Engineering policy](project/ENGINEERING_POLICY.md) | What is permitted and what is not |
| [Implementation plan](project/IMPLEMENTATION_PLAN.md) | Work packages and dependencies |

## Security

| Document | Purpose |
|---|---|
| [Security architecture](security/SECURITY_ARCHITECTURE.md) | Threat model and controls |
| [Security policy](../SECURITY.md) | How to report a vulnerability |

## Contributing

[CONTRIBUTING.md](../CONTRIBUTING.md) explains the workflow, commit style and
review expectations.
