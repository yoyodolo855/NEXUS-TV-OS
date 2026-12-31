# Repository map

Every tracked file, what it is for, and how it is exercised. This page exists so
nobody has to ask what a file does. Keep it current: a new file without a row
here is an incomplete change.

Counts at the last review: 186 tracked files, of which 81 Markdown, 37 shell,
29 Python, 9 Java, 5 Rust, 5 Kconfig fragments, 2 C.

---

## Root

| File | Purpose |
|---|---|
| `README.md` | Product overview, target hardware, status, doc index |
| `PROJECT_STATUS.md` | Single-source table of what is done and what is not |
| `ROADMAP.md` | Ten phases with the gate that closes each |
| `DECISIONS.md` | Decision record index (D-numbered) |
| `RISKS.md` | Risk register (R-numbered) |
| `KNOWN_ISSUES.md` | Defects and limitations with workarounds |
| `HARDWARE_TEST_RESULTS.md` | On-device test outcomes |
| `BUILD_HISTORY.md` | Current build state; chronology lives in the ledger |
| `CONTRIBUTING.md` | Workflow, commit style, writing style |
| `SECURITY.md` | Vulnerability reporting |
| `LICENSE`, `NOTICE` | Apache-2.0 and third-party attribution |
| `.gitignore` | Excludes build outputs, binaries, backups, keys |

## `.github/`

| File | Purpose |
|---|---|
| `workflows/static-checks.yml` | Single CI job on `ubuntu-24.04`: Rust guard (fmt/test/clippy/build, then the artifact-guard test with its binary), shared performance library (`rustfmt --check` on all four files, `rustc -D warnings`, `clippy-driver -D warnings`, tests), static checks, wrapper tests, Python suites for build/host/product/recovery and a discovery run of `tests/signing`, detached-signing test |

## `device/nexus/rk3566_x88pro/`

| File | Purpose |
|---|---|
| `README.md` | Board product definition and what an AOSP port needs |
| `dts/rk3566-nexus-x88pro.dts` | Board device tree, derived from the live stock tree |
| `diagnostic/init.c` | Diagnostic initramfs PID 1: writes `NEXUS_DIAG` lines to fd 1 **and** `/dev/kmsg`, emits the effective-DT proof block and a pmsg marker, then idles |
| `diagnostic/kexec-load.c` | Opt-in diagnostic utility (`NEXUS_RAMDISK_KEXEC=1` → `/kexec-load`): validates `--kernel/--initrd/--dtb/--cmdline`, prints the legacy arm64 `kexec_load(2)` segment plan, refuses non-regular/oversize/empty inputs; dry-run only, does **not** synthesise a purgatory |

## `kernel/patches/`

| File | Purpose |
|---|---|
| `0001-led-boot-marker.patch` | Diagnostic-only: drives the front-panel status LED high from the kernel's first instructions, as a progress channel with no serial console. Verified to assemble against the pinned tree; not applied by default |
| `0002-rtw88-sdio-8821cs-backport.diff` | The 111-line core delta that makes mainline's rtw88 SDIO driver build on 6.1; the three imported files are fetched from tag `v6.4` and their hashes are in `docs/research/RTW88_SDIO_BACKPORT.md`. Verified to build; not applied by default |
| `0003-rtw88-sdio-8821cs-imported-files.patch` | The three files the backport adds, taken from Linux tag `v6.4`; GPL-2.0 like the kernel itself |
| `README.md` | What each patch is for, its licence, where it came from, and the rule that the pinned tree must be left clean |

## `kernel/`

