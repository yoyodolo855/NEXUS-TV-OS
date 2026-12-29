# RAM boot readiness (T13) — authoritative record

Single authoritative statement of the RAM-boot question for the X88 Pro 20
(RK3566). Every related page defers to this one; measured records behind it are
in [EVIDENCE_LOG.md](EVIDENCE_LOG.md), and the dated build/measurement
chronology is in the [build ledger](../kernel/BUILD_LEDGER.md).

> **The RAM-boot route has been tried and does not work on this unit (2026-12-29).**
> `fastboot boot` transfers the image successfully and then the board freezes on the
> boot logo — and it does so with the unit's **own stock boot image** as well as with
> ours, so the fault is the loader, not an artifact. It arms a reset and the reset
> re-runs DDR init, which destroys the buffer. Nothing below should be read as a plan
> to RAM-boot this board; the page is kept because the measurements that led here are
> still the record. The current route is a partition write, described in
> [NEXT_SESSION_RUNBOOK.md](NEXT_SESSION_RUNBOOK.md).

Supporting pages, each narrowly scoped:

| Page | Scope |
|---|---|
| [UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md) | Disassembly of the stored U-Boot: addresses, evidence trail |
| [HARDWARE_HANDOFF_STEPS.md](HARDWARE_HANDOFF_STEPS.md) | Ordered host-side next actions before any handoff |
| [LOADER_DECISION_TREE.md](LOADER_DECISION_TREE.md) | Read-only collection, classification of `android_addr_r`, boot-route requirements, pre-flight and abort list |
| [CABLE_RAM_BOOT_PROCEDURE.md](CABLE_RAM_BOOT_PROCEDURE.md) | Operator procedure for the two candidate routes |
| [FAILED_HANDOFF_RECOVERY.md](FAILED_HANDOFF_RECOVERY.md) | Operator decision branches for a failed attempt, and the risks that cannot be measured |
| [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md) | Log channels and diagnostic markers |
| [LIVE_HARDWARE_STATE.md](LIVE_HARDWARE_STATE.md) | Live device facts used as gates |
| [LIVE_DT_RECONCILIATION.md](LIVE_DT_RECONCILIATION.md) | Repo DTS versus the live tree |

## Current status

**PARTIALLY RESOLVED · hardware NOT TESTED · 2026-12-26.** The kernel destination
is now known from the live loader's own code, and the placement screen reports
CLEAN for it. What remains is not analysis: it is whether the board accepts and
runs this image, and whether it returns to Android afterwards. This page still
authorizes no reboot, transfer or write.

Findings, in order of weight:

