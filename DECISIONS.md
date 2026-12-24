# Decisions

| ID | Date | Decision | Reason | Evidence |
|---|---|---|---|---|
| D1 | 2026-12-18 | Licence original work under Apache-2.0 | Matches AOSP; permissive for device config and tools | LICENSE |
| D2 | 2026-12-18 | Inventory tool runs commands from one sections file, sent base64-encoded through `adb shell`; nothing is pushed to the device | No device writes; one source of truth for Linux and Windows; easy to audit | scripts/device/inventory-sections.txt |
| D3 | 2026-12-18 | Repository write access through a per-repository SSH deploy key | Narrowest scope; revocable; no long-lived tokens | Repository settings |
| D4 | 2026-12-18 | Rockchip 5.10 kernels are excluded as the final Android 17 kernel | android12/13-5.10 unsupported in Android 17 QPR1+ | source.android.com android-common page |
| D5 | 2026-12-24 | Minimal base; Play and required dependencies only in an authorized licensed profile | Needs a Google licence and certification | docs/android/GMS_AND_PLAY_STORE.md |
| D6 | 2026-12-20 | Keep the vendor Mali Bifrost + Rockchip MPP/RKVDEC2 stack as default until a tested replacement exists | Works on stock (maintainer ADB diagnostics); mainline has no RK3566 HEVC/VP9 decode | docs/research/SOURCES.md |
| D7 | 2026-12-20 | ~~Proposed: BSP 6.1 first, then 6.6~~ **Superseded by D11** (6.6 step dropped) | 6.6 EOL 2028-07-01 is earlier than 6.1 EOL 2029-07-01 | docs/architecture/ADR-001-platform-strategy.md |
| D8 | 2026-12-20 | Evidence classes: CONFIRMED / REPORTED / INFERRED / UNKNOWN / CONFLICTING (INFERRED replaces LIKELY) | Clearer than LIKELY; separates derived facts from guesses | docs/project/ENGINEERING_POLICY.md |
| D9 | 2026-12-20 | Keep phase numbering (2 = backup, 3 = feasibility, 4 = boot); feasibility desk work may run during Phase 1 | Keeps backup before boot work | docs/project/IMPLEMENTATION_PLAN.md |
| D10 | 2026-12-20 | ~~RAM recorded as 8 GB (INFERRED)~~ **Revised the same day:** RAM is 6 GiB (INFERRED, strong) from the live DT memory node; MemTotal is falsified by the vendor | MemTotal 7,887,496 kB exceeds 6 GiB | docs/hardware/HARDWARE_INVENTORY.md |
| D11 | 2026-12-20 | **Accepted:** kernel Rockchip BSP 6.1 (`android14-6.1`), kept long term; Android 14 (rkr6 vendor userspace) first, then 16, then 17 | Only kernel with a Rockchip Android SDK for RK3566 (Radxa ROCK 3C Android 14 manifest); accepted by Android 14–17; supported to 2029-07-01. | docs/architecture/ADR-001-platform-strategy.md |
| D12 | 2026-12-20 | **Proposed:** updates only from the project repo: LineageOS Updater client, fixed URL, project-signed OTA + AVB, vendor/Google updaters removed, bootloader excluded from OTA | Product requirement: updates only from this project; signature checks are what enforce the source | docs/architecture/ADR-002-update-channel.md |
| D13 | 2026-12-20 | **Proposed:** NEXUS Maintenance app = fork of SD Maid SE (GPL-3.0) as a privileged system app, plus new security-check and RAM/performance status modules; no automatic "kill all" | Product requirement: built-in maintenance tool; most complete maintained FOSS cleaner with leanback support | docs/architecture/ADR-003-maintenance-app.md |
| D14 | 2026-12-20 | Raw maintainer diagnostics stay out of the repository; only derived facts are published | Privacy | .gitignore |
| D15 | 2026-12-21 | **Accepted (direction):** stock software is reference only; NEXUS is built from pinned upstream parts (LineageOS ATV, Rockchip 6.1, open TF-A, rtw88, Codec2/MPP from source), binaries only where no open part exists | Stock bootloader, kernel and vendor parts are old and unmaintained; quality cannot be verified | docs/architecture/ADR-004-clean-build-sourcing.md |
| D16 | 2026-12-21 | ~~ADR-002 Q1: separate low-profile public releases repository~~ **Superseded by D18** | Signing, not secrecy, protects the box | docs/architecture/ADR-002-update-channel.md |
| D17 | 2026-12-21 | **Accepted:** rewrite weak parts on evidence; Rust first for new code; kernel Rust drivers deferred to a 6.12+ kernel; closed DDR blob cannot be rewritten | Memory safety; only rewrite where evidence shows a weakness | ADR-004 "Rewrite policy" |
| D18 | 2026-12-22 | **Accepted:** one public repository hosts source, documentation and signed releases (GitHub Release assets + JSON build list) | One place to maintain; larger free CI runners for public repositories; security comes from signatures and the AVB rollback index | docs/architecture/ADR-002-update-channel.md |
| D19 | 2026-12-22 | Phone signing superseded by D20 | Owner requested automation | ADR-006 |
| D20 | 2026-12-24 | VM orchestrates automated signing; independent authorization and key custody required for production | Shared host cannot be the sole release authority | docs/architecture/ADR-006-release-signing.md |