| File | Purpose |
|---|---|
| `README.md` | Fragment index and build entry points |
| `configs/nexus_x88pro.config` | Product fragment on `rockchip_defconfig` + `android-14.config` |
| `configs/x88-hardening.config` | Hardening: module signature enforcement, BPF/Yama/lockdown, slab and init-on-alloc |
| `configs/g52.config` | Mali-G52 driver selection |
| `configs/diagnostic.config` | Phase 4 diagnostic profile: FIQ `ttyFIQ0`, PSTORE/ramoops, KEXEC, NETCONSOLE, GMAC/PHYLIB, no MMC block |
| `configs/stock-4.19-rk3566.config` | The vendor's own 4.19.172 configuration, extracted from `/proc/config.gz` on the running unit; reference for which drivers and options this hardware actually runs |
| `configs/diagnostic-small.config` | Trims subsystems the diagnostic kernel cannot use (ext4, f2fs, UFS, USB ethernet) to bring the Image under 32 MiB; wireless is deliberately kept because the project policy requires it |
| `configs/isolated-off.txt` | Symbols stripped for the console-only isolated candidate |
| `configs/diagnostic-boot-4.19.config` | Fragment for the stock 4.19 kernel (kexec/netconsole/pstore) |
| `wifi/rtw88/Kbuild.nexus` | Builds only the four RTL8821CS modules from `lwfinger/rtw88` |
| `bluetooth/match.c` | Controller-identity matcher for the RTL8821CS UART row |
| `bluetooth/rtl8821cs-uart.patch` | Adds the UART row the pinned tree lacks |
| `bluetooth/.gitattributes` | Marks the patch/objects binary-safe |

## `launcher/`

| File | Purpose |
|---|---|
| `README.md` | Focus model, label policy, build and test instructions |
| `src/org/nexustv/launcher/FocusModel.java` | Deterministic D-pad grid: direction, wrap/clamp, RTL mirroring, focus memory |
| `src/org/nexustv/launcher/Direction.java` | Physical key enum with RTL semantics |
| `src/org/nexustv/launcher/WrapPolicy.java` | `CLAMP` / `WRAP` |
| `src/org/nexustv/launcher/TileLabelPolicy.java` | TalkBack label contract: never empty, 120 code points, control characters stripped |
| `src/org/nexustv/launcher/AppCatalog.java` | Stable app identities, retention across refresh |
| `src/org/nexustv/launcher/GridFocus.java` | Compatibility holder forwarding to `FocusModel` (CLAMP) |
| `probe/HomeActivity.java` | Minimal Leanback activity; sets content descriptions |
| `probe/AndroidManifest.xml` | Leanback launcher entry, no permissions |
| `tests/FocusModelTest.java` | Plain-Java runner, 16 suites; an oracle that mirrors the model (not independent — the independent coverage is the invariant suite), plus hand-computed edge tables |
| `tests/GridFocusTest.java` | Compatibility test, delegates to the model runner |
| `tests/test_tile_focus.py` | Source-contract checks: no Android import, activity wiring |

## `platform/performance/`

| File | Purpose |
|---|---|
| `README.md` | Purpose, build commands, what is measurable |
| `lib.rs` | `no_std` observation core: `Sample`, `Interval`, `memory_gap_kib` |
| `display.rs` | EDID CTA video-block inspection; VIC 16/63 = 1080p60, 95/96/97 = 2160p30/50/60 |
| `thermal.rs` | One thermal-zone read in millidegrees, bounded to the RK356x sensor range |
| `inspect.rs` | Host-only stdin adapter printing the four display flags |
| `Android.bp` | Unregistered Soong candidate |

## `tools/nexus-diag/`

| File | Purpose |
|---|---|
| `README.md` | What it reports, why each field is there, usage and testing |
| `src/lib.rs` | Parsers for `/proc/version`, `/proc/cmdline`, `/proc/meminfo`, device-tree `reg`/`compatible`/`model`, mountinfo, thermal and pstore listing; renders one report |
| `src/main.rs` | CLI wrapper with `--root` so it can run against a captured tree |
| `src/tests.rs` | 15 tests, including a one-cell `reg` regression, a `MemTotal`/map disagreement and a missing-tree case |
| `Cargo.toml`, `Cargo.lock` | Binary plus library, no dependencies, MSRV 1.75 |

## `tools/nexus-pstore/`

| File | Purpose |
|---|---|
| `README.md` | Verdicts, exit codes and limits |
| `Android.bp` | Soong `rust_library` + `rust_binary` candidates (no AOSP tree here) |
| `src/lib.rs` | Classifies a pstore capture: `DIAGNOSTIC_RAN`, `STOCK_RAN` or `UNDETERMINED`, plus tree tag, proof block, panic and pmsg state |
| `src/main.rs` | Command-line wrapper: reads the files, maps the verdict to an exit status |
| `src/tests.rs` | 12 tests: banner-without-PID1, empty capture, tree states, proof block ends, announced versus surprising panic, JSON, argument parsing |
| `Cargo.toml`, `Cargo.lock` | Binary crate, no dependencies, edition 2021, MSRV 1.75 |

