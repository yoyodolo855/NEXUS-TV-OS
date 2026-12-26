# Project status

Updated: 2026-12-25 · Phase: **1 hardware evidence open; Phase 2 recovery incomplete; Phase 4 diagnostic PID 1 reached in QEMU only**

| Area | Status |
|---|---|
| Repository structure, policy, checks | Done; evidence classes include INFERRED and CONFLICTING ([engineering policy](docs/project/ENGINEERING_POLICY.md)) |
| Read-only inventory tool (Linux + Windows) | [E6](docs/hardware/HARDWARE_INVENTORY.md#stock-revisit-e6): shell collector 0.1.3 on stock Android, 43 unique non-root sections with `--skip-large`, five partial. Zone accounting and live DT support 6 GiB; MemTotal exceeds managed RAM by exactly 2 GiB. Windows path untested in E6. |
| Hardware identification | E4 CONFIRMED: RK3566, Kioxia 128 GB eMMC, GPT non-A/B layout, bootloader unlocked, RTL8821CS Wi-Fi, Realtek BT, RTL8211F Ethernet, codec list, thermal. RAM size CONFLICTING (about 6 GB INFERRED). DRAM type REPORTED. PCB, OTG port, PMIC UNKNOWN |
| Device tree | E5/E6 checked; 6.1 DTB compiles with live 3-bank `/memory`, logo/LUT reservations, `ttyFIQ0` console and eMMC/OTG parity (SHA-256 `96838dc9…`). [Reconciliation](docs/recovery/LIVE_DT_RECONCILIATION.md); [compiled, not booted](docs/recovery/RAM_BOOT_READINESS.md); physical boot untested. |
| Platform decision | ADR-001 **Accepted** (kernel): Rockchip BSP 6.1, Android 14 → 16 → 17 (D11) |
| Android compatibility | [FCM 8 kernel review](docs/android/KERNEL_BASE.md): hardened build 281/282, separate restricted SysRq kernel linked with 282/282 and matching Wi-Fi ABI. [HAL comparison](docs/android/PLATFORM_BRINGUP.md): the SDK proposal matches four selected level 8 rows and only one at 202604. Full product checks pending. |
| Update channel | ADR-002 **Proposed**: updates only from this project, signed OTA, bootloader excluded (D12). A single public repository hosts both source and signed releases (D18) |
| Maintenance app | ADR-003 **Proposed**: evaluate SD Maid SE against the smaller Rust-first policy/report core in ADR-008; no app integrated or device-tested |
| Sourcing | ADR-004 **Accepted (direction)**: stock is reference only; LineageOS ATV + Rockchip 6.1 + open TF-A + rtw88 + Codec2/MPP; GPU track (Panfrost vs Mali) by test |
| Build infrastructure | ADR-005 **Accepted**: builds run on a remote Linux build server and CI; no keys on any builder |
| Release signing | D20: [automated VM AVB rehearsal](scripts/signing/README.md) passed with a disposable key. [Rust guard](docs/architecture/ADR-007-rust-artifact-guard.md) passed standalone VM tests on three kernel images. Signing integration, independent authorization and non-exportable key custody remain pending. |
| Frame-pacing investigation | Plan + read-only script written; NOT TESTED on box |
| Backup / recovery | **Stock backup verified 2026-12-22** (excludes userdata and RPMB; [BACKUP_RECORD](docs/recovery/BACKUP_RECORD.md)). **Partition restore tested on `misc`: PASS.** **Warm-reboot ramoops capture PASS 2026-12-25** (console + pmsg; partitions unchanged; [BOOT_LOG_CAPTURE](docs/recovery/BOOT_LOG_CAPTURE.md)). Cold power-cycle persistence unverified. Loader-mode / MaskROM restore NOT TESTED |
| Kernel | Hardkernel 6.1 baseline compiles; separate Bifrost G52 kernel **links PASS**; revised exact-unit hardened kernel **compiles PASS** with matching RTL8821CS Wi-Fi ABI checks. Fresh 6.1 diagnostic Image (post-policy config with FIQ/PSTORE/KEXEC/NETCONSOLE) passes resolved-config checks and QEMU PID 1/IDLE; its RAM placement stays **BLOCKED**. Android graphics userspace, board runtime and physical boot remain unverified. Bluetooth path open ([KERNEL_EVALUATION](docs/kernel/KERNEL_EVALUATION.md)) |
| Performance | [Stock 4K30 vs 60 Hz scheduling](docs/performance/FRAME_PACING_INVESTIGATION.md) confirmed. [Memory experiment](docs/performance/MEMORY_PROFILE.md) planned. [Rust performance library](platform/performance/) tested on the host; Android integration pending. |
| Bootloader / Android / launcher | [Stock boot header and two identical DTBs confirmed offline](docs/hardware/BOOT_CHAIN_ANALYSIS.md#stock-boot-image-layout-2026-12-24-offline). Loader selection unknown. A small dynamic-app Leanback launcher APK now compiles offline; runtime, framework integration and default-home behavior are untested. Full Android build remains blocked by host capacity and hardware gaps. |
| Firmware image | **None exists** |

## Next steps

Host preparation on 2026-12-24: [stored loader versions](docs/hardware/BOOT_CHAIN_ANALYSIS.md#stored-loader-evidence-2026-12-24) identified, [exact-unit kernel configuration and disposable module signing](docs/security/SECURITY_ARCHITECTURE.md#exact-unit-kernel-experiment-2026-12-24) checked. The [full Android host screen](docs/setup/HOST_REQUIREMENTS.md) failed RAM and free-space requirements. No device boot or platform sync.

1. Use the [read-only hardware intake packet](docs/hardware/READ_ONLY_INTAKE_PACKET.md) when beside the box; verify recovery and resolve which DTB the loader uses. A RAM-only kernel + DTB trial still needs maintainer approval and UART or HDMI observation.
2. Bluetooth: [UART identification experiment](kernel/bluetooth/README.md) passed in isolation. Confirm controller revision, firmware, power sequencing and DT binding. The baseline remains unchanged.
3. Resolve [platform dependencies](docs/android/PLATFORM_BRINGUP.md), verify Bifrost support and satisfy [production signing gates](docs/architecture/ADR-006-release-signing.md) before generating release keys.
4. Read root-only kernel data (`/proc/config.gz`, clocks, iomem) in a read-only `adb root` run.
