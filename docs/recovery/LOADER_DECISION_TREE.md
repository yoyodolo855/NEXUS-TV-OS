# Loader decision tree — supporting page

Status: **analysis · NOT executed · authorizes nothing · 2026-12-26.** This page
turns one read-only U-Boot console output into a mechanical accept / reject
decision about where an `ANDROID!` image would be placed, and then states what
would still have to be true before anything runs. It is written so that it can be
used without prior knowledge of this project. It does not restate the loader
evidence or the gate definitions; those are recorded once, in
[RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md):

- [§ The loader ignores v2 header addresses](RAM_BOOT_READINESS.md#the-loader-ignores-v2-header-addresses)
- [§ `fastboot boot` only arms a reboot](RAM_BOOT_READINESS.md#fastboot-boot-only-arms-a-reboot)
- [§ What a handoff requires](RAM_BOOT_READINESS.md#what-a-handoff-requires)

Related pages: the disassembly trail is in
[UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md); the ordered host-side
actions are in [HARDWARE_HANDOFF_STEPS.md](HARDWARE_HANDOFF_STEPS.md); the
marker reference and the ramoops channels are in
[BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md); the measured device facts are in
[LIVE_HARDWARE_STATE.md](LIVE_HARDWARE_STATE.md).

Evidence classes are those of [the documentation index](../README.md): each
row below is marked **CONFIRMED**, **INFERRED** or **NOT TESTED**.

## 0. The one-sentence frame

On this build the kernel destination is the environment variable
`android_addr_r`, not any address in the image header (**CONFIRMED**), so the
single printed value decides whether an `ANDROID!` image can be placed at all.
Everything else in this page is either the placement screen for that value or a
gate that is still open.

---

## 1. What to collect

One console session, read-only. Nothing below writes, sets or saves an
environment variable.

```bash
printenv android_addr_r
printenv kernel_addr_r
printenv ramdisk_addr_r
printenv fdt_addr_r
printenv kernel_addr_c
printenv bootcmd
printenv fastbootcmd
version
```

Notes that matter for reading the output:

- `printenv <name>` for a variable that is not in the tree prints an error line
  such as `## Error: "android_addr_r" not defined` and **not** an empty line. Both
  shapes mean "unset" and are treated identically in §2. The exact error text of
  this build is **NOT TESTED**; the behaviour of `printenv` on a missing variable
  is standard U-Boot behaviour, **INFERRED** for this build.
- `printenv` with no argument prints the whole environment. Whether that
  output is complete on this build (for example whether `boot_fit` is a saved
  variable or an inline definition inside `bootcmd`) is **UNKNOWN**; collecting
  the named variables above does not depend on it, but a later reading of
  `bootcmd` internals may.
- `android_addr_r` has **no** default in the embedded environment and no
  `env_set` cross reference in the stored image (**CONFIRMED** absence); where it
  is set at runtime is **UNKNOWN** and outside the stored binary. An "unset"
  result is therefore a real possible outcome, not a collection error.

**`saveenv` is forbidden.** It persists the environment to storage and is listed
as prohibited in
[CABLE_RAM_BOOT_PROCEDURE.md §5](CABLE_RAM_BOOT_PROCEDURE.md#5-do-not-do-list)
and in [RAM_BOOT_READINESS.md gate 5](RAM_BOOT_READINESS.md#the-six-gates).
`setenv` is a persistent change in intent and needs its own approval; this page
never needs it. `boot`, `bootm`, `reset` and `fastboot` also end the session and
are out of scope for collection.

Reference values expected on this board, from the embedded default environment
(**CONFIRMED**, [audit](UBOOT_LOAD_PATH_AUDIT.md#5-confidence-table)):

| Variable | Default value |
|---|---|
| `kernel_addr_r` | `0x00a80000` |
| `kernel_addr_c` | `0x04080000` |
| `fdt_addr_r` | `0x0a100000` |
| `ramdisk_addr_r` | `0x0a200000` |
| `android_addr_r` | no default |
| `bootcmd` | `boot_fit;boot_android ${devtype} ${devnum};run distro_bootcmd;` |

A printed value that differs from this table means the live environment has been
modified by a runtime source. That is information, not an error, and every
differing value must be carried into the placement screen unchanged.

---

## 2. Immediate classification of `android_addr_r`

The classification is mechanical: read the printed value, find the first row
whose condition matches, stop there. Rows are ordered; do not continue past the
first match. Addresses are compared as plain integers.

Two ranges used below are defined once:

- **Plausible interval:** `0x09400000`–`0xefffffff` inclusive. This is DRAM bank 2
  of the live map, `09400000-efffffff` (**CONFIRMED**,
  [RAM_BOOT_READINESS.md § Reserved memory map](RAM_BOOT_READINESS.md#reserved-memory-map)).
- **Reserved set** inside that interval, all **CONFIRMED** from the same source:
  `0x0a100000` (DTB staging, 18,432 B), `0x0a200000` (ramdisk staging,
  823,296 B), `0x10000000` (CMA, 8 MiB, so `0x10000000`–`0x107fffff`),
  `0xedf00000` (DRM logo, 5,534,776 B, `0xedf00000`–`0xef3b76e7`),
  `0xeff00000` and `0xefff7000` (LUT/available/OP-TEE). Bank holes
  `0x00000000`–`0x001fffff` and `0x08400000`–`0x093fffff` are not RAM.

### 2.1 The table

| # | Condition on the printed value | Meaning | Handoff possible? | Exact next command |
|---|---|---|---|---|
| 1 | unset, or the `printenv` error line | The kernel destination is undefined. `env_get_addr` returns 0 for an absent variable (**CONFIRMED**, `0xa1611c`), and the kernel component takes the `No memory for image(%d)` error path at `0xa26ec0` (**CONFIRMED** code path, **NOT TESTED** on hardware). A handoff of an `ANDROID!` image cannot succeed on this boot path. | **No**, not through the Android image loader | Before stopping, decide whether a boot command that passes addresses explicitly exists: collect `printenv` with no argument and search the output for a `boot_android` or `bootm` definition that takes an address argument, and for `android_addr_r` anywhere in the text. If none exists, stop. Do not `setenv` as a workaround. |
| 2 | `0x10008000` (the stock v2 header value) | Same misalignment/overlap problem as today's fixture. The stored `kernel_addr_r` and the stock `text_offset=0x80000` satisfy the ARM64 2 MiB rule, but the 6.1 baseline has `text_offset=0` and `0x10008000` is not 2 MiB aligned (`0x14000000` would be) (**CONFIRMED** for the values, inference from the ARM64 boot protocol cited in [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md#offline-placement-screen)). The 35,823,624-byte kernel (`f6d33417…e4ee`, **CONFIRMED**) spans `0x10008000`–`0x12232008` and therefore crosses CMA `0x10000000`–`0x107fffff` and the header ramdisk/second/DTB regions. A judged overlap of 35,256,320 B under the reserve model and 34,246,664 B under the copy model is recorded (**CONFIRMED** as recorded values). | **No** for the current kernel | Run the placement screen in §2.2 with this value and require `CLEAN`. It cannot be clean for the current kernel; expect `REJECT` and treat row 2 as terminal for this artifact. |
| 3 | 2 MiB aligned, inside `0x09400000`–`0xefffffff`, and the whole kernel span avoids `0x0a100000`, `0x0a200000`, `0x0a100000`+18,432 B, `0x0a200000`+823,296 B, `0x10000000`–`0x107fffff`, `0xedf00000`–`0xef3b76e7`, `0xeff00000`–`0xefff7000`, and the bank holes | The kernel has a destination the loader can write and the ARM64 base rule can accept. "Aligned" is judged on `android_addr_r` minus `text_offset`, which for this baseline is `text_offset=0`, so the printed value itself must be 2 MiB aligned. This makes the handoff **plausible**, not authorised: nothing here proves DRAM is usable at that address, that the loader reaches the Android handler, or that the DTB the loader passes is the intended one. | **Plausible only** — gate 6 stays OPEN until §3 is settled and §4 passes | Run the placement screen in §2.2 with this value and require `CLEAN`. |
| 4 | anything else: inside a bank hole (`0x00000000`–`0x001fffff`, `0x08400000`–`0x093fffff`), outside `0x09400000`–`0xefffffff` (low bank, or the high bank `0x100000000`–`0x17fffffff`), not 2 MiB aligned after subtracting `text_offset`, or the kernel span touches any address in the reserved set | Reject. The specific reason is the first clause that matched, in this order: (a) in a bank hole, (b) outside bank 2, (c) misaligned, (d) kernel span overlaps a named reservation. The copy primitive does not validate destinations (**STRONG INFERENCE**, [audit §4](UBOOT_LOAD_PATH_AUDIT.md#4-reservation--sysmem--lmb-rejection-on-relocation)), so a wrong value is not caught by the loader; it is a write somewhere it must not go. | **No** | Stop. Record the value and the named reason. Do not adjust the environment and do not retry with another value. |

Row 3 explicitly does **not** include `0x10008000`: that value is row 2 and is
handled there, because its rejection is the recorded fixture problem rather than
the generic alignment rule.

An address inside bank 2 that is 2 MiB aligned but whose *kernel span* crosses a
reservation is row 4(d), not row 3: the screen is over the span, not the base.

### 2.2 The placement screen

The repository's offline screen models two hypotheses, `literal` (the v2 header
addresses) and `reference` (public-snapshot U-Boot defaults), and **not** the
environment hypothesis that drives this board (**CONFIRMED** from its source and
from [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md#offline-placement-screen)).
It therefore cannot accept an `android_addr_r` value on its own. Rows 2 and 3
require the screen to be run **with the supplied environment values**, meaning:

1. The same span rule is applied to `android_addr_r` as the base, with the same
   2 MiB alignment rule, the same three live banks, and the same four static
   reservation tuples the checker uses (`CMA`, `ramoops`, `drm-logo`,
   `drm-lut`) plus the two staging ranges the loader itself uses.
2. The outcome is `CLEAN` only when no clause of row 4 matches. Anything else is
   `REJECT`.

Whether a checker revision that takes `android_addr_r` as an explicit argument
exists in this repository is **UNKNOWN** at the time of writing; the current
`check-boot-memory.py` takes only the layout file. Its run on the packed
artifact, kept as the independent cross-check, is:

```bash
python3 -I -B scripts/build/check-boot-memory.py <layout.img>
```

Exit status is **0** for `PACKED PLACEMENT CLEAN`, **1** for `BLOCKED`, and **2**
for malformed or unsupported input (**CONFIRMED** from the script). An exit of
`0` is not evidence about the environment hypothesis, and exit `1` on the
literal hypothesis is the already-recorded outcome for the current fixture.

The screen is a constant-size extension of the offline parser and adds no runtime
code or dependency. It checks ranges, not usable DRAM or mapping attributes; a
`CLEAN` result says only that no modelled reservation and no alignment rule is
violated (**CONFIRMED** statement, **INFERRED** sufficiency for a boot).

---

## 3. Which command actually boots the project image

`fastboot boot` on this build writes `0x5242c300` to `pmugrf+0x200`
(`0xfdc20200`), tail-calls the bootm dispatcher with a NULL image pointer and
resets (**CONFIRMED**, [audit](UBOOT_LOAD_PATH_AUDIT.md#1-fastboot-command-table)).
It does not call `bootm` on the transferred buffer. The only code that parses
`ANDROID!` and copies components into RAM is reached from `bootm`, and the only
caller of the Android loader is the bootm Android branch (**CONFIRMED**). The
boot therefore has to come from a path that reaches that branch:

| Route | What must be true | Status |
|---|---|---|
| **Normal boot path.** `bootcmd=boot_fit;boot_android ${devtype} ${devnum};run distro_bootcmd;` (**CONFIRMED** as a default string) with an image staged where `boot_android` reads from. | That `boot_fit` fails or falls through and `boot_android` runs next; that `boot_android` is reachable and reads the intended source (`boot` partition or a staged buffer); and that the image it reads is this project's image. | **UNKNOWN.** Whether `boot_fit` falls through is **UNKNOWN**; whether `boot_android` exists as a command in `2017.09-gda9cccb-210610` is **UNKNOWN**; the exact arguments `${devtype}` and `${devnum}` resolve to at runtime is **UNKNOWN** until they are printed. Booting this route with the image in the `boot` partition requires a **forbidden write**. Staging the image anywhere else that `boot_android` would read is **NOT TESTED** and has no known mechanism. |
| **Explicit `bootm` at a U-Boot prompt.** An operator types `bootm` naming an image that is already in RAM. | That an `ANDROID!` image is present in RAM at an address the operator knows, that `bootm` with that address reaches the Android branch, and that `android_addr_r`, `ramdisk_addr_r` and `fdt_addr_r` hold acceptable values at that moment. | **UNKNOWN.** Getting the image into RAM without `fastboot` (which resets) or a storage read is **NOT TESTED**. `fastboot download:` transfers into a fixed staging buffer (**CONFIRMED**), but whether the buffer survives the reset the `boot` verb triggers, and at what address, is **UNKNOWN**. Whether `bootm` is reachable at a prompt of this build is **NOT TESTED**. |
| **`fastboot boot <layout.img>`.** | — | **Withdrawn.** **CONFIRMED** to arm a reboot only. It is not a boot mechanism on this board. |

Neither surviving route can be exercised without also closing
[gate 6](RAM_BOOT_READINESS.md#the-six-gates). Where a fact is unknown, it stays
unknown here: no route is recommended, and no route is marked ready.

---

## 4. Pre-flight checks before any boot

All four must pass for the exact artifact and the exact run. Each is a separate
recorded result; none substitutes for another.

| # | Check | Pass condition | Class |
|---|---|---|---|
| 1 | **BCB is clean** — `misc` offset `0x4000`, `struct bootloader_message.command[32]` | 32 zero bytes. Any `boot-recovery`, `boot-fastboot` or `--wipe_all` string is a **stop**, not something to clear ([CABLE_RAM_BOOT_PROCEDURE.md §2](CABLE_RAM_BOOT_PROCEDURE.md#2-the-misc-must-be-clean-gate--corrected-definition)) | **CONFIRMED** method, live value **CONFIRMED** for 2026-12-25 only |
| 2 | **Partition hashes recorded** — `boot`, `uboot`, `vbmeta`, `misc` | SHA-256 of each recorded from the live device immediately before the run and kept with it; these are the "before" side of the §6 diff | **CONFIRMED** method ([BACKUP_RECORD.md](BACKUP_RECORD.md)) |
| 3 | **Artifact SHA-256 verified** — `Image`, ramdisk, DTB, packed layout | Each digest computed on the host and equal to the digest recorded at build time; the `Image` reference digest is `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee` (35,823,624 B) | **CONFIRMED** value for that build |
| 4 | **Placement screen CLEAN for the supplied environment values** | §2.2 returns `CLEAN` for the printed `android_addr_r` and the printed `ramdisk_addr_r`/`fdt_addr_r`, not for the header values | **NOT TESTED** as an environment-hypothesis screen; see §2.2 on the missing input mode |

A passing pre-flight closes no gate by itself. Gate 5 (authorisation) requires a
recorded maintainer approval naming the exact command and artifact hash for the
run, and gate 6 requires the loader contract to be settled.

---

## 5. Abort criteria

Any one of these means stop immediately, preserve the session transcript and the
artifact hashes, and follow only the pre-approved return path. None of them is
something to work around.

1. `saveenv` has been typed, or any command that writes the environment.
2. Any BCB byte at `misc+0x4000` is non-zero at any pre-flight or post-run
   check.
3. `android_addr_r` classifies as row 1 or row 4 of §2.1.
4. The placement screen is not `CLEAN` for the supplied values.
5. An artifact digest differs from the recorded value.
6. The route chosen in §3 is one whose required facts are still UNKNOWN, or
   `fastboot boot` is being used as though it boots.
7. A different DTB is indicated than the one reviewed (`NEXUS_DIAG_FDT` or
   `NEXUS_DIAG_DT` disagree with the pinned tree).
8. A partition hash changes after the run, or an integrity check is
   inconclusive.
9. Any unexpected mode, write, reset, timeout or missing expected marker
   appears.
10. The run is a cold power cycle rather than a warm reboot after a diagnostic
    run, so the ramoops record would be lost (**CONFIRMED** for warm reboot only;
    cold persistence **NOT TESTED**).

---

## 6. Post-run verification

Read back after the board returns to Android over the same channel, and only
after an approved **warm** reboot. Both pstore files are read as shell (group
`log`); `adb root` is needed for block-device reads (**CONFIRMED**,
[BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md#live-validation-2026-12-25--pass)).

### 6.1 Markers in `console-ramoops-0`

`grep -aF` against each expected string. A missing line is a failure, not an
absence of data.

| Marker | Meaning |
|---|---|
| `NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC` | the diagnostic init started |
| `NEXUS_DIAG: PID=1` (the full line carries `machine=… release=6.1.172-nexus-diagnostic`) | the diagnostic kernel ran this init as PID 1 |
| `NEXUS_DIAG: IDLE` | init reached its idle loop and did not exit early |
| `NEXUS_DIAG_PROOF_BEGIN` … `NEXUS_DIAG_PROOF_END` | the effective-DTB proof block follows; both ends must be present |
| `NEXUS_DIAG_RELEASE` | exact kernel build (`uname-r=`, `uname-v=`) |
| `NEXUS_DIAG_FDT` | size of the kernel's effective FDT |
| `NEXUS_DIAG_DT` | the **effective tree's** compatible strings and root node name |
| `NEXUS_DIAG_TREE present=head` | the loader passed the header device tree |
| `NEXUS_DIAG_TREE present=second` | the loader passed the resource-entry copy |
| `NEXUS_DIAG_TREE present=absent` | the tree carries no marker, so it is not ours |
| `NEXUS_DIAG_PMSG node-created dev=M:m` | the pmsg device node was created from sysfs |
| `NEXUS_DIAG_PMSG marker-written` | the pmsg marker was written; it should survive a warm reboot |
| `NEXUS_DIAG_PMSG marker-skipped` | the node exists but the open failed |
| `NEXUS_DIAG_PMSG no-sysfs-device` | ramoops registered no pmsg0, or sysfs is not mounted |
| `NEXUS_DIAG_PMSG empty-sysfs-device` | the sysfs dev file was empty |
| `NEXUS_DIAG_PMSG unparsable-dev` | the sysfs dev string was not major:minor |
| `NEXUS_DIAG_PMSG mknod-failed` | the node could not be created |
| `NEXUS_DIAG_PANIC_AFTER_IDLE` | the bounded idle started; a reset follows |
| `NEXUS_DIAG_TRIGGERING_PANIC` | the panic is being raised now |

The banner `Linux version 6.1.172-nexus-diagnostic` identifies the release only;
both profiles share it, so it cannot stand in for the markers above
(**CONFIRMED**). The init makes one read-only procfs mount, so `/proc/device-tree`
is readable and the `NEXUS_DIAG_DT`/`_FDT`/`_TREE` lines should appear; `/sys` is
not mounted, so `NEXUS_DIAG_FDT` reports the `/sys/firmware/fdt` size only when
something else already exposed it (**CONFIRMED** limit).

### 6.2 Marker in `pmsg-ramoops-0`

```bash
grep -aF NEXUS_DIAG_PMSG_MARKER_6_1 /sys/fs/pstore/pmsg-ramoops-0
```

`NEXUS_DIAG_PMSG_MARKER_6_1` is the one line written through `/dev/pmsg0`; it
survives a warm reboot as `pmsg-ramoops-0` size 262,144 B region (**CONFIRMED**
region; marker captured live for the stock probe, **CONFIRMED** for the
mechanism). `/dev/pmsg0` has a dynamic major and exists only with devtmpfs and a
live ramoops backend, so a missing marker is ambiguous between "init did not
run" and "the node was absent"; the console markers disambiguate.

### 6.3 Partition-hash diff and BCB re-check

```bash
sha256sum /dev/block/by-name/boot /dev/block/by-name/uboot \
          /dev/block/by-name/vbmeta /dev/block/by-name/misc
dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null | xxd | head -2
```

Compare each digest against the §4 row 2 record and require the `0x4000` block to
be 32 zero bytes again. Identical hashes alone do not exclude transient writes or
changes elsewhere (RPMB, TEE rollback state, MAC persistence), so they are a
necessary check and not a proof of non-persistence (**CONFIRMED** limitation).

---

## 7. Summary of unknowns

These are the points where this page deliberately does not guess:

- The runtime value of `android_addr_r` — **UNKNOWN** until §1 is run.
- The runtime resolution of `${devtype}` and `${devnum}`, whether `boot_fit`
  falls through, and whether `boot_android` and `bootm` exist at a prompt of
  `2017.09-gda9cccb-210610` — **UNKNOWN** / **NOT TESTED**.
- Whether a `download:` buffer survives the reset that the `boot` verb triggers,
  and at what address — **UNKNOWN**.
- Whether a checker revision exists that takes `android_addr_r` as an explicit
  argument — **UNKNOWN** at the time of writing.
- Whether the exact `printenv` error text for a missing variable is as expected
  on this build — **NOT TESTED**.
- Which DTB the loader passes to Linux — **UNKNOWN**, unchanged from
  [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md#proven-versus-unproven).