## `tools/nexus-artifact-guard/`

| File | Purpose |
|---|---|
| `README.md` | Manifest format and guarantees |
| `src/main.rs` | Fail-closed pre-signing validation: path traversal, symlinks, size, SHA-256, private-key rejection |
| `Cargo.toml`, `Cargo.lock` | Binary crate, no dependencies, edition 2021, MSRV 1.75 |

## `tools/nexus-boot-verify/`

| File | Purpose |
|---|---|
| `README.md` | Which invariants a boot image must satisfy, the exit codes, and the limits |
| `src/lib.rs` | Header, section arithmetic, DTBO offset, DTBO and FDT magic, arm64 header, RSCE entry SHA-1 (implemented in-crate), optional partition fit |
| `src/main.rs` | Loads one image, prints one line per check, maps the result to an exit status |
| `src/tests.rs` | 34 tests, every image built in the test code, including the stale-DTBO-offset defect this tool exists to catch |
| `Cargo.toml`, `Cargo.lock` | Binary plus library, no dependencies, edition 2021, MSRV 1.75 |

## `tools/dt-compare/`

| File | Purpose |
|---|---|
| `README.md` | Usage, exit codes, a worked example from real `dtc` output, and the limits of the filter |
| `src/lib.rs` | Flattened-device-tree parser (header, reservations, structure and strings blocks), tree model, diff, relevance filter, argument parsing |
| `src/main.rs` | Loads two blobs, prints the report header, maps the result to an exit status |
| `src/tests.rs` | 43 tests, every blob constructed in the test code, including a dozen malformed-blob cases each asserting a specific parse error |
| `Cargo.toml`, `Cargo.lock` | Binary plus library, no dependencies, edition 2021, MSRV 1.75 |

## `vendor/`, `config/`, `bootloader/`, `release/`

| File | Purpose |
|---|---|
| `vendor/manifests/README.md` | Source manifests |
| `vendor/licenses/README.md` | Third-party licence texts |
| `vendor/firmware-inventory/rtl8821cs.sha256` | Firmware names and digests (no blobs) |
| `config/product/excluded.txt` | Packages excluded from the product |
| `config/product/play-core.txt` | Play Core dependency list for the audit |
| `bootloader/README.md` | Bootloader notes |
| `release/README.md` | Release notes and checksums |

## `scripts/`

### `scripts/build/` — reproducible host builds

| File | Purpose |
|---|---|
| `check-kernel-tree.sh` | Shared preflight: pinned commit, clean tree. Never cleans a developer's checkout |
| `configure-x88.sh` | Resolve the product config without building or making keys |
| `build-kernel-nexus.sh` | Product kernel compile |
| `build-x88-test.sh` | Compile-only hardened link with a disposable embedded certificate |
| `build-x88-fcm8.sh` | Incremental FCM 8 experiment from a private copy |
| `check-x88-config.py` | Enforces resolved Kconfig values: default, `--diagnostic`, `--isolated` |
| `build-nexus-dtb.sh` | Compile and verify the board DTB |
| `check-g52.sh` | GPU driver objects only |
| `build-diagnostic-kernel.sh` | Diagnostic kernel, checker before and after compile |
| `build-diagnostic-ramdisk.sh` | Static-PIE initramfs; asserts ELF segments, reproducible. `NEXUS_RAMDISK_KEXEC=1` also adds `/kexec-load` (default list and hashes unchanged) |
| `build-isolated-diagnostic.sh` | Console-only candidate from a pinned diagnostic config |
| `diagnostic-console.sh` | Rewrite a lab DTB copy for UART2 fallback |
| `diagnostic-boot-config.sh` | Dry merge of the 4.19 fragment |
| `check-diagnostic-boot-config.py` | Validate a merged 4.19 config |
| `boot-layout-lab.sh` | Pack an Android v2 fixture; `original`/`uart2` console; `default`/`relocated`/`loader` placement. `loader` declares the `boot_android` destinations (kernel `0x00a00000`, ramdisk `0x0a200000`, DTB `0x0a100000`) and re-reads the packed fields |
| `verify-boot-layout.py` | Rebuild the header from components and echo declared addresses |
| `verify-loader-placement.py` | Read the `loader`-profile header fields back and require the documented values |
| `check-boot-memory.py` | Offline placement screen against stock banks and reservations; env hypothesis (`--env-addr`/`--env-file`) is primary, literal/reference are comparison; the env screen also keeps the kernel off the loader's DTB/ramdisk staging buffers |
| `run-verdict.sh` | Run a verification command and fail unless it prints exactly one pass token; the verdict is the only output a caller reads |
| `check_handoff_artifact.py` | The artifact named in the handoff document matches its recorded size and SHA-256 |
| `lab-isolation.sh` | Apply/audit the 20-node disabled set |
| `lab-tree-marker.sh` | Tag a lab DTB copy with an inert `/reserved-memory/nexus-ramboot-marker` string so a boot can report which of the two embedded copies the loader passed; `apply`/`check` |
| `smoke-qemu.sh` | QEMU virt boot, marker and crash scan |
| `smoke-packed.sh` | Round-trip a packed fixture and smoke it |
| `build-wifi-rtw88.sh` | rtw88 modules from a pinned archive |
| `check-wifi-abi.py` | Module vermagic, dependencies, versioned imports, alias, firmware |
| `check-bt-config.py` | Realtek config UART fields vs stock reference |
| `check-bt-uart.sh` | Object-level UART matcher experiment |
| `build-launcher-grid.sh` | Launcher APK: aapt2 link, javac, d8, alignment check, badging |
| `android-preflight.py` | Standalone Android checkout/build screening |

