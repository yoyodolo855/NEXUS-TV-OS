# Project status

Updated: 2026-12-22 · Phase: **1 (hardware research) in progress; Phase 2 backup done; Phase 4 kernel compile work started**

| Area | Status |
|---|---|
| Repository structure, policy, checks | Done; evidence classes include INFERRED and CONFLICTING ([engineering policy](docs/project/ENGINEERING_POLICY.md)) |
| Read-only inventory tool (Linux + Windows) | Version 0.1.0 ran on the real box 2026-12-20 (non-root, 41 sections). Stdin bug fixed in 0.1.1 with a regression test (0.1.1 on the box NOT TESTED). **Results parsed (E4)** |
| Hardware identification | E4 CONFIRMED: RK3566, Kioxia 128 GB eMMC, GPT non-A/B layout, bootloader unlocked, RTL8821CS Wi-Fi, Realtek BT, RTL8211F Ethernet, codec list, thermal. RAM size CONFLICTING (about 6 GB INFERRED). DRAM type REPORTED. PCB, OTG port, PMIC UNKNOWN |
| Device tree | Live DT captured without root (E5) and analysed. **NEXUS DT draft written; compile PASS, boot NOT TESTED** ([NEXUS_DT_NOTES](docs/hardware/NEXUS_DT_NOTES.md)) |
| Platform decision | ADR-001 **Accepted** (kernel): Rockchip BSP 6.1, Android 14 → 16 → 17 (D11) |
| Update channel | ADR-002 **Proposed**: updates only from this project, signed OTA, bootloader excluded (D12). A single public repository hosts both source and signed releases (D18) |
| Maintenance app | ADR-003 **Proposed**: SD Maid SE fork + security check (D13) |
| Sourcing | ADR-004 **Accepted (direction)**: stock is reference only; LineageOS ATV + Rockchip 6.1 + open TF-A + rtw88 + Codec2/MPP; GPU track (Panfrost vs Mali) by test |
| Build infrastructure | ADR-005 **Accepted**: builds run on a remote Linux build server and CI; no keys on any builder |
| Release signing | ADR-006 **Accepted**: detached signing, keys kept off the build server (D19). Helper scripts written; end-to-end test with throw-away keys **PASS**. Real keys not generated yet |
| Frame-pacing investigation | Plan + read-only script written; NOT TESTED on box |
| Backup / recovery | **Full eMMC backup taken and verified 2026-12-22** (all partitions except userdata; [BACKUP_RECORD](docs/recovery/BACKUP_RECORD.md)). **Partition restore tested on `misc`: PASS.** Loader-mode / MaskROM restore NOT TESTED |
| Kernel | Hardkernel `rk35_14.0.0_master` (6.1) + NEXUS config fragment: **compile PASS** (`6.1.172-nexus`). RTL8821CS Wi-Fi: rtw88 SDIO out-of-tree modules **compile PASS**. Bluetooth path open. Boot NOT TESTED ([KERNEL_EVALUATION](docs/kernel/KERNEL_EVALUATION.md)) |
| Bootloader / Android / launcher | Not started (by design) |
| Firmware image | **None exists** |

## Next steps

1. RAM-only boot test of the NEXUS kernel + DTB (`fastboot boot` or loader mode); needs maintainer approval and a UART or HDMI to observe.
2. Bluetooth path for the RTL8821CS (rfkill + userspace H5, or serdev `hci_h5`).
3. Generate the real release keys on the signing device (ADR-006 step 2).
4. Read root-only kernel data (`/proc/config.gz`, clocks, iomem) in a read-only `adb root` run.