1. **The kernel destination is known (CONFIRMED).** `boot_android`, the compiled
   command in this board's `bootcmd`, reads `kernel_addr_r` and rounds it down to
   a 2 MiB boundary; the unset fallback is `0x00c00800`. With the stored
   `kernel_addr_r=0x00a80000` the base is therefore **`0x00a00000`**. `android_addr_r`
   belongs to the separate `bootm` path this board does not take. See
   [the audit](UBOOT_LOAD_PATH_AUDIT.md#boot_android-disassembly-2026-12-26-read-from-the-live-partition).
   The blocked result recorded earlier came from screening the v2 header address
   `0x10008000`, which this code path never reads.
2. **The placement screens CLEAN (CONFIRMED arithmetic).** The diagnostic kernel
   at `0x00a00000` spans `0x00a00000-0x02c2a008`, inside bank 1 and clear of the
   staging buffers, CMA, the logo/LUT reservations and both bank holes. The
   ramdisk and DTB occupy their own staging slots by design.
   `check-boot-memory.py --env-addr android_addr_r=0x00a00000 ...` exits 0.
3. **`fastboot boot` is not the primitive.** On this board it writes a boot-mode
   marker and resets; it does not run the transferred buffer (**CONFIRMED**).
   A handoff must go through the normal boot path or an explicit loader command.
4. **No physical write channel.** The unit is reachable over Wi-Fi, and on
   2026-12-28 a Termux SSH session on port 8022 read `dmesg`, `lsusb` and the
   DT (`HARDWARE_HANDOFF_STEPS.md`, measured OTG behaviour). That session
   established **CONFIRMED** that the stock OTG port runs in host mode
   (`USB-HOST=1`, `USB=0`) and that the gadget fails with
   `failed to enable ep0out`, so Android-side USB fastboot is not available and
   no app-level privilege changes it. Uploading a file over SSH is possible;
   writing a partition is not.
5. **No in-kernel fallback.** Stock 4.19.172 has `# CONFIG_KEXEC is not set`
   (**CONFIRMED** from the live `/proc/config.gz`).

What is genuinely unproven: whether the loader accepts an image of this size at
`0x00a00000` (reservation, relocation, and the difference between `bootm`
component handling and `boot_android`), whether the component handoff is complete,
and whether the board returns to Android after a failed run. Those require one
hardware attempt.

What did advance on 2026-12-25: one live warm reboot validated stock ramoops
capture ([BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md)); the repo DTB compiles
against pinned 6.1 with the live three-bank memory map, logo/LUT reservations
and the `ttyFIQ0` console contract
([LIVE_DT_RECONCILIATION.md](LIVE_DT_RECONCILIATION.md)); a post-policy 6.1
diagnostic Image passed the resolved-config checker and QEMU PID 1/IDLE; and
the loader load path was disassembled and settled. None of these closes a gate.

## The six gates

All six must close before any handoff. Record dated, redacted evidence, build
identifiers and hashes; any unknown keeps T13 **BLOCKED**.

| # | Gate | State | What closes it |
|---|---|---|---|
| 1 | **Recovery** | OPEN | Verified accessible backups, board-specific recovery independent of Android, documented rollback and safe power/reset plan. [Backup record](BACKUP_RECORD.md): only `misc` write-back tested; `userdata` and RPMB excluded. [Loader and MaskROM restore](RESTORE_STOCK_FIRMWARE.md) NOT TESTED. **Resolved 2026-12-28:** the OTG port is the one next to the reset hole (**CONFIRMED**), a Loader device is reachable with the reset button and a USB cable without touching eMMC (**CONFIRMED**), and the loader permits arbitrary-sector access, `DirectLBA: Enable` (**CONFIRMED**). DRAM compatibility no longer applies: the unit's own loader selects the type at run time. **Still open:** a full restore has never been performed, and secure-boot fuse state is UNKNOWN because the loader refuses to report it. The decision branches for a failed attempt are in [FAILED_HANDOFF_RECOVERY.md](FAILED_HANDOFF_RECOVERY.md); they document the path but close nothing. |
| 2 | **Transport and policy** | OPEN | Matching firmware/configuration and approved passive UART evidence identifying active stages; safe entry/exit without BCB changes; bootloader fastboot identity (Android userspace fastbootd is a different endpoint); `download` and `boot` support; actual transfer limit; Android v2 handler; image checks and permitted verification state. Evidence for each, including error and reset paths. No unlock, no verification change, no fallback to flashing. |
| 3 | **Image and memory** | OPEN | Exact transferred bytes and SHA-256, full padded layout, ID, compression, effective arguments and DTB source. Half-open range checks for staging, relocated header/kernel, decompression workspace and output, ramdisk, FDT growth, U-Boot, secure firmware and reserved memory against proven DRAM banks. Requires safe alignment, available space and no conflicting live ranges — **and a placement hypothesis that matches the loader**, i.e. the environment, not the v2 header. |
| 4 | **Isolation and observation** | PARTIAL | Final DT after overlays, kernel drivers, built-in command line and a minimal RAM-only `/init` reviewed; persistent storage access, Android init, mounts, networking, updates and automatic reboot excluded; verified passive serial console and distinct markers for candidate kernel, effective tree and diagnostic init; bounded halt and approved return path; independent write observation and before/after integrity checks (identical hashes alone miss transient writes). The diagnostic `/init` markers exist and the warm-reboot pstore path is validated; the serial console does not exist. |
| 5 | **Authorization** | OPEN | [Engineering policy](../project/ENGINEERING_POLICY.md) and [backup gates](BACKUP_PLAN.md) followed; separate maintainer approval for mode changes and for each exact trial. Any possible persistent effect disqualifies the route as RAM-only. No speculative probes, loader swaps, environment saves, partition changes, lock or fuse operations. |
| 6 | **Loader contract** | OPEN | A proven mechanism that loads the candidate image from RAM on this board. The v2 header path is **CONFIRMED absent**; `fastboot boot` is **CONFIRMED** to arm a reboot only; `android_addr_r` is **UNKNOWN**. A U-Boot console (`printenv` is READ; `setenv` is a persistent change needing approval; `saveenv` is forbidden) or passive serial observation of a stock boot is the only identified route to the value. Writing the image to the `boot` partition is forbidden. |

## Measured facts

All values below are restated from primary pages; the dated measurement records,
command shapes and artifact hashes are in [EVIDENCE_LOG.md](EVIDENCE_LOG.md).

### U-Boot environment addresses

Stored U-Boot payload (`uboot` partition, first payload at byte `0xe00`, length
`0x1218b0`, SHA-256
`18481342b0aff97e0a1014a18765a03b33fb640af184b8c3f0a2668145333c6f`,
`board=evb_rk3568`, load VA `0xa00000`):

| Variable | Value | Evidence class |
|---|---|---|
| `kernel_addr_r` | `0x00a80000` | CONFIRMED (embedded default environment) |
| `kernel_addr_c` | `0x04080000` | CONFIRMED |
| `fdt_addr_r` | `0x0a100000` | CONFIRMED |
| `ramdisk_addr_r` | `0x0a200000` | CONFIRMED |
| `android_addr_r` | **absent from the default environment; no `env_set` cross reference; runtime value UNKNOWN** | CONFIRMED absence / UNKNOWN value |
| `bootcmd` | `boot_fit;boot_android ${devtype} ${devnum};run distro_bootcmd;` | CONFIRMED |

The live read-only ADB capture agreed with the stored strings and showed they are
not stale: `/proc/iomem` reports `Kernel code` starting at `0x00280000`, matching
the stored `kernel_addr_no_low_bl32_r=0x00280000` (`0x00280000` also appears in the
stored environment; the change of knowledge class is the match against live
`/proc/iomem`, not the string).
The live
`/chosen/linux,initrd-start/end` decode to `[0x0a200000, 0x0a2c8cd4)` (822,484
bytes), agreeing with `ramdisk_addr_r` as the *staging* address.

The stock `boot` partition v2 header declares kernel `0x10008000`, ramdisk
`0x11000000`, second `0x10f00000`, tags `0x10000100`, dtb `0x11f00000`, and the
post-boot `/chosen` values sit at `0x10f00000…`, so those addresses describe
where stock components *ended up*. They are not loader inputs (next section).
The live `/chosen` also reports eMMC normal mode, `ttyFIQ0` and early console
MMIO at `0xfe660000`; the DTB/DTBO indices are both zero and cannot distinguish
the two identical embedded trees. No USB handoff, kernel destination, physical
UART header or recovery transport follows from any of this.
The repository's host packing lab leaves addresses at tool defaults: the byte
verifier (`scripts/build/verify-boot-layout.py`) expects kernel `0x10008000`,
ramdisk `0x11000000`, second `0x10f00000`, tags `0x10000100` and DTB
`0x11f00000`. Those are fixture fields, not measured stock destinations.

### The loader ignores v2 header addresses

**CONFIRMED (exhaustive offset audit plus independent hand spot-check).** The only
Android v2 loader code in the stored image has a single caller, the bootm Android
branch. Across that load region the header is read only for `kernel_size` (0x08),
`ramdisk_size` (0x10), `second_size` (0x18), `page_size` (0x24),
`header_version` (0x28), `recovery_dtbo` (0x660) and `dtb_size` (0x670).
Reads of the address fields at offsets **0xc / 0x14 / 0x1c / 0x3c: none**.

Component destinations (**CONFIRMED**):

| Component | Destination |
|---|---|
| kernel | `env_get_addr("android_addr_r")` (`0xa26d14`/`0xa26d20`) |
| ramdisk | `env_get_addr("ramdisk_addr_r")` (`0xa26f34`/`0xa26f3c`) |
| dtb | `env_get_addr("fdt_addr_r")` (`0xa27210`/`0xa27218`) |
| second, dtbo | `malloc` buffer (`0xa24f98`) |

Two corollaries: `0x10008000` is **not** a "header + page" sentinel in this build
(the constant and its literal bytes do not occur in the 1,185,968-byte image,
**CONFIRMED**), and no LMB/`arch_lmb_reserve` check gates an env-sourced
destination — the copy primitive `0xa9b8e0` → `0xa9aed0` writes to the pointer it
is given (**STRONG INFERENCE**, not exhaustively proven for every bootm
sub-state). The build uses Rockchip's Sysmem/Bidram allocator, not LMB; its
overlap checks live inside the allocator and are not invoked for env-sourced
destinations. If `android_addr_r` is unset the kernel component takes the
`"No memory for image(%d)"` error path at `0xa26ec0`. Full evidence trail:
[UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md).

Earlier source review of a public Rockchip snapshot traced
[command dispatch](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/cmd/bootm.c#L107-L110)
into `board_do_bootm`, `android_image_get_kernel_addr` with its `0x10008000`
header+page sentinel, compressed handling at `kernel_addr_c`, and the optional v2
ID check. Those behaviours belong to a different revision and are **NOT** what
this board's build does; they are retained only as the reason a source-level
review could not settle the question, which is why the artifact was disassembled.
Recorded in the same snapshot: `CONFIG_RKIMG_BOOTLOADER` with `IMG_RK_DTB`
calling `rockchip_read_dtb_file`, and a concrete overlap check where the defconfig
stages at `0x00c00800` with limit `0x04000000` while an uncompressed kernel starts
at `0x00a80000`, just `0x180800` bytes below the staged header, so a larger kernel
extends into the source and the RAM copy path uses `memcpy`. Board setup can
change addresses, so neither the partition limit nor a successful download
resolves overlap.
See [EVIDENCE_LOG.md](EVIDENCE_LOG.md) for why the
artifact, not the snapshot, is the evidence of record.

### `fastboot boot` only arms a reboot

**CONFIRMED.** The fastboot command table (`0xabc320`, stride 16) maps
`boot`→`0xa88998`, `download:`→`0xa88b50`, `reboot`→`0xa89e48`. The `boot` verb
(`0xa88998`) installs the device callback `[client+0x20]`; the download path
completes through `0xa88c28`. Callback `0xa84c20` builds `0x5242c300` and stores it
to `pmugrf+0x200` (`0xfdc20200`, `rockchip,rk3568-pmugrf`; syscon `0xfdc20000`,
len `0x10000`), then tail-calls `0xa4c158(0,0,0,0)` → `0xa4c100`, which enters the
bootm state dispatcher with a NULL image pointer and resets. No `bootm` is called
on the downloaded buffer.

The consequence is binding on all build work: **the header load addresses in a
packed layout are inert on this board.** `fastboot boot` is not a "run this now"
primitive here; it arms the boot-mode register, and whatever boots next is the
normal boot path (whose placement follows the environment). The relocated pack
(SHA-256 `5b25daf7…`, [EVIDENCE_LOG.md](EVIDENCE_LOG.md)) remains a valid
artifact but its declared addresses control nothing on this board.
`fastboot` `OKAY` and the `Booting kernel..` string prove arrival only.

Validation status of the fastboot route (**NOT TESTED**): whether the handler is
compiled into `2017.09-gda9cccb-210610`, whether `getvar` exists, and the
download staging limit are known only from a near-dated public Rockchip snapshot
([00fc4eee](https://github.com/rockchip-linux/u-boot/commit/00fc4eee1a7fa3322621b793248769723baa97c1),
**INFERRED**). The stored strings contain `fastboot`, `bootm`, `getvar:`,
`download:`, `Booting kernel` and `rk-kernel.dtb`, which is corroboration, not
proof of a reachable handler. The reference download path copies bytes into
`CONFIG_FASTBOOT_BUF_ADDR` subject to `CONFIG_FASTBOOT_BUF_SIZE`; its `boot`
callback sends `OKAY` **before** invoking `do_bootm` on that buffer and resets if
it returns, so neither `OKAY` nor `Booting kernel..` proves execution. Android
userspace fastbootd, RockUSB Loader and MaskROM are different endpoints, and USB
identity alone cannot prove the command exists or is permitted.

### Reserved memory map

**CONFIRMED** from the live read-only capture (live `/proc/iomem` and DT):

| Bank | Range |
|---|---|
| 1 | `00200000-083fffff` (hole at `00000000-001fffff`) |
| 2 | `09400000-efffffff` (hole `08400000-093fffff`) |
| 3 | `100000000-17fffffff` |

Static reservations in the main bank: `0a100000` (18,432 B, DTB staging),
`0a200000` (823,296 B, ramdisk staging), `10000000` (CMA, 8 MiB),
`e9f00000` (DRM logo, 5,534,776 B), `eff00000`/`efff7000` (LUT/available/OP-TEE).
Live `MemTotal` was 7,892,900 kB, which double-counts the high bank. Physical DRAM
is 6 GiB (five independent live signals; the seller's "8 GB" is REPORTED and
contradicted — see [LIVE_DT_RECONCILIATION.md](LIVE_DT_RECONCILIATION.md) §2.1).

Conservative handling rule for any handoff: treat `0x0e9f00000`–`0x0efffffff`
(≈72 MiB, logo/LUT/dyndbg/OP-TEE) and `0x179000000`–`0x17fffffff` (≈152 MiB of
carves/IOMMU/firmware) as do-not-use, plus everything in the table above and the
bank holes.

### Offline placement screen

`scripts/build/check-boot-memory.py` screens three placement hypotheses against
the measured memory map. Only one of them applies to this board:

| Hypothesis | Address source | Weight |
|---|---|---|
| **env** | `android_addr_r`, `ramdisk_addr_r`, `fdt_addr_r` supplied on the command line or in a JSON file; no address for second/dtbo (`malloc`) | **Primary.** Matches the loader ([§ The loader ignores v2 header addresses](#the-loader-ignores-v2-header-addresses)) |
| literal | the v2 header's `kernel_addr`, `ramdisk_addr`, `second_addr`, `dtb_addr` | Comparison only; inert on this board |
| reference | public-snapshot U-Boot defaults (`kernel_addr_r=0x00a80000` etc.) | Comparison only; not a measurement |

The env hypothesis takes `--env-addr KEY=VALUE`, repeatable and comma-separated,
or `--env-file` naming a JSON object of the same keys. Addresses accept `0x` hex
or decimal and must be 32-bit. Keys are limited to the three loader variables
above; `kernel_addr_r` and other names are rejected because the loader does not
read them. Example:

```bash
python3 -I -B scripts/build/check-boot-memory.py <layout.img> --env-addr android_addr_r=0x03000000 --env-addr ramdisk_addr_r=0x0a200000 --env-addr fdt_addr_r=0x0a100000
```

Exit status:

* **0 — `ENV PLACEMENT CLEAN`.** The supplied env ranges are aligned and clear.
* **1 — `BLOCKED`.** A supplied env range conflicts (see the `env:` lines).
* **1 — `UNDETERMINED`.** `android_addr_r` was not supplied. The loader reads it,
  it has no default in the stored environment, and the kernel destination is
  therefore unknown; no placement claim is made. This case no longer reports
  `BLOCKED`, which was a statement about the inert header addresses.
* **2 — invalid.** Malformed image, arguments, environment value, or a missing
  required key (`android_addr_r`).

The env, literal and reference hypotheses are all evaluated by the same two
helpers, so the shared rules apply identically to each: 2 MiB base alignment
using the ARM64 `text_offset`, 8-byte DTB alignment, a shared 1 GiB-aligned
window of at most 32 GiB for kernel and initrd, containment in one stock DT bank,
and overlap with the four static stock reservation tuples. Only the env result affects the exit status;
literal and reference lines are printed as labelled information. The env screen
also keeps the kernel clear of the loader's own DTB staging (18,432 B at
`0x0a100000`) and ramdisk staging (823,296 B at `0x0a200000`) buffers, because a
kernel placed over either is clobbered before it runs; the ramdisk and DTB are
allowed to land on their own staging addresses. The tool checks
uncompressed ARM64 files in this board's Android v2 format only, uses the larger
of file and effective image size, and treats touching ranges as disjoint. It
cannot authorize a boot: neither the 32 GiB window nor a clean result establishes
usable DRAM or mapping attributes, and no live address was measured by it. It
adds no runtime code or dependency. Its unit tests cover touching ranges,
one-byte overlaps, window boundaries, DTB alignment, and the env interface
(clean, overlapping, missing `android_addr_r`, malformed values, `KEY=VALUE` and
JSON file forms). A
collected `iomem_root` kernel-code range can also be compared offline against the
stored default and the stock offset; masked or missing ranges stay unknown, and a
running kernel address may differ from initial placement because of relocation,
so neither that address nor the absence of a warning settles staging.

**Why the stock-address fixture is blocked, exactly:** the packed layout keeps
kernel `0x10008000` with a 35,823,624-byte kernel, spanning
`0x10008000-0x12232008`. That crosses CMA `10000000-107fffff` (8,355,840 B) and
the header ramdisk/second/dtb regions, and the base is misaligned: the
`text_offset=0` base `0x10008000` is not 2 MiB aligned (`0x14000000` would be).
The ARM64 boot protocol requires the kernel at `text_offset` from a 2 MiB aligned
base, which the stored `kernel_addr_r` and the stock `text_offset=0x80000` satisfy
and the new baseline's `text_offset=0` does not. The stock kernel was
31,318,024 bytes and fitted; the 6.1 diagnostic kernel is about 4.5 MB larger,
which is the whole conflict. Under the reserve model the artifact screen reports
35,256,320 bytes of overlap; under the copy model, 34,246,664 bytes. The
`text_offset` rule and DTB alignment come from the
[ARM64 boot protocol](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/Documentation/arm64/booting.rst#L134-L139);
a stock boot from storage cannot validate any of this.

A second static family matters to the isolation argument: the lab check passed
on both VM-built lab DTBs and on a fresh `apply` copy of the VM-built board tree
on 2026-12-24, while the source board DTB stayed unchanged at SHA-256
`bfc3942e81a016516a1f720d59fb8ec9233ae8ba86ae1c767933188904322144`.
Synthetic missing/ambiguous/tampered node tests passed locally and on the VM. The
hashes of that round are in [EVIDENCE_LOG.md](EVIDENCE_LOG.md).

### Device and connector evidence

- **CONFIRMED from repository records:** [inventory E4](../hardware/HARDWARE_INVENTORY.md)
  reports `orange`, `flash.locked=0`, verity enforcing. The
  [stored boot chain](../hardware/BOOT_CHAIN_ANALYSIS.md) contains U-Boot
  `2017.09-gda9cccb-210610`, SPL, TF-A and OP-TEE, and its FIT component hashes
  verify. The [non-A/B layout](../hardware/PARTITION_ANALYSIS.md) has a 64 MiB
  `boot` partition. Stock uses Android header v2, 2,048-byte pages, a gzip
  ramdisk, `second` containing an RSCE `rk-kernel.dtb`, and an identical v2 DTB.
  These facts establish neither the executing build nor its USB commands,
  security policy or tree selection.
- **Connector state (2026-12-24, network ADB shell uid 2000):** both
  `fe8a0000.usb2-phy` and `fe8b0000.usb2-phy` reported `USB=0`, `USB-HOST=1`,
  `USB_VBUS_EN=1`; UDC state remained `not attached`. Avoid powered
  host-to-host cables. No mode switch, transfer or reboot was performed.
- **Offline bank check:** the placement screen compares both address hypotheses
  against all three live memory banks and the four static stock reservation
  tuples (CMA, ramoops, DRM logo and LUT). A region spanning a bank hole fails
  even if its endpoints fall in RAM. Dynamic carveouts and handoff lifetimes are
  unknown.

### Host-only lab isolation check

Both console profiles require the same 20 root paths for storage, wireless,
Ethernet, USB, SATA, PCIe and SPI in
[lab-isolation.sh](../../scripts/build/lab-isolation.sh). The helper checks
exact paths before copying, so an addressed sibling cannot stand in for a
missing node. After packing, the lab verifies both embedded copies against the
normalized DTB and rechecks every required `status` on that DTB; each must
contain exactly `disabled` followed by one NUL. From the repository root with
`dtc`, `fdtget` and `fdtput`, run the synthetic test, or check existing build VM
artifacts offline (`LAB` is the layout output):

```bash
bash tests/build/test_lab_isolation.sh
bash scripts/build/lab-isolation.sh check "$LAB/rk-kernel.dtb"
```

To exercise the edits on the VM-built board DTB without packing, use a fresh copy:

```bash
scratch=$(mktemp -d)
bash scripts/build/lab-isolation.sh apply "$LAB/dt/rk3566-nexus-x88pro.dtb" "$scratch/lab.dtb"
bash scripts/build/lab-isolation.sh check "$scratch/lab.dtb"
```

An isolated `check` reads only the named DTB. The fixed list cannot detect new
controllers elsewhere or establish what the loader passes to Linux. This check
leaves the hardware gate blocked.

### ramoops behaviour

**CONFIRMED.** DT node `ramoops@110000`, size `0xF0000`, `timeout=0`,
`console_size=0x80000` (524,288), `pmsg_size=0x50000` (262,144),
`record_size=0x20000` (131,072); also `ftrace-size` present. Observed
`/sys/module/ramoops/parameters/dump_oops` is `1`, the driver default, not a
property. No boot argument is required.

One clean **warm** reboot on 2026-12-25 captured the full previous-boot console:
`/sys/fs/pstore/console-ramoops-0` 390,400 B (3,672 lines, `[0.000000] Booting
Linux…` through `reboot: Restarting system with command 'shell'`) and
`pmsg-ramoops-0` 262,132 B carrying the probe marker. Post-reboot hashes of
`boot`, `misc`, `uboot` and `recovery` matched the backups and the BCB was still
clean, so the test persisted nothing.

Constraints: the region sits in low System RAM without `no-map`, so
**cold-power-cycle persistence is NOT TESTED** (probable, not relied upon);
`/dev/pmsg0` has a dynamic major so the ramdisk does not create a static node;
`/proc` and `/sys` are not mounted by the diagnostic `/init`, so DT-proof lines
appear only if the environment already exposes them. Both packed lab trees
disable `/ethernet@fe010000`, so a `netconsole=` argument cannot enable it.

### Diagnostic console (offline only)

The original lab tree keeps `ttyFIQ0` and disables UART2, while the reduced
kernel omits the FIQ debugger. The live tree and the compiled board tree both
assign the FIQ debugger and UART2 the same pin group (GPIO0 offsets 24 and 25,
function 1), serial ID 2 and debugger speed 1500000. Compare phandles within each
tree only. The pinned `8250_dw.c` reads the serial alias and `8250_core.c` uses
its line on Rockchip. The optional `uart2` packing profile checks the source
mappings, disables the debugger, enables UART2 and selects `ttyS2,1500000n8` in
the lab copy; omitting the profile preserves the original packing experiment.

The DT cannot confirm the physical header, voltage, loader fixups, console
registration or usable output. QEMU uses PL011 and a different tree. Passive
observation of stock startup is required before any board trial. The
`uart2` fallback is checked against the compiled DTB by
`scripts/build/diagnostic-console.sh` plus `tests/build/test_build_guards.sh`.

### `kexec-load` utility (offline only)

The diagnostic initramfs has no shell, no ADB and no kexec tool. A small
`kexec-load` helper
(`device/nexus/rk3566_x88pro/diagnostic/kexec-load.c`) can optionally be added
by building the ramdisk with `NEXUS_RAMDISK_KEXEC=1`; the default build adds no
files. Current default-build digests are given in the note below.

> **Initramfs hashes after the tree marker (2026-12-26).** The `NEXUS_DIAG_TREE`
> marker adds `log_tag()` and one read-only procfs mount to `diagnostic/init.c`,
> so the earlier `init` (`0c7b08f2…`) and `ramdisk.cpio.gz` (`718edf93…`) digests
> no longer apply. Current measured values, reproduced by two independent builds
> and matching the QEMU run: `init`
> `15bdfe940bcec520a01aa115b7637870186bfc35efbc35d04b6fe40065780da8`,
> `ramdisk.cpio.gz`
> `933e6276…` and later. The current ramdisk is `f9e4aaa6…` after the runtime
> `/dev/pmsg0` node creation. The
> `smoke-packed.sh` pin was updated to match. The earlier digests remain in the
> build ledger as history.

What it does: parses `--kernel`, `--initrd`, `--dtb`, `--cmdline` (plus
`-e/--exec` and `--dry-run`), validates that each path is a regular file
(`O_RDONLY|O_NOFOLLOW`), refuses files over 64 MiB and an empty kernel, then
prints the `struct kexec_segment` array it *would* pass to the legacy
`kexec_load(2)` syscall with `KEXEC_ARCH_AARCH64` (`183 << 16`). The segment
checks mirror the kernel's `sanity_check_segment_list`: page-aligned `mem` and
`memsz`, `bufsz <= memsz`, no overlapping destinations, at most 16 segments.

What it deliberately does **NOT** do — and the header comment says so plainly:

- It does not synthesise an arm64 **purgatory / relocation stream**. On this
  arm64 tree the legacy `kexec_load` ABI is not "copy these files here and
  jump": the kernel builds `image->head` from the segment destinations and
  `arch/arm64/kernel/relocate_kernel.S` interprets it as an `IND_DESTINATION/
  IND_SOURCE/IND_INDIRECTION/IND_DONE` table, then jumps to `image->start`
  (which kexec-tools points into a purgatory linked at a known physical
  address). Without that purgatory a raw `Image` plan is not a boot contract.
- Consequently `-e/--exec` is refused by design; dry-run is the only action.
- It does not guarantee memory placement, that the target kernel will boot, or
  that this board's firmware/U-Boot will permit a second kernel.

The ABI facts (struct layout, `__NR_kexec_load == 104`,
`KEXEC_ARCH_AARCH64 == 183 << 16`, `KEXEC_DESTINATION_MEMORY_LIMIT == -1UL`,
`KEXEC_CONTROL_PAGE_SIZE == 4096`, the segment sanity rules) were read from the
pinned `kernel-hk-a14` (6.1.172) sources on the build VM. The parser and
refusal paths are covered by `tests/build/test_kexec_load.py`, which compiles a
host build with `-DKEXEC_LOAD_HOST` and needs no aarch64 toolchain.

### Symbol-presence sample (offline only)

`llvm-nm` found `dw8250_probe` and `pl011_probe` and no definitions for the
sampled `mmc_blk_probe`, `mmc_add_host`, `register_blkdev`,
`usb_register_driver`, `sock_register`, `pstore_register` or
`watchdog_register_device`. Remaining review includes linked RK808 RTC and OTP
probes, RTC synchronization, enabled OP-TEE, syscon reboot-mode and OTP nodes,
and the final loader-modified tree. Symbol presence alone cannot show that a
driver probed or wrote anything; do not infer absence of persistent effects from
an offline sample.

## What a handoff requires

A handoff is a deliberate, per-run-authorized use of the stock loader to run
this project's kernel from RAM without writing any partition. It requires all of
the following; anything less is an experiment, not a handoff.

**Transport (what the host must actually use).** Two USB paths exist and they are
different endpoints:

- **MaskROM loader download — `rkdeveloptool db` (RAM-ONLY class, approval
  required).** Rockchip
  [main.cpp `download_boot`](https://github.com/rockchip-linux/rkdeveloptool/blob/304f073752fd25c854e1bcf05d8e7f925b1f4e14/main.cpp#L1763-L1826)
  checks for MaskROM and opens a loader package; `CRKDevice::DownloadBoot` sends
  entry groups 471 and 472 via vendor requests. This needs a compatible, trusted
  DDR initialization and USB loader package for the board and ROM policy. The
  host routine supplies no Android image parsing, DTB selection, initramfs setup
  or Linux handoff, so loader-mode enumeration demonstrates a loader endpoint
  only. Its code can access storage. Neither a raw kernel nor `layout.img` is that
  package, and no loader substitution is proposed.
- **Bootloader fastboot — `fastboot boot` (RAM-ONLY class, approval required per
  run).** On this build it arms a reboot instead of running the image, so it is
  not a handoff transport until gate 6 closes.

**Evidence (before the run).**

1. The runtime value of `android_addr_r` (and a re-read of `kernel_addr_r`,
   `ramdisk_addr_r`, `fdt_addr_r`) from a U-Boot console or a passive serial log.
2. A placement screen run for the *environment* hypothesis — not the v2 header
   and not the public-snapshot staging defaults — reporting `ENV PLACEMENT CLEAN`
   (exit 0) for the exact artifact:
   `python3 -I -B scripts/build/check-boot-memory.py <layout.img> --env-addr
   android_addr_r=0x... [--env-addr ramdisk_addr_r=0x... --env-addr
   fdt_addr_r=0x...]`. Until `android_addr_r` is known the screen exits 1
   (**UNDETERMINED**) and makes no placement claim.
3. `fastboot getvar all` output from this board's loader, proving a `boot`
   handler and a `download` transfer limit exist (**READ**).
4. A pinned artifact set: `Image`, ramdisk, DTB, packed layout, each with
   SHA-256 recorded from the build host.
5. A verified-clean BCB (`misc` offset `0x4000`, 32 zero bytes —
   [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md)) and re-verified partition backups.
6. A recorded maintainer approval naming the exact command and artifact hash for
   this run.

**Approvals.**

- Gate 5 sign-off per run, and a separate approval for the mode change itself
  (`adb reboot bootloader` drops ADB).
- `saveenv` is forbidden outright. `setenv` is a persistent change and needs its
  own approval. Writing the image to `boot` is forbidden.
- A query-only mode-entry session is a mode change too and needs separate review;
  it cannot by itself establish safe placement or handoff.

**Observation (during and after the run).**

- A diagnostic `/init` that mirrors every line to `/dev/kmsg` so the record
  reaches ramoops (**CONFIRMED** in the current ramdisk,
  [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md#diagnostic-kernel-config-additions)),
  with the markers `NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC`, `NEXUS_DIAG: PID=1`,
  `NEXUS_DIAG: IDLE`, `NEXUS_DIAG_PROOF_BEGIN/END`, `NEXUS_DIAG_RELEASE` and the
  pmsg marker `NEXUS_DIAG_PMSG_MARKER_6_1`.
- A bounded halt and an approved return path; a **warm** reboot, never a cold
  power cycle, so the ramoops record survives.
- Independent write observation: BCB re-check plus before/after hashes of
  `boot`, `uboot`, `vbmeta`, `misc`. Identical hashes alone miss transient writes.

**Contingency.** If any unexpected mode, write, reset, timeout, missing marker,
different DTB or integrity mismatch appears, stop further action, preserve the
log, and follow only the preapproved recovery plan. Never infer support from a
host layout pass, a USB acknowledgement or a return to stock.

### Persistent effects to exclude

These are conditional source paths and review questions, **not observed writes
on this unit**:

- **Entry and reset:** the fastboot reboot handlers can write `boot-fastboot` or
  `boot-recovery` to the boot control block (BCB). Mode selection distinguishes a
  RAM flag from consuming and clearing `bootonce-bootloader` on `misc`. The saved
  pre-wipe `misc` image holds a factory `boot-recovery` / `--wipe_all` string at
  `0x4000` (see [EVIDENCE_LOG.md](EVIDENCE_LOG.md#2026-12-24--saved-image-inspection-misc));
  its interpretation depends on the active offset and recovery. Stop until
  resolved; do not clear it or try recovery as a probe.
- **Firmware state:** board setup can persist a generated LAN MAC; FIT rollback
  protection can write through Trusty; even AVB read callbacks can initialize
  rollback or lock state on certain TEE errors (all from the public snapshot,
  **INFERRED** for this build). Establish reachability, secure storage backend,
  environment saves, boot counters and failure handling for the actual build. A
  normal eMMC hash cannot rule out RPMB changes.
- **Payload and fallback:** a stock ramdisk, Android shutdown/startup, recovery,
  filesystem journal replay or watchdog fallback can write independently.
  Disabled nodes in a packaged DTB protect nothing before Linux or if a different
  tree is passed. A read-only root option alone is insufficient.
- **Reference-source entry and reset paths** (public snapshot, INFERRED only):
  the USB gadget reboot handlers can write `boot-fastboot` or `boot-recovery` to
  the BCB, and mode selection consumes and clears `bootonce-bootloader` on
  `misc`. The [saved `misc` inspection](BACKUP_RECORD.md#restore-test-2026-12-22-pass)
  records the stale factory string that the 2026-12-24 inspection explains; its
  interpretation depends on the active offset and the recovery, so it is not
  cleared and recovery is not used as a probe. The reachability of these paths in
  the stored build is **NOT TESTED**.
- **CMA:** the stock DT's reusable `linux,cma` pool is `[0x10000000, 0x10800000)`,
  and the stock node carries an `inactive` property while `CmaTotal` reports
  8192 kB. Treat the overlap with the literal diagnostic kernel range as a
  conditional reservation conflict; neither the active pool address nor the DT
  selected at a future handoff is established.

## Removable storage as a write channel (measured 2026-12-28)

The operator asked whether the SD slot could carry the diagnostic boot, since
USB cannot. The answer from the running system is **not on this unit as
configured**:

| Measurement | Value |
|---|---|
| MMC controllers in the DT | `dwmmc@fe2b0000`, `dwmmc@fe2c0000`, `sdhci@fe310000`, `dwmmc@fe000000` |
| `androidboot.boot_devices` | `fe310000.sdhci,fe330000.nandc` |
| `mmc0` binds to | `fe2b0000.dwmmc` — a data controller, **not** the SD slot |
| Block devices present | only `mmcblk2` (eMMC); no `mmcblk0`/`mmcblk1` |
| `sdhci@fe310000` DT | `status = okay`, but **`cd-gpios` is empty** and no `non-removable` or `broken-cd` |

The slot the SoC lists first for booting has no card-detect GPIO in this tree,
and nothing is bound as a card host behind it. A card inserted today would not
be seen by Android. Whether the *bootrom* probes it before Android is a separate
question, answerable only by a power-on attempt with a card in place and is
**NOT TESTED**.

Consequence: SD is not a route to write the diagnostic kernel on this stock
system. It remains a candidate only for a bootrom-level test, which tells us
nothing if it fails.

## Proven versus unproven

**Proven (CONFIRMED).**

- The stored loader ignores the Android v2 header load addresses and places
  components from the environment, with `malloc` for second/dtbo.
- `0x10008000` is not a sentinel in this build.
- `fastboot boot` writes the boot-mode magic and resets without calling `bootm`.
- The embedded default environment values listed above, and that `android_addr_r`
  has no default and no `env_set` cross reference.
- The live memory map, static reservations, physical DRAM size and stock header
  values, from the read-only capture.
- Warm-reboot ramoops capture works end to end on stock, and persisted nothing.
- Stock 4.19.172 has no `CONFIG_KEXEC`, no `CONFIG_NETCONSOLE`, and ramoops is
  bound.
- The repo DTB compiles at pinned 6.1 with the reviewed values, and the 6.1
  diagnostic Image passes its config checker and QEMU PID 1/IDLE.

**Unproven (NOT TESTED or UNKNOWN).**

- The runtime value of `android_addr_r` — so the kernel destination on this
  board for an `ANDROID!` image is unknown outside stock boot.
- Whether the fastboot `boot` handler and an Android image handler are compiled
  into `2017.09-gda9cccb-210610`, and what the transfer limit is.
- Which DTB the loader passes (embedded `second`, header dtb, or a storage tree).
- Any hardware boot of this project's kernel by any route; no transfer, no
  write, no probe has been attempted.
- Cold power-cycle persistence of ramoops.
- Recovery after a failed handoff, and the exact OTG port and cable. The
  operator branches for a failed attempt are in
  [FAILED_HANDOFF_RECOVERY.md](FAILED_HANDOFF_RECOVERY.md); several of them reach
  steps that are NOT TESTED there, which is why the item stays open.
- Whether the diagnostic kernel would produce console output on this board
  (QEMU uses PL011 and its own tree; UART2 was never exercised).
- Bit-for-bit kernel reproducibility from a different output directory: measured
  to fail on 2026-12-28 (`BUILD_LEDGER.md`). The config reproduces exactly; the
  `Image` differs in 2.68% of its bytes at the same size, and the object-level
  cause is the embedded compilation directory, proven by experiment, plus
  address shifts that reach `.text`/`.rodata`/`__bug_table`; a section-by-section
  comparison shows the differing values are small consistent offsets, not changed
  content, so the two Images are functionally equivalent and `f6d3341…` remains
  the artifact of record.
  Every driver-behaviour claim derived
  from symbol presence alone (`llvm-nm` found `dw8250_probe` and `pl011_probe`
  and no definitions for the sampled `mmc_blk_probe`, `mmc_add_host`,
  `register_blkdev`, `usb_register_driver`, `sock_register`, `pstore_register` or
  `watchdog_register_device`; symbol presence cannot show that a driver probed).
- Whether a second kernel can be kexec'd at all: `kexec-load` only plans a
  segment array and does not generate the arm64 purgatory/relocation stream that
  a legacy `kexec_load` boot requires, so no kexec handoff has been attempted via
  it and none is claimed.