### `scripts/product/` — offline product checks

| File | Purpose |
|---|---|
| `audit_packages.py` | Compare a package list against the product profile |
| `check_kernel_base.py` | Resolved Kconfig vs the Android 14 FCM 8 base |
| `compare_hal.py` | HAL declarations vs pinned framework matrix rows |

### `scripts/recovery/`, `scripts/backup/`

| File | Purpose |
|---|---|
| `validate_stock.py` | Read-only verification of the recorded stock backup |
| `extract_loader.py` | Extract and verify the RKNS idblock loader from the recorded backup |
| `backup-emmc-adb.sh` | Read-only eMMC capture over ADB |

### `scripts/host/`, `scripts/device/`

| File | Purpose |
|---|---|
| `collect-inventory.sh` | Read-only inventory collector (Linux/macOS) |
| `collect-inventory.ps1` | Same, PowerShell |
| `summarize-inventory.py` | Private offline evidence review of one inventory |
| `inventory-sections.txt` | Sections collected |
| `identity_baseline.py` | Capture and compare the pre/post-run identity baseline (properties, kernel, partition digests, BCB) |
| `check-commit.sh` | Run the static checks against a commit in a temporary worktree, so a commit that is missing part of its intended changes fails locally instead of in CI |

### `scripts/flash/`

These tools change the device, so they are kept out of `scripts/device/`, which is
read-only by policy and enforced by `tests/security/test_readonly_scripts.sh`.

| File | Purpose |
|---|---|
| `box-test.py` | Write one boot image to a device partition with hash checks at both ends, optionally trigger it, and clear the boot command; stops at the first mismatch |

### `scripts/signing/`

| File | Purpose |
|---|---|
| `README.md` | Rehearsal, detached-signing design, APK rehearsal result |
| `phone/nexus-keygen.sh` | Encrypted RSA-4096 key generation on the signing device |
| `phone/nexus-sign.sh` | Confirm, sign, verify, upload; refuses anything but the expected digest |
| `server/nexus-sign-request.sh` | AVB helper and payload signer; queues and waits |
| `vm/rehearse.sh` | Isolated VM AVB rehearsal, disposable key |

### `scripts/diagnostics/`, `scripts/docs/`

| File | Purpose |
|---|---|
| `frame-pacing-snapshot.sh` | Read-only SurfaceFlinger counter snapshot |
| `check_markdown_links.py` | Every relative link and anchor resolves |
| `check_repository_map.py` | Every tracked file is described by this page |

## `tests/`

