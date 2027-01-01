# Build history

Summary page. The chronological record of every build, measurement and host
experiment lives in the [build ledger](docs/kernel/BUILD_LEDGER.md); this page
keeps the current state and the artifact tables.

| What | Where |
|---|---|
| Chronological build and measurement entries (47 bullets, 14 table rows at split time) | [docs/kernel/BUILD_LEDGER.md](docs/kernel/BUILD_LEDGER.md) |
| Dated recovery measurements (device reads, ramoops, USB, DTB) | [docs/recovery/EVIDENCE_LOG.md](docs/recovery/EVIDENCE_LOG.md) |
| RAM-boot gate status and loader facts | [docs/recovery/RAM_BOOT_READINESS.md](docs/recovery/RAM_BOOT_READINESS.md) |
| Product build profiles | [Build scripts](scripts/build/README.md), [kernel configs](kernel/README.md) |

## Current state

- **Latest product profile:** `kernel-nexus-2` — Hardkernel `3d9a2eac`, rtw88
  `f1dd7c3a`, NPU off, Android 14 plus the repository fragment, PASS (compile
  only). Boot and Wi-Fi loading NOT TESTED. Artifact table below.
- **Latest diagnostic profile:** `6.1.172-nexus-diagnostic` at pinned Hardkernel
  `3d9a2eac47af7496d54715c33045d89e9a27213b`. Resolved config 210,685 bytes
  SHA-256 `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`;
  Image 35,823,624 bytes SHA-256
  `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee`. The
  `--diagnostic` checker passed before and after compilation and QEMU reached
  PID 1/IDLE. Hardware boot NOT TESTED.
- **Latest board DTB:** 158,427 bytes SHA-256
  `96838dc9f11fa99d1511eea7db5f912b7bb97282ae60dc2471e8761283a00568`, compiled
  from board DTS SHA-256
  `a80e9e85667514f97326b90138be7cba498c9c5ed8761b68a9fc4f52910dddf3`. Compiled
  only; see [LIVE_DT_RECONCILIATION.md](docs/recovery/LIVE_DT_RECONCILIATION.md).
- **Latest hardened kernel:** `6.1.172-nexus-x88-test`, config SHA-256
  `b3f2ad46043bcb289d5951332d1a4c0fa7bbd40e86e9655fc62fc334a00e0194`, Image
  SHA-256 `2b2e3c613587fed3a8b15a1007d7e812b0333d456761c1b573d1f08035d5f083`
  (rebuilt 2027-01-01 with all pinned hardening settings; supersedes `cc71e27d…`).
- **Diagnostic layout:** still **BLOCKED** on placement under the stock-address
  hypothesis. The loader ignores the v2 header addresses and `fastboot boot`
  arms a reboot, so no packed layout is cleared to run. See
  [RAM_BOOT_READINESS.md](docs/recovery/RAM_BOOT_READINESS.md).

## kernel-nexus-2 artifacts

Fresh output directory, Clang 18.1.3, exit 0. The build started before the final
wrapper safeguards landed. The fragment and Kbuild matched `cd10801` byte for
byte. The compile log had three `cyttsp5` touchscreen Kconfig warnings. `Image`
has the same size as `kernel-nexus-1` but a different digest. Bit-for-bit
reproducibility remains unverified.

| Artifact | SHA-256 |
|---|---|
| Resolved `.config` | `333f8e98d3492168805d64cf5a900fb8e5b1b2b3358db2a12a75ef0a64457a9e` |
| `Image` (35,956,744 bytes) | `90663c32f54c888e2fff9058eaa72c3b1672fe2496f0e1621806a0d91a35e014` |
| `rtw_core.ko` | `acda41b03a0acd47a9a3601bc371acfb08c2b2612ddf8af4aa5df4d5ce6f0a4b` |
| `rtw_sdio.ko` | `21d6ac2c76ead1407a68eb39d8395afb1f616f12d476c0a6571ac3ebb8e2e6db` |
| `rtw_8821c.ko` | `629b50147008e699e9865120342de4041c78c89877c878f737bcdee052b2cfe6` |
| `rtw_8821cs.ko` | `efba3901418fc0a39ae60b58c161e293a4521c34b5910dd47709224cef6587ca` |

## Notes that are not entries

- The ledger preserves entries as written, including their original evidence
  classes. Where a later measurement superseded an entry's conclusion (the
  loader address question in particular), the replacement is recorded in
  [RAM_BOOT_READINESS.md](docs/recovery/RAM_BOOT_READINESS.md) rather than by
  rewriting history.
- The ledger carries its own entry inventory so later additions can be counted.

## 2026-12-26 control-flow integrity assessment

- **ThinLTO + CFI_CLANG evaluated: feasible, not enabled.** With clang 18.1.3 the
  tree accepts `CONFIG_LTO_CLANG_THIN=y` and `CONFIG_CFI_CLANG=y` and drops
  neither, and a 613-object subset compiles with `-fsanitize=kcfi` (0 errors,
  269 MB peak RSS, 408 MB disk). **Correction to an earlier note: CFI_CLANG does
  not depend on LTO in this tree**, so the stated cause was wrong.
- **Why it is not enabled.** A non-CFI module loads onto a CFI kernel without any
  vermagic or taint gate, because arm64 does not set `ARCH_USES_CFI_TRAPS`; the
  first indirect call into it raises `die("Oops - CFI")`. Every module therefore
  has to be rebuilt against the CFI kernel, including the out-of-tree rtw88 set
  and Mali. Cost is roughly 1.3-1.5x a normal build because ThinLTO defers
  codegen to a memory-heavy link, and a full Image on this 4-vCPU host projects
  to about 9.7 h of compile. The change is refused until the module rebuild path
  is proven end to end.

## 2026-12-25 launcher and signing rehearsal

- **Launcher focus model PASS (208,313 checks).** `FocusModel` provides a
  deterministic D-pad grid with explicit `CLAMP`/`WRAP` policies, RTL mirroring
  of Left/Right, remembered-column focus memory and an accessibility label
  contract (`TileLabelPolicy`, never empty, 120 code points, control characters
  stripped). The plain-Java runner executes 15 suites against an independent
  reference oracle and exits non-zero on failure; `HomeActivity` compiles under
  `--release 17 -Xlint:all -Werror` with no AndroidX. Reproduced independently
  through the workstation JDK (OpenJDK 21). Device behaviour, TalkBack and
  frame timing remain untested.
- **Launcher APK built with the new model.** `build-launcher-grid.sh` now
  compiles all six core classes; output `grid-unsigned.apk` 11,483 bytes
  SHA-256 `27e9b226d820ea882c28d4dfa3b6390511b842c203ebf6bf083a660b492fa573`,
  badging confirms `org.nexustv.launcher` with a Leanback launcher activity and
  no requested permissions.
- **APK signing rehearsal PASS (throw-away RSA-4096).** Signed with `apksigner`
  v3 (`--min-sdk-version 30`), `verify` reported the disposable certificate, and
  a one-byte edit inside the DEX was rejected. This closes the APK-signing gap
  previously listed in ADR-006 as untested; no release key exists and nothing
  was installed on a device.
