# Roadmap

Each phase has a gate. The next phase does not start until the gate is met.

| Phase | Goal | Gate to leave the phase | Status |
|---|---|---|---|
| 0 Foundation | Repository, rules, checks | Structure reviewed and pushed | **Done** |
| 1 Hardware research | Evidence-backed hardware spec | SoC, DRAM type, eMMC, PCB, Wi-Fi/BT, partition layout CONFIRMED | In progress: most hardware CONFIRMED (SoC, eMMC, partition layout, Wi-Fi/BT); DRAM is LPDDR and DDR3/DDR4 are excluded by the unit's own loader (which of LPDDR2/3/4/4X not yet known); PCB UNKNOWN |
| 2 Stock backup | Verified backup + restore procedure | Every partition backed up, SHA-256 verified by re-read, restore guide reviewed | [Backup scope](docs/recovery/BACKUP_RECORD.md) excludes userdata and RPMB; `misc` restore PASS, full recovery NOT TESTED |
| 3 Feasibility | Kernel / GPU / VPU / Wi-Fi / Android target decision | Decision report approved by maintainers | Desk study done; ADR-001 accepted (Rockchip BSP 6.1) |
| 4 Boot + kernel | Board kernel + DT, RAM-boot tests | Boots via non-persistent method; recovery proven | Baseline and separate G52 kernels compile/link; diagnostic reaches PID 1 on QEMU virt with the full marker set. The loader's destination is known from disassembly (`kernel_addr_r` rounded to 2 MiB, `0x00a00000`) and, importantly, the image header's `kernel_addr` is **ignored**, so placement was never a lever. Packaging is now proven sound: a stock kernel in a repacked image boots. **Physical boot of a 6.1 kernel remains unproven**, and whether it executes at all is the open question - a status-LED progress channel and a serial console exist to answer it (see [progress channel](docs/recovery/KERNEL_PROGRESS_CHANNEL.md), [serial runbook](docs/recovery/SERIAL_CONSOLE.md)) |
| 5 Android platform | Reproducible AOSP build | Build reproducible from manifest; boots | Blocked, measured 2026-12-29: `android-17.0.0_r2` syncs (164 GB) and Soong bootstraps, but `soong_build` needs 26 GB on a 31.3 GiB shared host and drives it to 25.7% memory stall. Because it analyses the whole tree, no smaller target avoids it. Options are in ADR-009 (proposed) |
| 6 TV interface | Launcher + settings | UI tests pass on device | Minimal permission-free launcher APK and host focus/catalog tests pass; integration, accessibility and hardware acceptance pending |
| 7 Security + performance | Hardening, baselines vs stock | Report with measured data | Not started |
| 8 Hardware validation | Full test matrix | All required rows PASS | Not started |
| 9 Release | Signed release + guides | Release quality gates met | Not started |

Android target: `android17-qpr2-release` (verified 2026-12-18). The first boot baseline is the newest Android that Rockchip's 6.1 vendor userspace supports (ADR-001). Phase 3 desk work ran during Phase 1 because it does not touch the box; maintainer approval still applies before any Phase 4 device test. The phase numbers stay as above (D9), so backup always precedes boot work.