| Directory | Suites | Covers |
|---|---|---|
| `tests/build/` | 19 files, 189 tests | Layout (including `loader`-placement header readback), memory screen (env hypothesis; `test_boot_memory_cli.py` covers its verdicts and refusals), Kconfig checkers, ACPI/preflight, build wrappers, lab isolation, QEMU wrapper, launcher core, Wi-Fi ABI, kexec-load parser/refusals (`test_kexec_load.py`), the two-copy tree marker (`test_tree_marker.py`), the three documentation guards (`test_repository_map.py`, `test_markdown_links.py`, `test_marker_docs.py`) and the success-token invariant (`test_verdict_tokens.py`) |
| `tests/host/` | 3 files, 14 tests | Inventory summariser, stdin handling, frame-pacing script |
| `tests/product/` | 3 files, 15 tests | Package audit, HAL comparison, kernel base |
| `tests/recovery/` | 5 files, 38 tests | Recovery metadata, stock validation, eMMC backup over a fake adb (`test_backup_emmc.py`: hashes, retry, refusals), loader extraction (`test_extract_loader.py`: RKNS structure, digest pinning, refusal paths), and the runbook sector addresses, pinned to the live GPT so a drifted number cannot reach an operator |
| `tests/device/` | 1 file, 8 tests | Identity baseline capture and comparison against a fake adb (properties, kernel, partitions, BCB) |
| `tests/security/` | 2 files, 12 tests | Read-only audit of scripts; and the unit-identifier guard, which takes its pattern from `run_static_checks.sh` and asserts both the forms that must match (kernel parameter, `ro.serialno` output, `serialno` table row, `fastboot`/`adb -s`) and the text that must not (usage placeholders, variables, RFC 5737 addresses, model names) |
| `tests/signing/` | 3 files, 4+ tests | Artifact guard (takes the compiled binary as the only argument and skips under `discover`; CI runs it directly), detached signing, Wi-Fi module signing |
| `scripts/build/check-aosp-artifacts.py` | Verifies an AOSP product directory produced real images by reading their magic, not by trusting the build's exit status |
| `scripts/build/check-worktree-arch.py` | Fails if any resolved config in a work tree was generated for another architecture, so a stale `Linux/x86` file cannot be read as evidence about an arm64 artifact |
| `scripts/build/repack-boot-image.py` | Rebuilds an Android boot image with one component optionally swapped; `--verify-roundtrip` proves it reproduces the input byte for byte |
| `scripts/build/check-diagnostic-hardening.py` | Verifies hardening implementation symbols are linked into a built `System.map`, not merely selected in the config |
| `scripts/build/aosp-build-guard.sh` | Runs `m` under a free-space floor so a full AOSP build cannot fill a shared host; exit 3 when the floor stops it |
| `scripts/build/aosp-sync-guard.sh` | Runs `repo sync` under a free-space floor so a shared host cannot be filled; exit 3 when the floor stops it |
| `tests/build/run_static_checks.sh` | — | Syntax, ShellCheck, read-only audit, secret scan, unit-identifier and private-address scan, no tracked binaries |

## `docs/` — 81 files

| Directory | Contents |
|---|---|
| `docs/README.md` | Index with the evidence-class legend |
| `docs/architecture/` | Architecture overview, feasibility, ADR-001…ADR-009 (ADR-009 proposed)
| `docs/hardware/` | Inventory, confidence, gap analysis, boot chain, partitions, DT analysis/notes, drivers, stock ROM, intake packet, inventory reports, HOW_TO_RUN_INVENTORY.md |
| `docs/kernel/` | Kernel evaluation, build ledger |
| `docs/android/` | Kernel base, platform bringup, product profile, de-Googled GMS policy, F-Droid integration and TV input/remote support |
| `docs/recovery/` | RAM boot authority, evidence log, U-Boot audit, handoff steps, loader decision tree, cable procedure, failed handoff recovery, boot-log capture, live state, live DT, backup plan/record, restore, next-session runbook |
| `docs/security/` | Security architecture, key management |
| `docs/performance/` | Frame pacing, memory profile |
| `docs/project/` | Engineering policy, implementation plan, status baseline, language/tool review |
| `docs/setup/` | Host requirements |
| `docs/installation/` | Installation guide |
| `docs/research/` | Sources, firmware candidates |

---

## Keeping this map true

1. Any commit that adds, renames or removes a file updates this page in the
   same commit.
2. `scripts/docs/check_markdown_links.py` proves the links here resolve.
3. A file with no row here is treated as a defect, not an unknown.