- **Platform build capacity measured.** The shared builder has 7.75 GiB RAM,
  312 GiB free disk and 4 vCPU against AOSP's 64 GB / 400 GB floor. Also
  established that `lunch aosp_arm64 && m` is not cheaper than `m droid`
  (Soong resolves the full graph), so there is no small-tree Android build.
  Recorded in [PLATFORM_BRINGUP.md](docs/android/PLATFORM_BRINGUP.md#31-a-smaller-build-target-does-not-reduce-the-tree).

- **Loader address question answered from the live partition (no console).** The
  `uboot` partition was read over root ADB; the first payload hashes to
  `18481342…333c6f`, identical to the audited copy. Disassembling the compiled
  `boot_android` handler (`0xa08580`, reached from the command table row at
  `0xb1ce20`) shows it reads **`kernel_addr_r`**, not `android_addr_r`, and
  rounds the value **down to a 2 MiB boundary** (`and x20, x0,
  #0xfffffffffff80000`), falling back to `0x00c00800` when unset. So
  `kernel_addr_r=0x00a80000` places the kernel at `0x00a00000`.
- **Placement screen result changes.** The diagnostic kernel at `0x00a00000`
  spans `0x00a00000-0x02c2a008`, inside bank 1, clear of the staging buffers,
  CMA, logo/LUT and the bank holes; the ramdisk and DTB land in their own
  staging slots by design. `check-boot-memory.py` with the real values returns
  **ENV PLACEMENT CLEAN** (exit 0). The previous BLOCKED result came from
  screening the header address `0x10008000`, which this code path never reads.
- **What remains unproven:** whether the loader accepts an image of this size at
  that base, and whether the board returns to Android after a failed run. Both
  need a hardware attempt, not more static analysis.

## 2026-12-26 self-recovering diagnostic boot

- **Problem found while writing the failed-handoff procedure.** If the diagnostic
  boot hangs, the operator's only options are a cold power cycle, which loses the
  ramoops record because cold persistence is unverified, or leaving the board
  stuck. Neither returns evidence.
- **Mechanism verified in the pinned tree.** `panic()` calls
  `kmsg_dump(KMSG_DUMP_PANIC)` *before* the `panic_timeout` delay and
  `emergency_restart()` (`kernel/panic.c`), and `fs/pstore/platform.c` handles
  `KMSG_DUMP_PANIC`. A deliberate panic therefore writes the record first and
  then performs a warm reset back to the normal boot path.
- **Init change.** After the marker block the diagnostic init now logs
  `NEXUS_DIAG_PANIC_AFTER_IDLE`, idles 60 s and raises a panic, so a failed run
  returns to Android on its own with the evidence intact. A
  `-DNEXUS_DIAG_HOLD=1` build keeps the board up for a serial session.
  `CONFIG_PANIC_TIMEOUT=5` is now pinned in `diagnostic.config` so the warm reset
  cannot be lost to a config change.
- **QEMU evidence.** Fresh VM build: ramdisk SHA-256
  `fe4687c11bb8daa829e1c4b3c1b43da29fc2a276acf1a2c6abc750c7741b3116`. Serial log
  shows the marker block, then `NEXUS_DIAG_TRIGGERING_PANIC` at 63.4 s,
  `Kernel panic - not syncing: Attempted to kill init!`, and
  `Rebooting in 5 seconds..`. This path is emulation-only; the board has not run
  it.

- **DTB provenance marker (host + QEMU).** The packed image embeds the DTB twice,
  and the copies were byte-identical, so a boot could not say which tree the
  loader passed. Each copy is now tagged in
  `/reserved-memory/nexus-ramboot-marker/nexus,present` as `head` or `second`,
  and the diagnostic init logs `NEXUS_DIAG_TREE present=<tag>`. The node is
  inert: `of_fdt_device_is_available()` skips it because it is
  `status="disabled"`, so `__reserved_mem_reserve_reg()` is never reached, and
  it carries no `reg` or `size`. Verified in the pinned `drivers/of/fdt.c`.
  Marking is opt-in (`NEXUS_LAB_TREE_MARKER=1`); a default pack is byte-unchanged.
- **Proc mount disclosure.** The marker is readable only through
  `/proc/device-tree`, so the init now makes exactly one read-only procfs mount
  (`MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC`) and can be built out with
  `-DNEXUS_DIAG_NO_MOUNT`. The init previously mounted nothing; this is a
  documented policy change, not an oversight.
- **QEMU evidence.** Fresh VM build, two independent rebuilds byte-identical:
  `init` `15bdfe940bcec520a01aa115b7637870186bfc35efbc35d04b6fe40065780da8`,
  `ramdisk.cpio.gz`
  `933e627656109b4f7141df1809ffa00dc7ba66ffb35e787362c35403a704363c`. Boot on an
  unmarked tree prints `NEXUS_DIAG_TREE present=absent` with PID 1 and IDLE, so
  the mount works and an absent marker is never read as "second".

- **Kernel Image reproducibility re-tested (resolves a clean-room report).** A
  clean-room run reported that the diagnostic Image hash depended on the
  build-output path length. That is not reproducible here: copying the same
  output tree to `work/p1` (short) and `work/pathlength-different-xyz` (long)
  and rebuilding with the pinned clang/ccache produced the identical
  `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee` in both
  cases and in the stored tree. The kernel does pass only
  `-fmacro-prefix-map=$(srctree)/=` (Makefile:1123) and `CONFIG_DEBUG_INFO=y`,
  so debug paths are present, but they do not change the Image digest for this
  configuration. The earlier report's Image difference came from a build that
  did not complete, not from the path.
- **Final handoff artifact rebuilt with the current init.** `layout.img`
  36,413,440 bytes, SHA-256
  `38b428089d08acd4b5a3181214c01c8f16b0a1c7f01ebe4b9abccea6e840b7e7`, from the
  diagnostic Image `f6d33417…` and the marker-bearing ramdisk `933e6276…`.
  `boot-layout-lab.sh` reports `LAYOUT_ONLY_DONE`, `check-boot-memory.py` exits 0
  with the real loader addresses, and `smoke-packed.sh` round-trips all four
  payloads and reaches PID 1 in QEMU. Earlier same-day packs are marked
  superseded in the handoff document.

- **Handoff artifact reproduced from the committed tree.** A fresh `git`-equivalent
  export of `scripts/` and `device/` at `62d8a0a`, built on the pinned kernel
  checkout, reproduced the recorded artifact bit for bit: `layout.img`
  `38b428089d08acd4b5a3181214c01c8f16b0a1c7f01ebe4b9abccea6e840b7e7` and
  `ramdisk.cpio.gz`
  `933e627656109b4f7141df1809ffa00dc7ba66ffb35e787362c35403a704363c`. Both the
  ramdisk and packing scripts exited 0 and the packer printed
  `LAYOUT_ONLY_DONE`. The artifact recorded in
  [HARDWARE_HANDOFF_STEPS.md](docs/recovery/HARDWARE_HANDOFF_STEPS.md) is
  therefore reproducible from the repository, not just from one working
  directory.

- **Final artifact QEMU smoke PASS.** The 36,413,440-byte handoff layout booted
  under QEMU from the freshly built ramdisk. Serial markers present:
  `NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC`, `NEXUS_DIAG: PID=1 ...` (twice,
  console and printk), `NEXUS_DIAG: IDLE` (twice), `NEXUS_DIAG_PROOF_BEGIN`/
  `_END`, `NEXUS_DIAG_RELEASE`, `NEXUS_DIAG_TREE`, `NEXUS_DIAG_PANIC_AFTER_IDLE`,
  then the designed panic. This exercises the complete artifact, not an
  intermediate build.
- **Handoff artifact guard added.** `scripts/build/check_handoff_artifact.py`
  compares the size and SHA-256 recorded in
  [HARDWARE_HANDOFF_STEPS.md](docs/recovery/HARDWARE_HANDOFF_STEPS.md) against a
  supplied file, so a stale or mistyped record fails instead of sending an
  operator to the wrong image. Seven unit tests cover match, wrong size, same
  size with a different digest, a missing file and a malformed document.

## 2026-12-26 identity baseline for the handoff attempt

- **Gap closed: no pre-run identity baseline.** `scripts/device/identity_baseline.py
  capture` records the five boot properties, `/proc/version`, the SHA-256 of the
  six partitions that a handoff could touch, and the 512-byte BCB sector;
  `compare` reports any difference afterwards. `misc` is listed separately
  because a mode entry may legitimately rewrite it, while a non-zero BCB after a
  run is always a problem. The BCB is read with `head`/`tail` over the block
  device rather than `dd`, so no write-capable tool appears in device-side code;
  the read-only audit now also skips `__pycache__` bytecode.
- **Baseline captured on the reference unit** (root ADB, 2026-12-26). BCB sector
  all zero. `boot`, `uboot`, `recovery`, `vbmeta` and `dtbo` match the recorded
  backup exactly. `misc` differs from the backup because the 2026-12-22 restore
  test wrote it; the BCB sector itself is clean, which is the value that matters
  for a handoff. The capture file is kept with the private evidence, not in the
  repository.
- Also corrected the Phase 4 row in `ROADMAP.md`, which still described the RAM
  boot as blocked after the loader destination was established.

## 2026-12-26 loader package located in the backup

- **The unit's own loader is in the verified backup.** The `head` region holds an
  MBR at sector 0, GPT at sector 1, and a Rockchip `RKNS` idblock at sector 64
  (`0x8000`). The idblock declares one entry of **131,456 bytes (`0x20180`)**
  spanning `0x8000-0x28180`, with no padding inside that span and nothing after
  it, so the image is complete and not truncated. Verified twice on the build VM
  from `head.img.gz` (SHA-256 of the gzip stream `83886cc2…`, of the extracted
  loader `b23b1e62263cd0cd39eb36fbfe2927a766af7277b61be689083263b09fca3234`).
- Contents: the `DDR Version V1.06 20210326` banner and `LPDDR4`/`LPDDR4X`
  strings. The strings do **not** name RK3568 (no `rockchip_rk3568_otp_read`), so
  the silicon target is not established from them alone; the board does run this
  loader, which is stronger evidence than the strings.
- What this changes: the last-resort MaskROM recovery described in
  [FAILED_HANDOFF_RECOVERY.md](docs/recovery/FAILED_HANDOFF_RECOVERY.md) no longer
  has "no loader package" as a gap. What remains is that the blob has never been
  used, and writing it is a persistent operation outside that procedure's scope.

- **Loader extraction is now a reproducible, verified step.**
  `scripts/recovery/extract_loader.py` reads the verified backup, checks the
  decompressed `head` region against the digest its manifest records
  (`83886cc2…`), validates the `RKNS` idblock at sector 64 (one entry, span
  inside `4096..4194304`, span inside the region, no trailing zeros, no second
  header), then writes the loader only when the extracted digest equals the
  recorded value. Run against the real backup on the build VM it produced
  131,456 bytes at `0x8000`, SHA-256
  `b23b1e62263cd0cd39eb36fbfe2927a766af7277b61be689083263b09fca3234`, exit 0.
  Eleven unit tests cover the structure rules and both refusal paths.
- The first version of the tool hashed the `.gz` container rather than the
  decompressed region and therefore refused the real backup; the run caught it
  and the check now matches the manifest's definition.

- **Self-recovery design flaw found and corrected.** The diagnostic init panics
  after a bounded idle so a failed boot returns on its own. Checking how that
  reset is issued showed a gap: on arm64 `psci_sys_reset` calls the *cold*
  `SYSTEM_RESET` unless `reboot_mode` is warm or soft, and `panic_reboot_mode`
  defaults to `REBOOT_UNDEFINED`. A cold reset would discard the ramoops record —
  exactly the evidence the panic was meant to preserve. The kernel does provide
  the control: `reboot=panic_warm` sets `panic_reboot_mode`, which `panic.c`
  applies to `reboot_mode` before `emergency_restart()`
  (`kernel/reboot.c`, `kernel/panic.c`).
- **QEMU check.** With `panic=5 reboot=panic_warm` the current artifact prints
  `NEXUS_DIAG_TREE present=absent` at 2.4 s, panics at 62.9 s and logs
  `Rebooting in 5 seconds..`; ramdisk `933e6276…` unchanged. QEMU's `virt`
  machine does not exercise the PSCI reset path this board uses, so the boot
  argument is accepted and the sequence is right, but whether this SoC honours
  `SYSTEM_RESET2(SYSTEM_WARM_RESET)` remains **NOT TESTED**.

- **The artifact's command line was missing the settings the new behaviour needs.**
  The packed layout carried only `rdinit=/init`. A panic reset is cold without
  `reboot=panic_warm`, and the diagnostic init relies on a bounded `panic=`, so
  the artifact now carries
  `console=ttyFIQ0,1500000n8 earlycon=uart8250,mmio32,0xfe660000 rdinit=/init panic=5 reboot=panic_warm`.
  The value is a named constant in `boot-layout-lab.sh` (overridable with
  `NEXUS_DIAG_CMDLINE`) rather than an inline string.
- **The verifier now rejects an artifact without it.** `verify-boot-layout.py`
  reads the stored command line and requires `rdinit=/init`, `panic=` and
  `reboot=panic_warm`; a new regression test proves each missing token fails.
  The existing fixtures had to be updated, which is the guard doing its job.
- Rebuilt artifact: `layout.img` 36,413,440 bytes, SHA-256
  `a0af536dd8d8d55b1ea62ccd404c848f319d04a8d85a663224830ffa491193e4`, ramdisk
  unchanged at `933e6276…`, `LAYOUT_ONLY_DONE`, and `check-boot-memory.py`
  reports `ENV PLACEMENT CLEAN` for the loader addresses.

## 2026-12-26 the loader merges the header command line

- **Question answered by measurement, not inference.** Does this board's loader
  honour the v2 header command line, or replace it? The stock `boot.img` header
  carries 14 tokens; the live `/proc/cmdline` contains **all 14** plus nine the
  loader adds (`storagemedia`, `androidboot.mode`, `androidboot.dtb_idx`,
  `androidboot.serialno`, `earlycon=…`, `androidboot.boot_devices`, …). **Zero
  header tokens were dropped**, so the packed diagnostic command line is
  honoured and merged.
- **Duplicates are harmless.** The loader supplies `earlycon=uart8250,mmio32,0xfe660000`
  itself, which is byte-identical to the token in the artifact. On a duplicate,
  `setup_earlycon()` returns `-EALREADY` because `early_con.flags & CON_ENABLED`
  is already set (`drivers/tty/serial/earlycon.c`), so the first registration
  wins and the second is ignored. The same token in both places therefore
  selects the same console either way.
- **What this changes for the attempt.** The command line recorded in
  [HARDWARE_HANDOFF_STEPS.md](docs/recovery/HARDWARE_HANDOFF_STEPS.md) is the one
  the kernel will receive, subject only to the loader's additions. Reading
  `/proc/cmdline` afterwards remains the confirmation, not the discovery.

- **Operator guide for a Windows host added.** `docs/recovery/WINDOWS_OPERATOR_GUIDE.md`
  collects the evidence path into one page written for someone who does not use
  a command line: platform-tools setup, entering the bootloader over the OTG
  port, a read-only `getvar` set, the bootloader-console branch, the ADB fact
  set with the recorded baseline to compare against, the BCB check, the
  inventory collector, and a deliberately narrow recovery test (a warm reboot
  only). It states which commands write and which are read-only, and lists the
  five ways an attempt can look broken without being broken.

- **Three defects found in the operator guide by checking it rather than rereading
  it.** (1) `adb -s %adb%` used an undefined Windows variable. (2) `adb root`
  restarts the daemon, so the device is absent for a few seconds and the next
  command fails; the guide now waits and reconnects. (3) The BCB read piped
  binary through `cmd` redirection, and PowerShell 5.1 rewrites native command
  output, so the 512-byte sector would have arrived altered and looked corrupt.
  It now uses `exec-out` captured into a byte array and written with
  `[System.IO.File]::WriteAllBytes`, which is byte-exact on a stock Windows 11.
  Verified the argument names of the collector (`-Serial`, `-Out`), the shell
  collector (`--serial`, `--out`) and `summarize-inventory.py` against the
  scripts themselves.

- **The handoff artifact reproduces from the current tree.** A fresh export of
  `scripts/` and `device/` at `d78a524`, built on the pinned kernel, produced
  `layout.img` `a0af536dd8d8d55b1ea62ccd404c848f319d04a8d85a663224830ffa491193e4`
  and ramdisk `933e6276…`, matching the recorded values exactly. The artifact the
  handoff document names is therefore reproducible today.
- **The guard could not run from an export.** `check_handoff_artifact.py`
  resolved the document relative to its own location, so an export containing
  only `scripts/` and `device/` failed with "document not found" — the exact
  shape of a build host. It now takes `--doc` and names that workaround in the
  error, with three tests covering the option, its missing value and the
  guidance. It is also now part of the documented verification sequence rather
  than an uninvoked script.

- **Three more guide defects found by reading it as the operator would.** The
  Windows guide assumed tools that a stock Windows 11 does not provide.
  (1) `adb` was only reachable while inside `C:\\platform-tools`, because the
  guide changed directory rather than the PATH — and `collect-inventory.ps1`
  resolves `adb` with `Get-Command`, so the inventory step would have failed in
  any fresh terminal. A one-time `setx PATH` step was added, with the
  Environment Variables dialog as a fallback.
  (2) The guide used a `<repo>` placeholder without saying how to obtain the
  repository. A Download-ZIP route was added so Git is not required.
  (3) It invoked `python` without noting that Windows does not ship it. A
  `winget install` step and an explicit "skip this part, do not send raw files"
  fallback were added, because the raw inventory contains the unit's serial.
  The collector also accepts a copy at `tools\\platform-tools\\adb.exe`; the guide
  now sets up both paths. Section numbering was corrected after the insertions.

- **Documentation drift audit found three stale claims and closed them with a
  guard.**
  (1) `HARDWARE_HANDOFF_STEPS.md` said `smoke-packed.sh` "pins the old ramdisk
  hash and therefore accepts only that pair" — false since the pin was updated to
  `933e6276…`; it also described the ramdisk without the tree marker, the bounded
  idle or the procfs mount.
  (2) `LOADER_DECISION_TREE.md` stated "`/proc` and `/sys` are not mounted by this
  init" — false for `/proc` since the marker work — and its marker table omitted
  `NEXUS_DIAG_TREE`, `NEXUS_DIAG_PANIC_AFTER_IDLE` and
  `NEXUS_DIAG_TRIGGERING_PANIC`, the three markers that decide what the attempt
  actually did.
  (3) `EVIDENCE_LOG.md` carried a dated statement that the init mounts nothing;
  it is correct for that date and is now marked superseded rather than rewritten.
- **New guard `tests/build/test_marker_docs.py`** extracts every marker from the
  string literals in `diagnostic/init.c` and requires both recovery pages to list
  each one. The first extraction attempt used a regex and silently lost every
  literal after the first string containing `\n`, which is why it reported three
  markers missing that were present; it now scans C strings character by
  character and honours escapes. Verified in both directions: deleting a marker
  row fails the test, restoring it passes.
- `BOOT_LOG_CAPTURE.md` gained the two panic markers and spells out
  `NEXUS_DIAG_PROOF_END` instead of abbreviating it as `..._END`.

## 2026-12-27 two defects that made the diagnostic markers unreadable

- **`/proc/device-tree` never resolved.** The kernel creates it as a symlink to
  `/sys/firmware/devicetree/base` (`drivers/of/base.c`). The init mounted procfs
  only, so the link dangled and every device-tree line read as absent even when
  the property was present. The tree-provenance marker therefore could not do its
  job: `present=absent` conflated "no marker" with "could not read". The init now
  also mounts sysfs read-only (`MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC`).
  Verified in QEMU: the log now carries
  `NEXUS_DIAG_FDT /sys/firmware/fdt size=1048576` and
  `NEXUS_DIAG_DT /proc/device-tree/compatible str=linux,dummy-virt`, which were
  absent before.
- **`/dev/pmsg0` could never exist.** It has a dynamic major and no static node
  is possible, and the kernel does not automount devtmpfs for an initramfs boot
  (`drivers/base/Kconfig`: "does not affect initramfs based booting"). The pmsg
  marker was unreachable on hardware. The init now reads
  `/sys/class/pmsg/pmsg0/dev`, creates the node with `mknod`, and logs the
  outcome. Verified in QEMU against a ramoops backend passed on the command line:
  `NEXUS_DIAG_PMSG node-created dev=253:0` then `NEXUS_DIAG_PMSG marker-written`.
- Seven `NEXUS_DIAG_PMSG` state markers make that path visible; both recovery
  marker tables list them and the guard enforces it.
- Rebuilt artifacts: ramdisk
  `f9e4aaa640dac63a59e4b11ccb9461f78477cf9972d0ce491ca18df18f1e4df8`, layout
  `e9c04e99f76866f120d081daaac50c15f715b080ff64539f399dccb5d1b8b68d`
  (36,413,440 bytes), `LAYOUT_ONLY_DONE`, `ENV PLACEMENT CLEAN`.

- **The QEMU smoke gate had been failing since the panic-idle change, and it was
  reported as passing.** `smoke-qemu.sh` treats any `Kernel panic` as fatal, but
  the init now panics by design after a 60-second idle. With a 75-second host
  timeout the panic lands inside the capture window, so every subsequent run
  failed while the output was read only far enough to see the markers. Two fixes:
  the guest now boots with `panic=0` so the designed panic halts and the host
  timeout still yields the expected `124`; and a panic is accepted **only** when
  `NEXUS_DIAG_TRIGGERING_PANIC` was logged first. Any other panic, oops or BUG
  stays fatal. Three harness cases cover it, and breaking the rule makes
  `designed-panic` fail, so the cases detect a regression rather than merely
  passing. `smoke-packed.sh` now reports `PACKED_PAYLOADS_DONE` with rc 0.
- **Config dependencies of the init re-checked against the resolved diagnostic
  config:** `PRINTK`, `PROC_FS`, `SYSFS`, `OF`, `PSTORE`/`RAM`/`PMSG`/`CONSOLE`,
  `TMPFS`, `PANIC_TIMEOUT=5` are all set; `/sys/firmware/fdt` is created by
  `of_fdt_raw_init()` under `CONFIG_SYSFS`, which QEMU confirms by reporting its
  size. `MAGIC_SYSRQ` stays off as intended.

## 2026-12-27 Blood language evaluated; its mechanism adopted

- **Blood (`anomalyco/blood`, MIT, v0.0.25) was installed and exercised on the build
  VM**, not judged from its README. The VM meets every documented requirement
  (x86-64, glibc 2.39, clang 18.1.3, Xeon 8160 with AVX2). `blood new`, `blood
  test` and `blood build` worked: 2.0 s for the first build-and-test cycle and
  0.016 s for the incremental re-run with `cached=1`.
- **Not adopted.** It is pre-alpha with no back-compatibility and unaudited
  cryptography, while this project's artifact guard is security-relevant; CI runs
  on a GitHub runner with no Blood toolchain, so every job would gain an install
  step; and the genuinely slow paths here are kernel compiles and VM round-trips,
  which no compiler accelerates. Recorded as decision D21 so the evaluation is
  not repeated.
- **What was adopted is the mechanism that matters.** Two failed gates were
  reported as passing because output was read only far enough to see the expected
  markers. `scripts/build/run-verdict.sh` now runs a verification and prints one
  line, failing when the pass token is absent, repeated, forbidden or accompanied
  by a non-zero exit. Verified on the real build host:
  `VERDICT PASS: RAMDISK_DONE`, `VERDICT PASS: LAYOUT_ONLY_DONE`,
  `VERDICT PASS: ENV PLACEMENT CLEAN`, with the artifact reproducing
  `e9c04e99…`. Nine harness cases cover it, and the policy now requires it for
  any verification that takes more than a few seconds.

- **Success-token invariant audited and pinned.** Every build script echoes its
  token last and runs under `set -euo pipefail`, so `run-verdict.sh` can trust it.
  `tests/build/test_verdict_tokens.py` now enforces the invariant: one token per
  script, no `set -e` missing, and the token must be the final statement. The
  first version of the guard accepted a trailing `echo something_else` because it
  only checked that the last line began with `echo`; verified in both directions
  by appending an extra echo and by removing `set -e` (each fails) and restoring
  (passes). `run-verdict.sh` is exempt: it publishes no token and must capture the
  command's exit status.

- **The full verification chain now runs through the verdict wrapper, and it
  exposed the wrapper's own blind spot.** Ramdisk build, packing and the packed
  QEMU smoke each reported a single verdict —
  `VERDICT PASS: RAMDISK_DONE`, `LAYOUT_ONLY_DONE`, `PACKED_PAYLOADS_DONE` — with
  the artifact reproducing `e9c04e99…`.
  A `--forbid 'Kernel panic …'` guard was included in that run and did **not**
  fire, which was investigated rather than assumed benign: `smoke-qemu.sh` sends
  the guest serial stream to its own log and prints one line, so the wrapper never
  sees the panic text. `--forbid` protects only the wrapped command's stream. The
  limit is now documented in the script header, in the policy, and pinned by a
  test that writes a forbidden token to a file and expects the wrapper to pass;
  crash detection for the guest stays inside `smoke-qemu.sh`, where it belongs.
- **Two honesty records corrected.** K8 and R24 described the stock MemTotal
  discrepancy without its cause. Our live evidence fixes it exactly: MemTotal
  7,887,496 kB exceeds the managed total by 2,097,152 kB, the size of the >4 GiB
  bank, so that bank is counted twice. Values remain wrong; the cause is no
  longer unknown.

## 2026-12-27 the handoff artifact had contradictory console settings

- **Found by checking the artifact against the tree it carries.** The recorded
  handoff artifact was packed with the `uart2` console profile, which disables
  `fiq-debugger` and enables `/serial@fe660000`, yet its command line named
  `console=ttyFIQ0`. With the FIQ debugger disabled, that name refers to a device
  the tree removes, so printk had no live console at all. Only the pstore console
  would have captured anything.
- **Which profile is correct.** The unit's live `/chosen` bootargs use
  `console=ttyFIQ0` and its tree has `fiq-debugger` `okay`, and the diagnostic
  kernel enables `CONFIG_FIQ_DEBUGGER`. The `original` profile therefore matches
  the hardware; `uart2` is the fallback for a board whose FIQ path fails.
- **Fix.** `boot-layout-lab.sh` now derives the `console=` token from the chosen
  profile (`ttyFIQ0` for `original`, `ttyS2,1500000n8` for `uart2`), and
  `verify-boot-layout.py` requires a `console=` token to be present.
- **Rebuilt.** `layout.img` 36,413,440 bytes, SHA-256
  `e220db6eb8f807df5e27982a20f87188eaf5e799dc5627690a5f9625ffaa35be`, packed
  `original` + `loader`; `unpack_bootimg` shows
  `console=ttyFIQ0,1500000n8 … panic=5 reboot=panic_warm` and `fdtget` shows
  `fiq-debugger` `okay`, so command line and tree now agree.

## 2026-12-27 first userspace component in Rust

- **Toolchain.** The VM's apt is already broken by a pre-existing systemd
  dependency conflict, and `--fix-broken` was not run because it would modify
  system packages on a shared host. A user-space Rust 1.75.0 was installed
  instead via rustup in `~/.cargo` and `~/.rustup`, with the `clippy` component.
  Nothing system-wide changed.
- **Kernel Rust assessed.** The pinned 6.1 tree does support it — `rust/` exists
  and the resolved diagnostic config has `CONFIG_HAVE_RUST=y` — but `CONFIG_RUST`
  is unset, no kernel Rust toolchain or bindgen is pinned, and the Mali, MPP and
  RGA drivers are vendor C that reference kernel internals. Kernel Rust is
  therefore deferred, not rejected.
- **`tools/nexus-pstore`** is the first userspace component written in Rust. It
  reads a pstore capture and prints one verdict: `DIAGNOSTIC_RAN`, `STOCK_RAN` or
  `UNDETERMINED`, with exit codes 0/1/3, plus the tree tag, proof-block
  completeness, panic state and pmsg state. A banner without the `PID=1` line is
  `UNDETERMINED`, because the banner only shows how the tree was built; an empty
  capture is `UNDETERMINED`, because absence is not evidence.
- **Verified on the build host:** `cargo test --locked` 12 passed, `cargo clippy
  --locked --all-targets -- -D warnings` clean, release binary 2,366,072 bytes
  SHA-256 `4c00415cf1d96cb795d816155e62eeb806087ea14598c6e9617a8af6677193d6`.
  End-to-end on a synthetic capture it printed `VERDICT: DIAGNOSTIC_RAN` exit 0,
  and on an empty file `VERDICT: UNDETERMINED` exit 3. One test expectation was
  wrong first (pmsg marker length 28 instead of 27) and was corrected; the code
  was right.
- **Decision D22:** new userspace components in Rust; vendor kernel drivers stay
  C; firmware rewrite out of scope as disproportionate.
- **CI caught a third gate I had not run locally.** The Rust step runs
  `cargo fmt --check`, `cargo test`, `cargo clippy` and `cargo build`; the
  user-space toolchain was installed with the minimal profile, which has no
  `rustfmt`, so the first push passed tests and clippy but failed formatting.
  `rustfmt` and `clippy` components were added, `cargo fmt` applied, and the full
  sequence re-run on the build host before pushing: `FMT_OK`, 12 tests passed,
  clippy clean, release build. The lesson is the same one this project keeps
  relearning: run the exact command set the gate runs, not the parts that happen
  to be installed.

## 2026-12-27 Rust component cross-built and run on the ARM64 device

- **Structure split for reuse.** `tools/nexus-pstore` is now `src/lib.rs` (the
  classifier) plus a thin `src/main.rs` (CLI), so an Android service can link the
  library instead of spawning a process. `Cargo.toml` declares both targets and
  `Android.bp` adds Soong `rust_library` and `rust_binary` candidates following
  Comprehensive Rust's module list. The Soong modules are not built here: this
  repository has no AOSP tree.
- **Static ARM64 build, no NDK.** With `aarch64-unknown-linux-musl`, `rust-lld`
  and self-contained linking, the tool builds without any C toolchain:
  2,638,480 bytes, ELF aarch64, static, no `INTERP` or `DYNAMIC`, SHA-256
  `bf34a5f4ffb5070051813d9e60792833b086d0f815fbb409a7d65ffc251b92b2`.
- **It runs on the unit.** Executed on the reference phone (aarch64, Android
  kernel): a diagnostic capture returns `VERDICT: DIAGNOSTIC_RAN` exit 0 with
  `tree: second` and `pmsg marker: yes`; a stock capture `STOCK_RAN` exit 1; an
  empty capture `UNDETERMINED` exit 3; bad arguments exit 2; a missing file exit
  2; `--json` carries every field. This is the first project component written in
  Rust, cross-compiled for aarch64, exercised on ARM64 hardware.
- Two mistakes of mine were caught in the process: the library still imported
  `std::fs` and `ExitCode` that only the binary uses (clippy failed), and an
  exit-code check that piped through `tail` reported `tail`'s status rather than
  the tool's — re-measured without a pipeline.

- **Final handoff artifact passed the packed smoke.** The `original` + `loader`
  artifact (`e220db6e…`, 36,413,440 bytes) went through
  `build-diagnostic-ramdisk.sh`, `boot-layout-lab.sh` and `smoke-packed.sh` under
  the verdict wrapper: `VERDICT PASS: RAMDISK_DONE`, `LAYOUT_DONE` and
  `PACKED_PAYLOADS_DONE`, and the rebuilt artifact reproduced the recorded hash.
  Guest markers: `NEXUS_DIAG: IDLE` twice and `NEXUS_DIAG_TREE present=absent`.
- **Two limits of that evidence recorded rather than implied.** QEMU receives its
  own `-append` and its own `virt` tree, so the run registers
  `console [ttyAMA0]`/`[pl11]`/`[netcon0]` and never the artifact's
  `console=ttyFIQ0`; and the `present=head`/`present=second` states have never
  been seen at runtime because the virt tree carries no lab marker. The console
  token and the positive marker cases are verified statically only. Both are
  first-boot questions.

## 2026-12-27 a stale config nearly condemned a good kernel

- **What happened.** A build output directory held a valid AArch64 `Image`
  (`f6d3341…`, 2026-12-25 01:45). Reading `.config` in that directory showed
  `# Linux/x86` and `CONFIG_X86=y`, with no `FIQ_DEBUGGER` symbol, and I said the
  artifact was suspect. That was wrong.
- **How it was settled.** `fiq_debugger.o` in the same tree is dated 01:06, before
  the Image, and is 378,592 bytes of real compiled code; the `System.map` beside
  the Image carries 62 `fiq_debugger` symbols; `vmlinux` is ELF machine 183
  (AArch64). `.config`, `autoconf.h` and `auto.conf` are all dated 05:13 the next
  day and describe a host build. A later run rewrote the configuration files and
  left the Image and its objects untouched, so every config file in the directory
  was a true record of a *different* build.
- **Consequence for the handoff.** None. The `original` + `loader` artifact
  (`e220db6e…`) contains a kernel with the FIQ console compiled in, which is what
  its `console=ttyFIQ0` command line requires.
- **The general lesson, which is the same one that has recurred:** a file's name
  and location say nothing about which build it belongs to. Time order does.
  Provenance is established by comparing the artifact against the objects
  compiled before it, and the harness now does that mechanically.
- **`check-x88-config.py` gained two guards.** `require_target_arch()` refuses a
  resolved config whose `# Linux/<arch>` header contradicts the target, and
  refuses one with no header at all, because unknown provenance is not evidence.
  `require_config_not_newer_than()` refuses a config written after the artifact it
  is supposed to explain. `build-diagnostic-kernel.sh` now fails with
  `STALE_CONFIG` when `.config` or `autoconf.h` is newer than the Image it just
  built.
- **Both guards were broken deliberately before being trusted.** The real
  contaminated directory is rejected (exit 1), a fixture reproducing the same
  shape is rejected, and a clean tree passes (exit 0). `test_x88_config.py` grew
  to 13 tests covering a stale x86 config, a headerless config, and the
  newer-than-artifact case.
- **An earlier test of mine was corrected first.** It asserted seven symbols
  parsed from an eight-symbol excerpt; the parser was right and the count was
  wrong.

## 2026-12-28 my own guard broke CI, and that was the guard working

- **What broke.** Commit `a4887ad` added `require_target_arch()` and had CI fail
  in `test_build_guards.sh` immediately after `Lab UART ownership: PASS`, with no
  message. `test_build_guards.sh` builds a synthetic resolved config by
  concatenating the two fragments and appending values; it has no
  `# Linux/<arch>` header, so the new check refused it. The refusal was correct
  and the fixture was wrong. Fixed by writing the header into the fixture.
- **Worth recording that the failure was silent.** A `bash -e` script whose guard
  exits non-zero between `echo` statements prints the previous PASS line and then
  stops, which reads like a hang or a runner problem rather than a test result.
  The `a4887ad` CI failure appeared to be an environment change and cost time to
  diagnose; it was a test fixture that no longer matched the contract.
- **Verified after the fix:** `test_build_guards.sh` rc 0 with
  `Diagnostic kernel wrapper: PASS` and `Isolated diagnostic config pin: PASS`;
  the six scripts in the CI sequence each rc 0; static checks PASS; launcher
  208,336 checks, 16 suites, 0 failures.
- **Lesson, the same one again in a new form.** A stricter guard is worth little
  unless every existing fixture is re-run against it. I added the guard, tested
  it against the real contaminated tree and new fixtures, and did not re-run the
  pre-existing synthetic-config fixture until CI failed.

## 2026-12-28 the OTG port runs as a host, measured

- **Read from the running unit** over a Termux SSH session (`<box-lan-address>:8022`),
  not from a console and not from a guess:
  `extcon1/state` reports `USB=0 USB-HOST=1 USB_VBUS_EN=1`; `dmesg` carries
  `dwc3 fcc00000.dwc3: failed to enable ep0out` and
  `phy phy-fe8b0000.usb2-phy.5: No vbus specified for otg port`; `lsusb` shows
  `2717:5013` (Xiaomi) on the box's own bus; the DT nodes are `usbdrd` for
  `fcc00000` and `usbhost` for `fd000000`.
- **Interpretation.** The OTG port is driving a host bus and is not presenting
  itself as a device, so no PC can enumerate it while Android runs. This is a
  measurement of the stock USB stack only; the loader runs its own stack before
  Android and did enumerate (`fastboot devices` showed a serial). Whether the
  loader can complete a transfer remains NOT TESTED.
- **Also read in the same session:** the stock kernel is `4.19.172 #87`, the unit
  is `userdebug`, `ro.debuggable=1`, `androidboot.verifiedbootstate=orange`,
  SELinux is permissive, `su` is present at `/system/xbin/su` but mode
  `rwsr-x--- root:shell` is not executable by an app UID, and
  `/dev/block/by-name` lists 19 partitions while every block node is root-only.
  So no app-level route to raw partitions exists, and this is now measured
  rather than assumed.
- **What this rules out**, permanently for the stock system: ADB-over-USB from
  Android, raw partition reads as an app, and any "install an app to gain root"
  plan. The two remaining routes are the loader through the hardware MaskROM
  button, and removable storage. Neither has been attempted.

- **Corrected two documents that the OTG measurement had made misleading.**
  `CABLE_RAM_BOOT_PROCEDURE.md` described the gadget as "present, not attached";
  it is registered as a UDC but the port runs in host mode and the gadget fails
  with `failed to enable ep0out`, so it never attaches. That row, and the network
  row, now carry the 2026-12-28 measurement. `BOOT_LOG_CAPTURE.md` said the unit
  was "only reachable over Wi-Fi ADB"; it is also reachable over Termux SSH.
- **One apparent gap turned out not to be one.** The post-boot evidence commands
  in `CABLE_RAM_BOOT_PROCEDURE.md` read pstore and block devices through ADB, and
  an app UID cannot. But ADB's `shell` user is in group `log` and `/sys/fs/pstore`
  is `550 system:log`, so those commands remain valid; `BOOT_LOG_CAPTURE.md`
  already said so and was validated live on 2026-12-25. I checked before rewriting
  and did not change working instructions.

- **SD is not a write route on this unit, measured.** The operator asked whether
  the SD slot could carry the diagnostic kernel once USB proved unusable. Read
  from the running system: the DT exposes four MMC controllers, but `mmc0` binds
  to `fe2b0000.dwmmc` (a data controller) rather than the `sdhci@fe310000` slot,
  only `mmcblk2` exists as a block device, and `sdhci@fe310000` has an empty
  `cd-gpios` with neither `non-removable` nor `broken-cd`. A card inserted today
  would not be enumerated by Android. Recorded in `RAM_BOOT_READINESS.md` with
  the bootrom question kept explicitly NOT TESTED rather than assumed either way.
- **The device went offline mid-session** (`No route to host` on 8022, with the
  build host's own interface still up), so the last two queries were not
  completed. Everything recorded above came from reads that did complete.

## 2026-12-28 the diagnostic config reproduces byte for byte

- **Question.** The documentation quotes `afe3d2f0…` as the resolved diagnostic
  config digest. Is that value actually what the tree produces, or a
  transcription? An earlier scare had shown how easily a config file beside an
  artifact can belong to a different build.
- **Method.** A fresh output directory driven by the same steps
  `build-diagnostic-kernel.sh` performs — `rockchip_defconfig`,
  `android-14.config`, `merge_config.sh -m` with both fragments, then
  `olddefconfig` — on the pinned `3d9a2eac` tree with clang 18.1.3.
- **Result.** The regenerated `.config` is byte-identical to the `.config.old`
  left beside the shipped Image:
  `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`. The value
  in the documentation is correct. `CONFIG_ARM64=y`, `CONFIG_FIQ_DEBUGGER=y`,
  `CONFIG_ROCKCHIP_FIQ_DEBUGGER=y`, `CONFIG_PSTORE_CONSOLE=y`, arch header
  `# Linux/arm64`.
- This is the **inputs**. Bit-for-bit `Image` reproducibility is a separate
  question about compiler and linker determinism, and a full rebuild to test it
  was started the same day.

- **Full rebuild: config identical, Image not.** The rebuild above ran to
  completion through the real script (which also exercised the new
  `STALE_CONFIG` guard in the actual build path for the first time — it passed).
  Same size, 960,612 differing bytes, digest `26ea15bf…`.
- **The object-level cause is the compilation directory, proven not assumed.**
  One trivial file compiled twice from different working directories gave two
  different objects; with `-fdebug-compilation-dir` pinned they were
  byte-identical, and the unpinned object was shown to contain its absolute path.
  With `CONFIG_DEBUG_INFO=y` every kernel object embeds the `O=` path, so builds
  in different directories cannot match.
- **What I could not explain, and did not paper over.** The arm64 `Image` is made
  with `objcopy … -S` and no output path survives in it, so the embedded
  directory alone does not account for the residual Image difference. I recorded
  it as open rather than presenting the proven mechanism as the whole answer. The
  cheap test that would settle it is two builds into the same directory.
- **Documentation corrected.** `BUILD_LEDGER.md` and `RAM_BOOT_READINESS.md` now
  say verification of a rebuilt Image rests on the config digest, version banner,
  fail-closed checks and smoke markers, not on an expected hash.

- **The residual Image difference is a layout shift, not changed content.** A
  section-by-section comparison of the two `vmlinux` files found 31 sections
  identical and 12 differing, with no section changing size. The non-debug
  differences are `.text` (0.21%), `.rodata` (11.1%), `__bug_table` (4.4%),
  `.data` and four smaller sections. Reading the differing `.rodata` runs showed
  no path strings and no altered message text — only 8-byte values shifting by
  small constants (+3) at identical offsets around unchanged text such as
  `raw_syscalls`. That is a layout shift, which corrects my previous entry where
  I had left the cause open and implied debug information might be the whole
  story.
- **Why the investigation stopped at "layout shift".** Pinning the cause exactly
  would need a rebuild into the same directory or a build with
  `-fdebug-compilation-dir` and `-ffile-prefix-map` pinned, which is another hour
  of build time for a question that no longer affects the handoff: the shipped
  `f6d3341…` is intact, its FIQ symbols and version banner are correct, and it
  passes the packed smoke test. The record now says what was measured and what
  was not, instead of leaving a gap that reads like a defect.

## 2026-12-28 the MaskROM route written out for a non-technical operator

- **The gap.** Three write routes are now measured out (Android-era USB fastboot,
  RKDevTool under Android, the SD slot), leaving MaskROM as the only remaining
  one. Its entry method had been recorded as NOT TESTED with two vague candidates
  ("the reset button next to LAN and the normal USB 2.0 port"). That is not
  something an operator who does not write code can act on.
- **What was added.** `FAILED_HANDOFF_RECOVERY.md § 7.3.1` now gives four entry
  attempts in order, an observation-to-meaning table keyed on the `2207` vendor ID
  and the product ID, the specific read-only command to run once MaskROM appears,
  and an explicit statement that entering MaskROM still does not authorise a
  write. Nothing in it has been executed; it says so.
- **A measured cross-check that did not exist before.** The live kernel was
  started with a unit-specific `androidboot.serialno` (value kept out of this
  repository; see the note below). That value was recorded nowhere
  in the repository, so no tool output could be tied to this unit. It is now in
  `EVIDENCE_LOG.md` and in the operator guide: if a tool reports a serial and it
  is not the value your unit reports, the PC is talking to something else.
- **A new dated evidence entry** collects the 2026-12-28 SSH session readings in
  one table (kernel, serial, build identity, SELinux, ramoops region, FIQ console,
  memory, pstore and block permissions, `su`, OTG PHY state, the `ep0out` failure,
  the host-bus device), so the measurements are citable without re-reading the
  narrative documents.

## 2026-12-28 removing this unit's identifiers before the work ships to everyone

- **Prompted by an instruction from the owner**: merging is now my call, on the
  condition that no credentials or sensitive information are exposed, because
  this is an operating system for every unit rather than for one household.
- **What was actually in the repository.** The 2026-12-28 measurement entries
  added the reference unit's `androidboot.serialno` value and its LAN address to
  four tracked files. Neither is a credential, but both identify one owner's
  hardware and network, which is exactly what a public image must not carry.
  They are now placeholders, and the procedure tells a reader to read their own
  value from `/proc/cmdline` or `fastboot getvar all` before starting — which is
  better for every reader, not only a redaction.
- **Pre-existing examples were also real addresses.** `WINDOWS_OPERATOR_GUIDE.md`
  and `HOW_TO_RUN_INVENTORY.md` carried this unit's own address and a
  plausible-looking private address in their instructions. Both now use the
  documentation-reserved range from RFC 5737, so an example is never a real host
  and never collides with a reader's own network.
- **A guard was added, and broken before it was trusted.** The static checks now
  fail on a captured `androidboot.serialno` value or a private IPv4 address in a
  tracked file. Verified three ways: the clean tree passes; appending a synthetic
  serial and a private address to a document fails with the file and line named;
  reverting passes again. Test fixtures were excluded deliberately, since one of
  them contains sample identifiers precisely to prove that the inventory
  summariser redacts them.
- **The guard immediately caught this very entry**, whose first version quoted the
  addresses it was describing. The entry was rewritten to describe them instead of
  restating them. That is the intended behaviour: the rule applies to the record
  of the rule.
- **Checked and found benign:** the only `PRIVATE KEY` matches are the secret
  scanner's own regex and a detached-signing test asserting that throwaway keys
  are encrypted; the only `password` matches are policy statements.

## 2026-12-28 hardening the identifier guard, and stating its gap

- **The guard had a hole I found by testing it, not by reading it.** The first
  version matched `androidboot.serialno=…` and a `serialno` table row, but a
  value pasted as `fastboot -s …` or `adb -s …` went straight through. Those are
  the realistic ways an operator pastes a serial into a document, and the project
  already writes `adb -s "$DEVICE_ADB"` in its own instructions.
- **What it matches now**: the kernel parameter, `getprop`-style `[ro.serialno]`
  output, a `serialno` table row, `fastboot`/`adb -s`, and private IPv4 ranges.
- **Two false positives the first attempt produced, and how they were fixed.**
  `-s SERIAL` in a usage line and `-s serial` in a test fixture both matched. The
  rule now requires a serial-shaped token — at least one digit with uppercase
  characters — which drops both while still catching real values.
- **A residual gap, stated rather than hidden.** A serial quoted bare inside
  prose is not matched. A pattern loose enough to find it would also match model
  names such as an `X88PRO20`-style token, and a guard that cries wolf gets
  switched off. The risk is bounded by the procedure now telling each reader to
  read their own value, so there is no reason to write one down.
- **The pattern is now covered by tests rather than by my memory.** A new
  `tests/security/test_identifier_guard.py` reads the expression out of
  `run_static_checks.sh` (so the two cannot drift), translates its POSIX
  `[[:space:]]` class into Python's spelling with an assertion that the
  translation happened, and checks 7 forms that must match and 4 that must not,
  including the RFC 5737 reserved ranges and a model name. 12 tests.
- **Verified end to end after each change**: appending a synthetic serial as a
  `-s` argument to a document fails the static checks with the file and line
  named; reverting passes again. Full suites: build 156, host 14, product 15,
  recovery 33, security 12 — 230 tests, all passing.
- **The guard caught this entry twice.** Both drafts quoted the very forms the
  rule forbids, in the act of describing them. Each time the check failed on this
  file and named the line, which is the intended behaviour: the record of the rule
  is subject to the rule.

## 2026-12-28 the RAM upgrade did not apply, and that is recorded

- **The owner asked for a reboot to apply a RAM upgrade.** A guest
  `systemctl reboot` was run; the host returned after about four minutes with
  uptime reset, so the reboot worked. The kernel was still given 8 GB:
  `Memory: 8042848K/8381440K available`, `MemTotal: 8124772 kB`.
- **Conclusion, and why it is written down.** A guest reboot does not change
  instance size: the hypervisor still presents an 8 GB machine. A **power off and
  start at the provider** is needed. Recording this is the point: without it, a
  later reader would see "32 GB was ordered" and compute Phase 5 estimates
  against a machine that never existed.
- **What 32 GB would and would not change.** Even at 32 GB the Phase 5 gate stays
  open, because `android-preflight.py` encodes AOSP's official 64 GB figure. It
  would move the build from "cannot" to "below the floor but plausibly workable
  with the 32 GiB swap already present and reduced parallelism" — a judgement,
  not a pass. Disk is the tighter constraint at 302 GB free against 400 GB
  required. Nothing here is promoted from NOT TESTED.
- **Shared host, checked rather than assumed.** The machine also carries
  unrelated workloads owned by other users. This project's builds run under a
  dedicated build account with its own home, so `rustup`, `ccache` and the
  build trees are separate and there is no toolchain or cache collision. Only CPU
  and disk are shared, which the `nice -n 15` convention already covers. Nothing
  belonging to those workloads was read, executed or modified, and this record
  deliberately does not describe them.

## 2026-12-28 the unit's own loader settles the DRAM-type question

- **Phase 1's "DRAM type" was listed as blocking any bootloader work**, with
  `DDR3` REPORTED by the maintainers and never confirmed. It turned out to be
  answerable from the verified backup alone.
- **What was read.** `extract_loader.py` validated and extracted the idblock
  (131,456 bytes at offset `0x8000`, SHA-256 `b23b1e62…`). Inside it, four type
  names sit contiguously one string apart — `LPDDR2`, `LPDDR3`, `LPDDR4`,
  `LPDDR4X` — with `unsupported dram type` as the adjacent out-of-range branch.
  That is a name-table lookup on a runtime-detected type, not a blob built for one
  memory.
- **Firm conclusion: DDR3 and DDR4 are ruled out**, because they are not in the
  table and a board using them would take the error branch. The unit boots with
  this loader, so its DRAM is one of the four LPDDR families. The `DDR3` report is
  contradicted by the unit's own code rather than merely left unconfirmed.
- **Still open, and stated as open:** which of the four it is needs the loader's
  DDR banner (`DDR Version V1.06 20210326`), which only a serial line shows.
- **Why this matters beyond bookkeeping.** The recovery plan's concern was needing
  a loader "matched to this board's DRAM". Using the unit's own loader does not
  require knowing the type at all, so that concern drops out of the MaskROM path.
  It is recorded in the confidence report, the recovery procedure and the evidence
  log, with the inference class marked separately from the measured strings.

- **Four documents still asserted DDR3 after the loader ruled it out.** `ADR-004`
  went further and argued "only DDR3 can ever be present, because RAM chips are
  soldered", which was sound reasoning from a wrong premise. Corrected in
  `ADR-004`, `ADR-005`, `HARDWARE_INVENTORY.md` and `ARCHITECTURE.md`: the memory
  is one of LPDDR2/3/4/4X, DDR3 and DDR4 are excluded by the unit's own code, and
  which of the four is still unknown. The third-party `DDR3` claims in the
  comparison tables are left as they are, because they are correctly attributed to
  their sources rather than asserted by this project.
- **Why this was worth doing immediately.** New evidence that contradicts four
  documents is worse than no evidence until the documents agree: a reader who
  hit the ADR-004 paragraph would have concluded the question was settled and
  built on it.
- **`ROADMAP.md` and `STATUS_BASELINE.md` still listed "DRAM type" as open.** Both
  now say DRAM is LPDDR with DDR3/DDR4 excluded and the exact variant unknown, and
  PCB remains the open item for Phase 1. Phase 1 does not close: the PCB model and
  revision still have no evidence, and the loader measurement answers only the
  memory half of that gate.

## 2026-12-28 closing the likely dead end in tonight's MaskROM attempt

- **The gap.** The MaskROM procedure said to run a read-only query once the device
  appears. A BootROM usually cannot answer storage questions by itself: it has only
  the ROM's minimal USB stack and needs a DDR-init loader in DRAM before it can
  reach the eMMC. An operator who sees the device appear and then refuse to read
  has nowhere to go from that page.
- **What was added** to `FAILED_HANDOFF_RECOVERY.md` § 7.3.1: that branch named
  explicitly, the `extract_loader.py` then `rkdeveloptool db` then retry sequence,
  an underscore that `db` stages the loader in DRAM and does not write eMMC, and a
  STOP if the device disappears rather than moving on to the write class.
- **Why that loader is the right one, not merely available.** It is the blob the
  unit already runs, and it selects the DRAM type at run time from a
  `LPDDR2`/`LPDDR3`/`LPDDR4`/`LPDDR4X` table, so no type needs to be named first.
  That is the same 2026-12-28 measurement, used here for a decision rather than
  recorded as trivia.

## 2026-12-28 the operator reached the unit in Loader mode over RockUSB

- **This is the project's largest de-risk so far.** Holding the reset button and
  connecting USB put the unit into **Loader** mode, and RKDevTool 3.37 completed
  real bulk transfers: `Test Device`, `Get FlashInfo`, `Get ChipInfo` and the live
  partition table. The same port, cable and PC failed every fastboot transfer
  earlier the same day, which is the direct proof that the earlier failure was the
  Android-era OTG driver running as a host, not the cable or the PC.
- **The unit is provably the one that was backed up.** The live GPT agrees with
  `PARTITION_ANALYSIS.md` exactly — `super` start 2,027,520, `userdata` start
  8,400,896, `userdata` size 235,876,319, total sectors 244,277,248, and
  `userdata` ending at sector 244,277,215 with exactly 33 sectors left for the
  backup GPT. `Flash Size: 119276MB` is MiB, i.e. 116.5 GiB.
- **The capability flags are truthful, which makes them useful.** `ReadComLog:
  Disable` predicted the `Export com log failed` the operator then hit, and
  `ReadSecureMode: Disable` predicted that `Detect Secure` would start and return
  nothing. Since `DirectLBA: Enable` comes from the same dump, the arbitrary-sector
  access a restore would need is credible. Secure-boot fuse state stays UNKNOWN,
  honestly.
- **A discrepancy recorded rather than explained away.** The loader reports chip
  tag `3568` and image chip flag `RK3568`; the board device tree and kernel say
  RK3566. Same family, shared loader blob, so probably the shared flag — marked
  INFERRED and left open for a chip photo.
- **The limit of this route, stated plainly.** Loader mode is recovery, not a RAM
  boot: RockUSB can stage a loader and read or write storage, but cannot hand an
  arbitrary kernel to Linux. The diagnostic RAM boot still needs U-Boot fastboot,
  and whether that U-Boot has the `boot` handler compiled in remains unknown.
- All of it is in `EVIDENCE_LOG.md` with the tables, the arithmetic and the
  inference classes kept separate from the measured values.

- **The recovery procedure described reaching MaskROM; the operator reached Loader.**
  That is a correction worth making precisely, because the two are easy to conflate
  and only one of them is needed. Attempt 1 (hold reset, connect USB to the port
  next to the reset hole) yields a **Loader** device: measured, with working reads
  and `DirectLBA: Enable`. Loader is enough for a restore and needs no key on a
  later visit; MaskROM is not required for the restore path. What Loader cannot do
  is hand a kernel to Linux, so the RAM boot still needs U-Boot fastboot.
  `FAILED_HANDOFF_RECOVERY.md` § 7.3.1 now says all of that at the row it applies
  to, and attempts 2–4 stay NOT TESTED because nothing needs them yet.
- **The Recovery gate's prerequisites were rewritten to match.** It had listed
  "resolve OTG port, power isolation, DRAM compatibility". The port is now
  CONFIRMED, Loader reachability is CONFIRMED, arbitrary-sector access is
  CONFIRMED, and DRAM compatibility no longer applies because the loader selects
  the type at run time. A full restore has still never been performed and the
  secure-boot fuse state is still UNKNOWN, so the gate stays **OPEN** — its
  remaining risk is now "never exercised", not "unknown prerequisites".
- **An old inference became a measurement.** `DEVICE_TREE_ANALYSIS.md` had said
  the reset button is the recovery key and that "Rockchip U-Boot enters loader
  mode when it is held at power-on", marked INFERRED. That is exactly what the
  operator observed, so it is now CONFIRMED with the observation attached. The
  tree still cannot say which ADC channel the button sits on, and that part is
  left INFERRED rather than quietly upgraded along with the rest.

## 2026-12-28 the first real `fastboot boot` — transfer works, kernel does not start

- **The transfer problem is dead.** `fastboot boot handoff/layout.img` sent
  35,560 KiB in 1.186 s and the loader answered `Sending OKAY` and `Booting OKAY`
  on the same cable and PC that failed every earlier attempt. Three questions
  closed at once: the `boot` handler exists, the download buffer takes 36 MB, and
  the old failure was Android-only.
- **The kernel did not reach userspace.** The board froze on the boot logo and
  never reset itself; there was no `console-ramoops-0`. Because the diagnostic
  init panics by design after about 60 s and the command line carries
  `panic=5 reboot=panic_warm`, a warm reset with a ramoops record would have
  followed had PID 1 run. It did not, so the hang is before init.
- **Malformed artifact is ruled out.** The header parses as a valid v2 image with
  page size 2048 and every component present and aligned; the addresses differ
  from stock only because this packer writes the loader's environment values,
  which the live `/chosen` already confirmed is what the loader actually uses.
- **What I did not do: invent a cause.** A hang is not a panic, and with no console
  and no ramoops record the stopping point is unknown. Three candidates remain —
  a DT the kernel rejects, an early-console deadlock on the FIQ UART, or a loader
  that arms a reboot without handing over the buffer — and none can be separated
  without a serial line or a control boot.
- **The control is prepared, not run.** Booting the stock `boot` image from the
  backup would say whether the loader's RAM-boot path works at all. The stock
  image is decompressed and its header read; it still needs trimming to its real
  content, because the saved dump is the whole 64 MiB partition including AVB
  padding.

## 2026-12-28 the three follow-ups: backup verified, control image built, restore written

- **The backup is fully verified for the first time against both manifests.**
  39 `.gz` digests match `FILES.sha256`, and 39 decompressed digests *and* lengths
  match `MANIFEST.txt`. `super` has no single file, so it was reconstructed from
  its 22 megabyte-offset chunks into a sparse 3,263,168,512-byte image and hashed:
  it matches. Checking one manifest alone would have proved the wrong thing —
  `FILES.sha256` says the files on disk are intact, `MANIFEST.txt` says they
  inflate to the right bytes. Phase 2's foundation is now measured, not assumed.
- **A control image exists for the RAM-boot hang.** `boot-control.img` is the
  stock `boot` from the backup, trimmed to its real content (37,789,696 bytes,
  `0c61544c…`) because the saved dump is the whole 64 MiB partition with AVB
  padding. Its banner and ramdisk magic were checked after trimming.
- **A fact that changed the diagnosis.** The stock kernel and ours are both arm64
  `Image` files with the magic at `0x38`; they differ only in `text_offset`
  (2048 vs 0), which both kernel generations accept. **Kernel container format is
  therefore not the explanation** for the hang, and I removed that candidate
  rather than leaving it in a list of guesses.
- **`RESTORE_STOCK_FIRMWARE.md` is now a procedure rather than a placeholder.**
  It carries the verified result, the measured sector map from the live GPT, a
  pre-flight that re-verifies only the images about to be written, and the rule
  that a write is finished when the **read-back digest** matches — not when the
  tool prints OKAY. That rule exists because this project measured a tool
  reporting success over bytes that differed.
- **Phase 2 still does not close.** No boot-critical partition has been restored.
  The missing evidence is one non-`misc` partition written and read back with a
  matching digest, and that is a write, so it needs a decision rather than more
  host work.

## 2026-12-28 the control boot closes Route A: this loader cannot RAM-boot

- **The stock image fails identically.** `fastboot boot boot-control.img` — the
  unit's *own* daily boot kernel, taken from the verified backup — transferred
  36,904 KiB in 1.170 s, rebooted, and froze on the same `x88 pro 20` logo with an
  empty pstore. Our diagnostic artifact was never the fault.
- **The mechanism was already in the audit.** `fastboot boot` does not hand the
  image to Linux; it writes `0x5242c300` to `pmugrf+0x200` and resets, and the
  reset re-enters the `RKNS` idblock whose first job is DDR init. A buffer in DRAM
  cannot survive that. The prediction matches both runs: transfer OKAY, logo hang,
  no panic, no ramoops.
- **So Route A is withdrawn as a route, not deferred.** I marked
  `CABLE_RAM_BOOT_PROCEDURE.md` withdrawn at the top rather than leaving a
  procedure that can only fail, and kept the body as the record of what was tried.
  This is the least comfortable kind of progress: a door closing.
- **What it costs and what it buys.** Phase 4's non-persistent path is gone, which
  is a real loss — the whole appeal of a RAM boot was that it touched nothing. In
  exchange the question is settled with evidence instead of remaining an untested
  hope, and the remaining route is better supported than it was this morning:
  Loader mode reachable, `DirectLBA` enabled, and a backup verified against both
  manifests.
- **The route that remains** is to place the image in a partition and let the
  normal boot chain start it. `recovery` is the right target — 96 MiB at
  `0x2e800`, unused by a normal Android boot, triggerable with
  `adb reboot recovery`, and restorable from the backup. It is a persistent write,
  so it needs the owner's decision rather than my judgement.
- **A host-side detail kept rather than discarded:** `fastboot reboot` failed on
  the first session and worked on the second after the RockUSB driver was
  installed — consistent with part of the earlier failure having been host-side.

## 2026-12-29 the fastboot command set is partial, so a UI fallback was written

- **Measured:** this U-Boot completes a 36 MB `boot` transfer and a `reboot`, but
  `getvar all` fails. So the loader implements part of the fastboot command set and
  the rest cannot be assumed. Whether `flash` is among the supported commands is
  unknown until the operator tries it.
- **A fallback was written rather than improvised at the box.**
  `RESTORE_STOCK_FIRMWARE.md` now documents writing one partition through
  RKDevTool 3.37 in Loader mode: the exact page, the address for `recovery`
  (`0x2e800`), the rule that only one row is ticked, the requirement to read the
  address back before running, and a read-back digest check afterwards. It also
  names the two rows that must never be ticked — `uboot` at `0x4000` and `boot` at
  `0xc800`.
- **Why a document and not a guess on the spot:** the operator is at the box with
  a tool that can destroy the bootloader in one click. The steps had to exist,
  with the dangerous rows named, before the situation arose.
- **Stated honestly in the page:** the UI write path has not been exercised on this
  unit. Only the reads have.

## 2026-12-29 the RAM-boot page now leads with its own verdict

- **`RAM_BOOT_READINESS.md` opened by describing a route that no longer exists.**
  A reader would have taken it as the plan. It now carries a banner at the top:
  `fastboot boot` was tried, the transfer succeeds, and the board freezes — with
  the stock image as well as ours, so the loader is at fault, not an artifact. The
  measurements below the banner are still the record of how that was established.
- **The current route has a runbook rather than a paragraph.**
  `NEXT_SESSION_RUNBOOK.md` sets out one Loader-mode cycle that needs no ADB: write
  `recovery`, arm the boot command with a prepared `misc` image, power on, watch,
  disarm, read pstore, restore stock recovery. Every file it needs is on the
  `handoff-20261228` branch with its digest.
- **The stock device tree was extracted and compared.** 108,583 bytes against our
  158,305. A variant that boots our kernel with it is not ready: the isolation step
  refuses a tree without our node names, and skipping isolation would change two
  variables at once. Recorded as a blocked experiment rather than a done one.
- **A packer override was written, proven default-preserving, and then reverted.**
  With it unset the artifact still reproduced `e220db6e…` byte for byte, so the
  change was safe; it was removed because it failed for the only DTB worth trying,
  and an option that cannot do its job is clutter.

## 2026-12-29 the build host reached 32 GB, and the Android 17 pin was checked

- **The provider power cycle was applied.** The guest now reports 31.3 GiB
  (`MemTotal: 32860496 kB`), 32 GiB swap, **4 CPUs** and 301 GB free. The earlier
  entry about a guest reboot not changing instance size stays as the explanation;
  this is what the change looks like once it has actually been applied.
- **`ADR-001` names a branch that no longer exists.** `android17-qpr2-release`
  returns nothing from a refs listing of `platform/manifest`; the two Android 17
  heads today are `android-17.0.0_r1` and `android-17.0.0_r2`. `PLATFORM_BRINGUP.md`
  had already described QPR2 as a moving branch, so this is confirmation rather
  than surprise — but a build needs a pin that does not move, and `android-17.0.0_r2`
  is a tagged release.
- **`repo` 2.75 installed user-space** into `~/bin`, because `apt` on this
  host is broken by a pre-existing systemd dependency conflict and `--fix-broken`
  would change system packages on a shared machine. `qemu-guest-agent` was left
  alone as instructed.
- **Sync started** against `android-17.0.0_r2` with `--depth=1 --no-tags`; the
  resolved manifest is **1089 projects**. A shallow pin is what makes 301 GB
  plausible at all.
- **This is an attempt below the official floor** — 32 GB against 64, 4 cores
  against 16+, 301 GB against 400 — and it is recorded that way. It is not a
  Phase 5 pass until a build completes and boots, and the run may simply fail.

## 2026-12-29 the disk filled, and the guard that should have prevented it

- **What happened.** A `repo sync` for `android-17.0.0_r2` was launched with
  `nohup … &` and filled the shared filesystem to **100%**, reaching 301 GB in the
  checkout. The kernel logged **23** "no space left" events and even status
  commands began timing out under the load. Services were checked afterwards:
  `postgresql` and `qemu-guest-agent` both active, and the checkout was removed,
  restoring 301 GB free.
- **The failure was mine and it was not the disk.** I had already written the rule
  "stop below 60 GB free" and then relied on my own observation to enforce it,
  while the machine was too loaded for those observations to complete. A safety
  rule enforced by someone watching is not a safety rule.
- **The fix is a guard, not more care.** `scripts/build/aosp-sync-guard.sh` runs
  the sync in the same process tree as a watchdog that kills it when free space
  crosses a floor. Tested on its refusal paths: not a repo checkout (2), non-integer
  floor (2), missing launcher (2), floor above available space (3), floor below (0).
  Nothing else was deleted to make room.
- **What the number means, stated carefully.** 301 GB was consumed, but that
  included waste from two interrupted runs and a `--force-sync` retry, so it is an
  upper bound on this attempt rather than a measured requirement. The honest
  statement is that the source alone exceeded what this host had, and that a build
  output directory would need more again.

## 2026-12-29 the Android 17 source checks out; the build does not fit in 32 GB

- **The source is real.** `repo sync` against `android-17.0.0_r2` with
  `--depth=1 --no-tags --partial-clone --clone-filter=blob:limit=10M` **completed**,
  giving a **164 GB** tree and 138 GB free. The earlier 301 GB figure was mostly
  waste from two interrupted runs; the guarded retry is what produced a honest
  number.
- **The build system bootstraps.** `source build/envsetup.sh`,
  `lunch aosp_arm64-trunk_staging-userdebug` and `m nothing` all worked, with Soong
  compiling itself to 742/743 targets. `ninja` and the JDK come from `prebuilts/`,
  so the host's missing packages did not matter.
- **One trap worth recording:** `build/release/release_config_map.mk` in this branch
  is an **empty file** (git blob `e69de29`, the empty blob), so `lunch aosp_arm64`
  alone fails with "release is one of: ." — a release name must be given
  explicitly. That cost one failed run and is exactly the kind of thing that looks
  like a broken checkout when it is not.
- **Then it hit the wall, and the wall is memory.** `soong_build` reached **26 GB
  RSS**, drove the 32 GB host to **2.6 GB available and 14.8 GB of swap**, with
  **25.7% of all time in memory stalls**. The run was stopped deliberately: the
  machine also runs unrelated services, and letting the OOM killer choose would
  have been the wrong kind of progress.
- **No target escapes this.** `soong_build` analyses the entire tree before any
  target is chosen, so a single-module build costs the same memory. This is not
  tunable with `-j`, which is what makes it different from every kernel build in
  this project that did fit.
- **Phase 5 status: blocked on RAM during a single-threaded step**, with the source
  in place and the toolchain proven. That is a much more specific blocker than the
  vague "builder below AOSP floor" it replaces — and it is not solvable on this
  hardware.

## 2026-12-29 a Rust reporter for the facts a boot decision turns on

- **What it is.** `tools/nexus-diag` prints, in one pass, the kernel release, the
  command line the loader actually passed, the DRAM map **including its holes**, the
  SoC identity, thermal headroom, pstore presence and the partition count. Every one
  of those has cost this project hours to establish by hand across several tools.
- **The two design decisions that matter.** `memory_regions` and `memory_memtotal`
  are printed together, with their difference, because `MemTotal` alone has twice
  produced a wrong conclusion on this unit (7.9 GiB and 7.7 GiB for the same
  physical map). And an empty pstore prints `pstore_note: empty is not evidence of a
  failed boot`, because the opposite mistake has also been made.
- **Parsers separate from reading**, so all of them are tested against captured
  text: 15 tests, including a regression that a one-cell device-tree `reg` parse
  would yield six regions instead of three, and a `/proc/version` case where taking
  the field one place too far returns the compiler string and still parses —
  a wrong answer that looks right.
- **Two of my own errors were caught by the tooling, not by review.** The release
  parser took the fourth field instead of the third (`(foxluo@hugsun02)` instead of
  `4.19.172`), and an expected total in a test was my arithmetic rather than the
  parser's — the parser was right, the assertion was wrong. Clippy also flagged an
  `and_then(|x| Some(y))` that should be a `map`.
- **Verified on the build host:** `cargo fmt --check` clean, **15 tests passed**,
  clippy `-D warnings` clean, release binary builds. Run against the host's own
  filesystem it degrades honestly — `soc: unknown`, `memory_regions: 0` — rather
  than inventing values, and both usage errors exit 2.
- **Wired into CI** with the same four gates as `nexus-pstore`, and described in the
  repository map.
- **CI caught the formatting gate again, and the cause was the same as before.** I
  ran `cargo fmt` on the build host, then edited `lib.rs` and `tests.rs` locally to
  fix the parser and the test expectation, and pushed without re-running the
  formatter. `cargo fmt --check` failed on five hunks. The files were re-sent to the
  host, formatted, verified (`FMT_OK`, 15 tests, clippy clean) and brought back by
  hash. This is the third time in this project that a local edit after a remote
  verification has slipped past a gate; the general lesson is that the gate command,
  not the tool, is what has to be run last.

## 2026-12-29 a proposed decision record, and a number I took that was already used

- **Why a record at all.** Phase 5's blocker is now measured, and it invalidates an
  assumption in ADR-001. The project's own rule is that direction changes are
  decided in an ADR rather than by drift, so ADR-009 sets out the measurement, four
  options (larger host, reduced tree, lean Linux, kernel-only over stock Android),
  their consequences, and a recommendation — **without selecting one**. ADR-001
  stays in force; Phase 5 stays reported as blocked.
- **A mistake worth recording: I created a second ADR-006.** The repository map said
  ADRs run to 008, which should have told me the number was taken, and
  `ADR-006-release-signing.md` already existed. The file was renamed to ADR-009 and
  the map line corrected. Nothing was overwritten, because the filename I chose was
  new — a collision that would have been silent if I had reused the exact name.
- **The general lesson**, in the same family as the stale `.config` and the formatted
  files: check the index before allocating an identifier. A number is a claim about
  what already exists.
- **`ROADMAP.md` and `STATUS_BASELINE.md` described Phase 5 as "builder below AOSP
  floor", which was true and useless.** Both now carry the measured reason: the
  source syncs and Soong bootstraps, but `soong_build` peaks at 26 GB on a 31.3 GiB
  shared host and drives it to 25.7% memory stall, and because it analyses the whole
  tree no smaller target avoids it. They also point at ADR-009 rather than implying
  a decision has been made.

## 2026-12-29 swap is not a fallback, by instruction

- **The owner said not to swap, because it makes the VM slower.** Recorded in
  `HOST_REQUIREMENTS.md` and applied as a rule rather than a preference: a workload
  that reaches into swap does not fit, even if it completes.
- **It makes the Phase 5 verdict stricter, not softer.** The `soong_build` run that
  peaked at 26 GB RSS was also holding 14.8 GB in swap — a working set near 40 GB on
  a 32 GiB host. Under a no-swap rule that is a hard fail rather than a near miss,
  and the record now says so.
- **Nothing global was changed.** `vm.swappiness` is still 60 and the swap is still
  enabled. Lowering them would have pushed the failure onto the unrelated workloads
  that share the machine — improving our numbers by worsening theirs, which is the
  opposite of the "preserve shared services" rule this project works under.

## 2026-12-29 hardening checked in the binary, and a false negative I caught

- **A config symbol being `y` and the code being linked are different claims**, so the
  shipped diagnostic kernel's `System.map` was checked for the implementation of each
  hardening feature rather than trusting `.config`. All nine are present: stack
  protector, fortify source, hardened usercopy (both symbols), init_on_alloc, kstack
  offset randomisation and three seccomp symbols.
- **My first attempt reported six of them absent, and it was my error.** The symbol
  names were guessed from the feature names (`seccomp_filter_show`,
  `__randomize_kstack_offset`, `__init_on_alloc`) and do not exist. The config
  cross-check showed every feature enabled, so the names were wrong rather than the
  kernel. A plausible name that is not real produces a confident false negative — the
  same family of failure as the stale `.config` that nearly condemned a good build.
- **Turned into a guard rather than a one-off grep.**
  `scripts/build/check-diagnostic-hardening.py` takes a `System.map` and prints a
  verdict, and `tests/build/test_diagnostic_hardening.py` proves it notices *every*
  expected symbol by removing each one in turn — a check that cannot fail is not a
  check. Verified against the real shipped map: `HARDENING: PASS`, 9 of 9.
- **The limit is printed, not implied:** "this shows the code is linked, not that any
  path executes it". Lockdown, Yama and forced module signatures are printed as `n/a`
  with the reason, so their absence is not read as a regression in a diagnostic image.

- **Regression check at the end of the day:** the handoff artifact was rebuilt from
  the current tree and reproduced **`e220db6e…` exactly, 36,413,440 bytes**, with the
  ramdisk at `f9e4aaa6…`. Nothing done today — the AOSP work, the Rust tool, the doc
  corrections — disturbed the packaging path.

## 2026-12-29 the addresses an operator types are now guarded

- **The risk.** The runbook tells a person to select a partition row and type a
  sector address. One wrong number writes over the bootloader. Those addresses exist
  in two places — the authoritative map in `RESTORE_STOCK_FIRMWARE.md` and the prose
  steps in `NEXT_SESSION_RUNBOOK.md` — and two copies of a number is how a number
  drifts.
- **What the guard does.** `tests/recovery/test_runbook_addresses.py` parses both
  documents, requires every `name` + `0x…` pair in the runbook to match the map, and
  separately **pins** `misc`, `recovery`, `uboot`, `trust` and `boot` to the values
  read from the unit on 2026-12-28. The pin is the part that matters: a coordinated
  edit that changed both documents consistently would still fail against it, which is
  the only way to catch "consistent but wrong".
- **Verified by breaking it.** Changing the runbook's recovery address from
  `0x2E800` to `0x2E000` makes the test fail with `runbook says recovery=0x2e000,
  map says 0x2e800` at both lines that mention it; restoring the file passes again.
  A guard that cannot fail is not a guard.
- It also asserts that the rollback step still names `recovery-stock.img` and that
  the forbidden rows are still named, so deleting a safety instruction is a test
  failure rather than a quiet omission.
- **The 32 GB upgrade left stale capacity figures in the documents that plan by them.**
  `HOST_REQUIREMENTS.md` still tabulated 7.7 GiB RAM and 312 GiB free, and its "Limits"
  bullet argued from those numbers. Both now carry the measured 2026-12-29 values
  (31.3 GiB, 4 cores, 301 GB free with 135 GB while the AOSP tree is present), with the
  older figures kept as history rather than deleted. Two capacity statements in
  `PLATFORM_BRINGUP.md` that a planner could stop at were marked superseded.
- **This is the same class of defect as the DDR3 claims and the withdrawn RAM-boot
  procedure:** a number that was true when written, still cited as current, on a page
  someone would plan from.

## 2026-12-30 a repacker, and the round-trip that caught it being wrong

- **Why it exists.** The stock recovery image boots from the `recovery` partition and
  our artifact does not, and both are valid v2 images written the same way. The only
  useful next experiment is to change **one component** of the known-good image, which
  needs a correct repacker. `scripts/build/repack-boot-image.py` does that, with
  `--verify-roundtrip` to prove it reproduces its input exactly.
- **The first version was wrong and the round-trip said so.** I read the v1/v2 header
  fields at offsets 1600/1632 and wrote a 1664-byte header; the real layout is v1 at
  1632, `dtb_size` at 1648, header 1660 bytes. The rebuild differed from the original
  in **seven bytes** — inside the header page — and the check refused it. Had I trusted
  the tool, every later conclusion from a swapped component would have been built on a
  silently wrong image.
- **Verified after the fix:** `ROUNDTRIP: PASS — 75423744 bytes identical` against the
  unit's own recovery image, and 8 unit tests on synthetic images, including the
  offsets, a nonzero padding byte being caught, kernel-only replacement leaving
  ramdisk/second/dtb untouched, and refusal to pad smaller than the image.
- **What it produced:** `ourkernel-recovery.img` — the stock recovery with only its
  kernel replaced by ours, padded to the full partition. One variable, everything else
  known-good.
- **The repository-map guard caught an undocumented file, which is what it is for.**
  Commit `dfc9e2d` went out with `repack-boot-image.py` staged by `git add -A` but no
  map entry, and CI failed with `REPOSITORY MAP: 1 file(s) not described`. The next
  commit described it and the same guard passed. Worth recording because it is the
  guard behaving exactly as designed on a change I made casually while preparing a
  test — not a flake, and not something to route around.

## 2026-12-30 a guard for the trap that cost three separate investigations

- **The trap.** A stale `# Linux/x86` config in an arm64 build directory has now been
  read as evidence three times: it nearly condemned a good kernel, it reported every
  arm64 symbol as "unset" in a hardening check, and it did the same again on the
  arm64 page-size check. Each time the file was real and current — just about a
  different build — so no amount of "does the file exist" care helps.
- **It is not contamination from the other workload on the host.** Measured:
  the build account's home is private to it, and another user (uid 999) cannot
  write into it. Both stale files belong to the build account — our own stray
  `make` without `ARCH=arm64`.
- **It does not affect artifacts.** `build-diagnostic-kernel.sh` creates a fresh
  output directory and regenerates the config from fragments; it never reads a stale
  `.config`. The hazard is analysis only, which is exactly what a mechanical check
  fixes.
- **`scripts/build/check-worktree-arch.py`** scans a work tree for `.config` /
  `.config.old`, reads the `# Linux/<arch>` header, and fails on anything that is not
  the expected architecture. On the real tree it finds **52 configs, 2 wrong**, and
  names both. 8 unit tests cover the failures and the cases that must pass, including
  the real shape of an x86 `.config` beside an arm64 `.config.old`.

## 2026-12-30 defining "the build succeeded" before it finishes

- **A build exiting 0 is not a build that produced bootable images**, and this project
  has already been burned once by trusting a tool's success over the bytes (the arm64
  `Image` measurements that reported OKAY while the output differed). So the Phase 5
  question is answered by inspection, not by an exit status.
- **`scripts/build/check-aosp-artifacts.py`** verifies that a product directory holds
  `system.img`, `boot.img`, `ramdisk.img` and `userdata.img`, each above a sane
  minimum size and each carrying the magic its format requires: Android boot image,
  Android sparse, ext4 superblock, or a gzip/lz4/cpio/zstd archive for the ramdisk.
- **My own fixture was wrong and it found a real gap.** The first test wrote
  `ramdisk.img` as garbage and the checker rejected it — correctly, since AOSP
  ramdisks are compressed cpio archives. The fix was to recognise the container
  formats rather than assume gzip, and the tests now cover gzip, lz4, sparse, ext4,
  Android and garbage.
- **10 tests**, including a right-magic-but-tiny image (the shape of a step that
  wrote nothing) and an unrecognised one. The tool prints "identified, not booted",
  because booting is a different measurement.

## 2026-12-30 a trim fragment, and a policy check that corrected it

- **The observation driving it.** Every kernel that boots on this unit is under 32 MiB
  (0x02000000): the stock 4.19 is 29.9 MiB. Every 6.1 kernel that fails is 2-3 MiB
  over it — 34.2 and 35.1 MiB. A loader size ceiling is still NOT TESTED, but the
  diagnostic image carrying dead weight is a fact regardless.
- **The measurements that suggested the trim.** Largest built-in objects in the
  untrimmed diagnostic kernel: `net/wireless/nl80211.o` 3.2 MB and `trace.o` 3.1 MB,
  `fs/ext4/super.o` 2.7 MB, `drivers/net/usb/r8152.o` 2.4 MB, `net/mac80211/trace.o`
  2.2 MB, `fs/f2fs/super.o` 2.0 MB, `drivers/ufs/core/ufshcd.o` 1.8 MB. The diagnostic
  kernel has no block devices and its USB port was measured running in host mode, so
  the filesystem and ethernet objects are unusable by construction.
- **My first draft was rejected by the project's own guard, correctly.** It disabled
  `CFG80211`/`MAC80211`/`WLAN` to save the largest 6 MB, and
  `check-x88-config.py --diagnostic` failed with "fragment asks y, got missing" —
  because `nexus_x88pro.config` requires the wireless stack for the NEXUS kernel. The
  policy was right and the draft was wrong. The fragment now keeps wireless and trims
  only ext4, f2fs, UFS and USB ethernet: 8.9 MB of objects against the 2.3 MB the
  Image needs to shed.
- **Verified after the correction:** trims applied, `CFG80211`/`MAC80211` still `y`,
  `FIQ_DEBUGGER` and `PSTORE_CONSOLE` still `y`, and the diagnostic policy check
  returns **rc=0**.

## 2026-12-30 reading the boot image header, and two defects it exposed

- **The stock `boot.img` carries no DTBO** (`dtbo_size = 0`); only the recovery image
  does. Everything the project built inherited the recovery overlay and then handed it
  a stale `recovery_dtbo_offset`, because `build()` copied that field instead of
  recomputing it. On a 3-5 MB larger kernel the offset landed in zero padding. The
  round-trip test could not catch it: a round-trip does not move anything.
- **The device tree is stored twice** - in `second` (`resource.img`, entry
  `rk-kernel.dtb`) and in the v2 `dtb` block at `dtb_addr`. Both held the identical
  108,583-byte 4.19 tree, so replacing only `second` left the v2 block pointing at
  stock. `--dtb` and `--no-dtbo` were added so both can be set, and the artifact that
  matters now puts our 158,519-byte tree in both places.
- **The resource-image format was read from the stock file**, not guessed: 512-byte
  `RSCE` header, `ENTR` entries with a 20-byte SHA-1 at +224, data blocks 512-aligned
  from 0x800. Recomputing the hashes confirmed our own resource was already valid.
- **Observability, measured.** Our device tree has no `fiq-debugger` node, so the
  stock `console=ttyFIQ0` goes nowhere, and the Android recovery ramdisk cannot run on
  a 6.1 kernel, so adb never appears either. The resulting test was blind. The
  diagnostic kernel already has `NETCONSOLE`, `NETPOLL` and `IP_PNP`, so
  `--append-cmdline` was added to enable netconsole over Ethernet, which is the only
  channel that needs neither the screen nor a serial cable.
- **Adversarial check that failed, correctly.** The first version of that test used
  RFC1918 addresses, and the repository's private-address guard rejected the commit.
  The test now uses TEST-NET-1 (`192.0.2.0/24`).

## 2026-12-31 the full AOSP build completes on the 61.3 GiB host

- **Result: `Build Succeeded: 231893 steps`, `EXIT=0`, elapsed 28 h 36 m.** `soong_build`
  completed, and the whole tree built on the host that ADR-009 had judged marginal. That
  settles the feasibility question ADR-009 was opened for: the host is sufficient for a
  full, unmodified `android-17.0.0_r2` platform build, just slow (2.29 steps/s).
- **Disk**: 182 GB free after the build; the tree plus `out/` consumed about 260 GB.
- **The artifacts are not a bootable device.** `scripts/build/check-aosp-artifacts.py`
  against `out/target/product/generic_arm64` reports:

  | Artifact | Result |
  |---|---|
  | `system.img` | ok, 1,943,572,480 bytes, ext4 |
  | `ramdisk.img` | **258 bytes**, expected at least 262144 |
  | `boot.img` | **missing** |
  | `userdata.img` | **missing** |

  This is the expected shape for a generic target with no device configuration: there is
  no kernel to pack, so no boot image is produced, and the generic ramdisk is a stub. **A
  zero exit status is not evidence of a bootable image**, which is why the checker reads
  magic and sizes instead.
- **What this changes for Phase 5**: "build reproducible from manifest" is now
  demonstrated for the platform tree. "Boots" needs a **device target** — kernel, device
  tree, vendor blobs and a product makefile for this board — which is Phase 4's job, not
  something another platform build can supply.

## 2026-12-31 an apparent diagnostic-profile build failure (claim retracted below)

- **Finding:** building the diagnostic configuration (`rockchip_defconfig` + `android-14.config`
  + the project fragments, as used for the published diagnostic Image) **fails to compile**
  in the pinned Hardkernel tree at `3d9a2eac4`. Two vendor drivers break it:

  | File | Error |
  |---|---|
  | `drivers/power/supply/sc8551_charger.c` | `POWER_SUPPLY_PROP_CP_*` identifiers undeclared (10+) |
  | `drivers/iio/imu/st_lsm6dsr/st_lsm6dsr_core.c` | `IIO_STEP_COUNTER`, `IIO_STEP_DETECTOR`, `IIO_SIGN_MOTION`, `IIO_TILT`, `IIO_GESTURE` undeclared |

  Both are Rockchip/vendor drivers enabled by the defconfig whose sources are inconsistent
  with this tree's headers. The tree cannot build that configuration as it stands.

- **Contradiction with the record:** the published diagnostic Image (`f6d3341…`, built
  2026-12-25) is attributed to this tree and this profile. Either the tree or the config
  differed at that point. **The diagnostic kernel is therefore not currently reproducible**,
  and that is a project-integrity problem, not a build annoyance.

- **What does build:** `rockchip_defconfig` alone compiles — it is what produced
  `bisect-defconfig.img` (100,663,296 bytes, `85b4241e…`). So the tree is not broken; the
  *profile* is.

- **Consequence for the LED test:** the boot-progress kernel is being built from
  `rockchip_defconfig` with the marker patch, not from the diagnostic profile, because the
  question being asked — "does a 6.1 kernel execute at all" — does not depend on that
  profile. When the diagnostic profile is needed again it must first be made buildable, and
  the two failing drivers are the starting point.

- **Fix and verification, same day.** The diagnostic fragment now sets
  `CONFIG_CHARGER_SC8551=n` and `CONFIG_IIO_ST_LSM6DSR=n`. After merging
  `rockchip_defconfig` + `android-14.config` + the project fragments the resulting config
  contains `# CONFIG_CHARGER_SC8551 is not set` and `# CONFIG_IIO_ST_LSM6DSR is not set`,
  which is the config-level proof. A full compile is still the real proof and has not been
  re-run.

  **Process trap worth knowing:** the first attempt to verify this appeared to fail because
  the merge used the fragments copied into `handoff/src` on the build host, not the edited
  files in the repository. Repository edits to `kernel/configs/` must be copied to that
  location before a build or a verification, or the old config is silently used.

## 2026-12-31 the LED-marked kernel builds, and the marker is verified in the binary

- **Built from `rockchip_defconfig`** with `0001-led-boot-marker.patch` applied, in a fresh
  directory, `LOCALVERSION="-nexus-led"`. Result **`BUILD_RC=0`**, Image **36,821,000
  bytes**, and the pinned tree left **clean** afterwards.
- **The marker is in the kernel, not just in the patch.** Disassembly of `head.o` at
  `primary_entry`:

  ```
  0: d2bfbac9  mov  x9, #0xfdd60000
  4: 52a0010a  mov  w10, #0x80000
  8: b900052a  str  w10, [x9, #0x4]     ; SWPORT_DDR: pin 19 output
  c: b900012a  str  w10, [x9]           ; SWPORT_DR: drive high
  ```

  The exact 16-byte sequence is present in the final Image. `primary_entry` links at
  `0xffffffc009d6921c` while `_text` is at `0xffffffc008000000`, which is why the bytes sit
  at image offset `0x1d6921c` rather than near the start — the linker does not place the
  entry first, and searching for it near offset 0 would have wrongly suggested it was
  missing.

- **Artefact**: `LED1`, hash
  `5be656715c69ab390942f6a39993bdbefadd7bfa136e0fef148a8eb9fab8ab53`, marked kernel with
  the stock device tree, stock ramdisk and a valid DTBO at a recomputed offset.

- **Why `rockchip_defconfig` and not the diagnostic profile**: the profile does not compile
  (see above), and the question this artefact answers — does the CPU execute our kernel at
  all — does not depend on it.

## 2026-12-31 the diagnostic profile builds again, verified

- **Result: `BUILD_RC=0`, 0 compiler errors**, Image **35,756,040 bytes**,
  SHA-256 `e36fd31115583eebf1da54c4e0e4a1d6b1a717f157e7958d1a30b66023e4d560`,
  `CONFIG_LOCALVERSION="-nexus"`, arm64 magic valid, `text_offset 0`, `flags 0xa`.
- **Built from the profile as merged**, not from a hand-edited config: `rockchip_defconfig` +
  `android-14.config` + `nexus_x88pro.config` + `diagnostic.config`, with the two vendor
  drivers disabled in the fragment. Both disables were confirmed inside the build before
  compiling (`CHECK_8551=1`, `CHECK_IMU=1`), so the success is the profile's and not an
  accident of a stale config.
- **Hardening policy satisfied**: `scripts/build/check-diagnostic-hardening.py` reports
  **PASS — 9 implementation symbols present** (init_on_alloc, kstack offset randomisation,
  three seccomp symbols among them). Its own note applies: this shows the code is linked,
  not that any path executes it.
- **Reproducibility restored.** The entry above recorded that the published diagnostic Image
  could not be rebuilt. It can now, and the new image is not byte-identical to the old one
  because two drivers are disabled — so the old `f6d3341…` remains an artefact of unknown
  provenance, while this one has a recorded recipe.
- The image is **not packed into a boot artefact yet**; that is deliberate, because the LED
  artefact is the one the next hardware session needs and packing another 100 MB image with
  no plan to flash it would only add clutter.

## 2026-12-31 correction: the "does not compile" claim was probably an artefact

The entry above concluded that the diagnostic profile could not be built because two vendor
drivers do not compile. **That conclusion is now in doubt**, and the reasoning was faulty in
a way worth recording.

What was actually done: a build was run against `work/diagpolicy.ssHA5HZ2/diag`, whose
`.config` had been reused across several attempts and whose `.config.old` is a **stale x86
config**. Comparing that `.config` with a freshly merged one shows
`CONFIG_ARCH_ROCKCHIP: n -> y`, which is not a plausible diagnostic profile at all — a kernel
for this board cannot have Rockchip platform support disabled. The build directory was
therefore corrupt, and the compile errors were produced under it.

What contradicts the claim directly: both identifiers the drivers "could not find" **are
defined in the tree, unconditionally**:

| Identifier | Defined at |
|---|---|
| `POWER_SUPPLY_PROP_CP_CHARGING_ENABLED` | `include/linux/power_supply.h:202`, a plain enum member |
| `IIO_STEP_COUNTER`, `IIO_GESTURE` | `include/uapi/linux/iio/types.h`, plain enum members |

Nothing guards them, so a driver referencing them compiles whenever it is built.

**So the honest current position is:**

- A freshly merged profile **does build**: `BUILD_RC=0`, zero errors, Image 35,756,040 bytes,
  hardening PASS — but that build had the two drivers disabled by the fragment change.
- Whether it builds **with** them enabled is being tested in a fresh directory, from the
  merged fragments, with those two lines stripped. Until that finishes, "the profile does not
  compile" is unproven and should not be relied on.
- The earlier `reproducibility problem` framing was premature. A corrupted build directory is
  not a broken profile.

The lesson is the same one this project keeps re-learning: **the build directory is state, and
state that is reused across configurations produces failures that look like source defects.**

## 2026-12-31 confirmed: the diagnostic profile builds with those drivers enabled

The retest finished and settles it. Built from `rockchip_defconfig` + `android-14.config` +
`nexus_x88pro.config` + `diagnostic.config` **with the two `=n` lines stripped**, in a fresh
output directory:

| Result | Value |
|---|---|
| Exit | **0**, zero compiler errors |
| Image | **35,823,624 bytes** — the same size as the shipped `f6d3341…` |
| `sc8551` symbols in `System.map` | **26** |
| `st_lsm6dsr` symbols in `System.map` | **165** |
| Digest | `dddc388f12c47c005cdb2e27425f09072afa54571fb2ce934209cfc153df42d4` |

So the two drivers **compile and link**. The earlier failures came from the corrupted
`work/diagpolicy.ssHA5HZ2/diag` build directory, whose `.config` had
`CONFIG_ARCH_ROCKCHIP=n` — not from the source, and not from the profile.

The digest differs from the shipped image, which is **already documented** in
`docs/kernel/BUILD_LEDGER.md`: a full rebuild through the real script produced the same
35,823,624 bytes and a different digest, attributed to `-fdebug-compilation-dir` across
output directories. So this is the known behaviour, not a new discrepancy.

The fragment change that disabled both drivers has been **reverted**. It was justified by a
claim that is now disproven, and leaving it would encode a wrong reason in the profile.

## 2026-12-31 the rebuilt diagnostic config is byte-identical to the documented one

The clean-directory rebuild with both vendor drivers enabled produced
`O/.config` SHA-256 `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`,
the exact digest recorded in `docs/kernel/BUILD_LEDGER.md`. The embedded banner is
`Linux version 6.1.172-nexus` (build user and host redacted) `... clang 18.1.3 ... LLD 18.1.3`.
So the documented build command reproduces the configuration byte-for-byte; only the
Image digest varies across output directories, as the ledger already records
(`-fdebug-compilation-dir`).

## 2027-01-01 the diagnostic rebuild must go through the script; QEMU smoke now runs locally

Two corrections and one new verification.

**The earlier ad-hoc rebuild was not the documented artifact.** `work/diagplain/arch/arm64/boot/Image`
(`dddc388f…`) was built with plain `make Image` from the merged fragments. Its `.config`
matches `afe3d2f0…`, but `scripts/build/build-diagnostic-kernel.sh` also pins
`LOCALVERSION=-diagnostic`, `KBUILD_BUILD_USER=nexus`, `KBUILD_BUILD_HOST=diagnostic`,
`KBUILD_BUILD_VERSION=1` and `KBUILD_BUILD_TIMESTAMP='Thu Dec 24 00:00:00 UTC 2026'`,
and runs the fail-closed config checks before and after the build. Without those make
variables the ad-hoc Image identifies as `6.1.172-nexus` with the build user/host string and its QEMU
smoke run fails the release check (`NEXUS_DIAG: PID=1 ... release=6.1.172-nexus`).
So a matching `.config` is necessary but not sufficient; the build command itself is
part of the artifact definition.

**The real script build passes, including QEMU.** Run from `handoff/src` with the synced
`kernel/configs/diagnostic.config` (the VM copy still carried the reverted `=n` driver
lines and had to be replaced first), fresh output directory:

| Check | Result |
|---|---|
| Exit | 0 (`DIAGNOSTIC_KERNEL_DONE`) |
| `.config` | `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9` |
| `include/config/kernel.release` | `6.1.172-nexus-diagnostic` |
| Banner | `Linux version 6.1.172-nexus-diagnostic (nexus@diagnostic) ... Thu Dec 24 00:00:00 UTC 2026` |
| Image | 35,823,624 B, SHA-256 `f7194f98170508ae2b6cf05be8e7f8f873d8c9ccc0b48cf27cf99ee0f2db1667` |
| `smoke-qemu.sh` | **PASS** with `NEXUS_DIAG: PID=1 ... release=6.1.172-nexus-diagnostic` and `IDLE` |

**QEMU is now available on the phone** in the `proot-distro` Ubuntu rootfs
(`qemu-system-arm` 8.2.2). Running `scripts/build/smoke-qemu.sh` inside it with the
shipped `f6d3341…` Image also gives PASS, so the harness works there and the script
build result above is not a fluke of a changed environment. This does not change the
hardware status: QEMU uses a virt tree and PL011, not RK3566 and ttyFIQ0.

## 2027-01-01 corrected diagnostic partition artefact packed and verified

A full diagnostic partition image was packed from the verified script-built Image
(`f7194f98…`), the current diagnostic ramdisk (`f9e4aaa6…`) and the lab DTB/resource
(`71ebb9b3…` / `9221e572…`), over the untouched stock recovery image so the 623-byte
DTBO is carried with a recomputed offset. Packed with `scripts/build/repack-boot-image.py`
from a copy matching the repo (`fd18733b…`), appending
`earlycon=uart8250,mmio32,0xfe660000 rdinit=/init panic=5 reboot=panic_warm` to the stock
cmdline (409 bytes total).

| Field | Value |
|---|---|
| File | 100,663,296 bytes, SHA-256 `144812e4e03429b68712ab230d544655f136884a3279b8505c0a8a0297ea20eb` |
| Kernel | `f7194f98…`, `kernel_addr 0x10000000` on a 2 MiB boundary |
| Ramdisk / second / dtb | `f9e4aaa6…` / `9221e572…` / `71ebb9b3…` |
| DTBO | 623 bytes at `0x2293000`, magic `0xd7b7ab1e`, offset equals page + padded sections |
| Verification | `nexus-boot-verify --partition-size 100663296`: **PASS, 10 checks** |

The first attempt kept stock recovery's `kernel_addr 0x10008000`; the verifier rejected it
because an arm64 Image with `text_offset 0` must sit on a 2 MiB boundary. Re-packed with
`--kernel-addr 0x10000000`, which is also the value the booted test images used. This is
header cleanliness, not a claim that the loader honours the field — the load-path audit
already established it does not.

## 2027-01-01 boot image id fixed; hardware boot proven

- Root cause of all loader-stage failures: `repack-boot-image.py` read Android boot
  header fields at shifted offsets and never recomputed the 20-byte SHA-1 id at offset
  576. U-Boot serial log printed `Hash from header` != `Hash real`, then `Failed to load
  android image`; `--append-cmdline` also zeroed the id. Fixed in `9a50574` with tests.
- First real hardware 6.1 boots: LED1-fixed (`5adaa7f7…`) starts `6.1.172-nexus-led`
  and reaches 3.49 s before reset with the stock DTB/ramdisk; diagnostic image
  `diag-fixed2.img` (id `0d372eba…`, hash `c4650947…`) reaches PID 1 with the full
  diagnostic marker set over UART2, idles 60 s and panics by design. See
  `docs/recovery/EVIDENCE_LOG.md` 2027-01-01.
- Phase 1 closed from UART DDR banner (`LPDDR4`, 6144 MB) and board photos
  (`X88PRO-RK3566-4D32-V1.0`, 2021-03-26 / Fn-Link 8221A-SRC).

## 2027-01-01 hardened x88-test kernel rebuilt with the five added hardening settings

The previous x88-test build (`cc71e27d…` config / `fb06710b…` Image) predated the five
hardening additions pinned in `kernel/configs/x88-hardening.config`
(`BPF_UNPRIV_DEFAULT_OFF`, `SECURITY_YAMA`, `SECURITY_LOCKDOWN_LSM`/`_EARLY`,
`RANDOMIZE_MODULE_REGION_FULL`). A clean rebuild through `scripts/build/build-x88-test.sh`
on the pinned tree, with the configs/synced from the repo, now includes them:

| Item | Value |
|---|---|
| Result | `X88_TEST_COMPILE_DONE`, exit 0, 0 errors |
| `.config` | `b3f2ad46043bcb289d5951332d1a4c0fa7bbd40e86e9655fc62fc334a00e0194` |
| Image | 35,774,472 bytes, `2b2e3c613587fed3a8b15a1007d7e812b0333d456761c1b573d1f08035d5f083` |
| Release | `6.1.172-nexus-x88-test` |
| Selected | all five new options plus `MODULE_SIG_FORCE`, `FORTIFY_SOURCE`, `INIT_ON_ALLOC_DEFAULT_ON`, `SLAB_FREELIST_HARDENED`, `DEBUG_FS_ALLOW_NONE`, `SECURITY_DMESG_RESTRICT`, `RANDOMIZE_KSTACK_OFFSET_DEFAULT` |
| Symbols in `System.map` | `__stack_chk_fail`, `fortify_panic`, `__check_heap_object`, `__check_object_size`, `init_on_alloc`, `randomize_kstack_offset`, `seccomp_*`, `module_sig_check`, `lockdown_reasons`, `yama_ptrace_access_check`, `sysctl_unprivileged_bpf_disabled` |
| Pinned tree after build | clean (0 modified) |

The disposable certificate remains embedded in the config value and no reusable private key
is retained. This is compile/link/config evidence; hardware execution of this exact image
is not tested yet.


- **Matching RTL8821CS modules rebuilt against this kernel:** WIFI_DONE, all four
  modules pass the ABI/firmware check (`rtw_core` 114 kernel imports, `rtw_sdio` 57,
  `rtw_8821c` 5, `rtw_8821cs` 3; alias `sdio:c*v024CdC821*`); module hashes
  `960db92e…` (core), `3a455acc…` (sdio), `17732f86…` (8821c), `d63092fb…` (8821cs),
  firmware `2ef409bc…`. Loading on the unit is still untested.

## 2027-01-01 workspace cleanup, documentation sanitization and ADR-009 accepted

- Cleaned superseded scratch artifacts after confirming the evidence and recipes were
  recorded: VM work build directories went from 55 GB to 7.7 GB (kept `x88h2`,
  `x88h2.rtw88.*`, `diagscript`, the rtw88 backport scratch/upstream source, the pinned
  source trees, private eMMC backup, AOSP tree/out and handoff); VM test images/logs in
  `/tmp` were removed; phone-side temporary images and local source copy were removed
  (phone free space rose from 1.2 GB to 2.6 GB). Disk on the VM rose from 164 GB to
  214 GB free.
- Documentation scrub: hostname, build account name and absolute build-home paths were
  replaced with generic build-host wording in `BUILD_HISTORY.md`, `PLATFORM_BRINGUP.md`,
  `BOOTLOADER_HANDOFF.md`, `HARDWARE_HANDOFF_STEPS.md` and `RTW88_SDIO_BACKPORT.md`.
  Tests use only synthetic example identifiers.
- ADR-009 accepted: continue the Android platform on the upgraded VM; Options C/D
  rejected; Rust preference for new userspace components remains D22 and is independent
  of host size. Phase 5 is unblocked for a device-target build.
