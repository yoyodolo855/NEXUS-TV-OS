# Hardware handoff — supporting page

**Status: analysis and ordered next actions. NOT executed, NOT authorized by
this page.**

> **Superseded artefact (2026-12-31).** The `layout.img` section below was built on
> 2026-12-27 with `mkbootimg`, which writes no recovery DTBO (`dtbo_size = 0`). The
> 2026-12-30 control (`ctrl-nodtbo`, stock kernel and tree with the DTBO removed)
> failed to boot, so an artefact without a DTBO is not a viable handoff candidate
> for this board. Every later pack therefore repacks a stock image with
> `scripts/build/repack-boot-image.py` so the DTBO is carried with a recomputed offset.
> The current test artefacts are `LED1` (`5be65671…`, stock recovery plus the
> LED-marked 6.1 kernel) and the fresh diagnostic build
> (`dddc388f…`, Image 35,823,624 B, config `afe3d2f0…`). Keep this page for the
> analysis and ordering; do not rebuild `layout.img` from it as a handoff image.

This page holds one thing: the order in which the open questions should be
closed before a handoff is attempted. It does not restate the loader conclusion
or the gate definitions.

- [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md) is the authority on status,
  gates, measured facts and what a handoff requires. It also states what the
  loader does with each component and why a repacked header is inert here.
- [UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md) holds the disassembly
  evidence for those statements.
- [EVIDENCE_LOG.md](EVIDENCE_LOG.md) holds the dated measurement records.
- [LOADER_DECISION_TREE.md](LOADER_DECISION_TREE.md) turns the output of action 1
  below into a mechanical accept / reject of the printed `android_addr_r`, and
  lists what must be true before a boot.
- [CABLE_RAM_BOOT_PROCEDURE.md](CABLE_RAM_BOOT_PROCEDURE.md) is the operator
  procedure and the prohibited-operation list.

> **Revision note.** An earlier revision of this page assumed `fastboot boot
> layout.img` would place kernel, ramdisk and DTB at the addresses declared in
> the Android v2 header. That is wrong for this board and was disproved by
> disassembly; the earlier ordered command list is withdrawn. The order below
> replaces it.

---

## 1. What is unknown, and why it is first

The stored loader takes the kernel destination from the environment variable
`android_addr_r`. That variable has no default and no `env_set` cross reference
in the stored image (CONFIRMED absence, UNKNOWN runtime value). Until it is
known, the kernel's destination for an `ANDROID!`-format image on this board is
genuinely unknown, and the loader's error path is `"No memory for image(%d)"`.

`check-boot-memory.py` also screens a `literal` hypothesis (header addresses)
and a `reference` hypothesis (public-snapshot U-Boot defaults). Both are real
risks, but neither drives this board, and their lines are comparison output that
does not affect the exit status. Only the environment hypothesis
(`--env-addr`/`--env-file`) does, and it stays UNDETERMINED (exit 1) until
`android_addr_r` is known.

## 2. Ordered actions

| # | Action | Why | Risk |
|---|---|---|---|
| 1 | Confirm what `android_addr_r` resolves to (U-Boot console `printenv`, or a `getvar` that exposes it) | It decides the kernel address | READ-only |
| 2 | Fix the diagnostic init to log to `/dev/kmsg` + `/dev/pmsg0` | Makes any run verifiable afterwards | none (host) | Done 2026-12-25; see [EVIDENCE_LOG.md](EVIDENCE_LOG.md#2026-12-25--kmsgpmsg-observable-diagnostic-init-and-ramdisk) |

Actions 1 and 2 are ordered as originally written; action 2 has since been
completed and is listed in place to keep the plan legible. Remaining actions:

| # | Action | Why | Risk |
|---|---|---|---|
| 3 | Classify the collected value with [LOADER_DECISION_TREE.md §2](LOADER_DECISION_TREE.md#2-immediate-classification-of-android_addr_r) | Unset, stock, plausible or rejected is a mechanical call, not a judgement | READ-only |
| 4 | Re-run `check-boot-memory.py` with `--env-addr android_addr_r=…` (and the ramdisk/FDT values) for the exact artifact | The only hypothesis that applies | none (host) |
| 5 | Re-confirm the fastboot handler identity against this board's build | The handler's presence is INFERRED from a near-dated public snapshot | READ-only or passive UART |
| 6 | Only then consider a handoff, with a mechanism that actually runs this image | No mechanism is proven today, so no artifact is cleared to run. Placement
decisions therefore resolve to "obtain a proven loader mechanism" rather than to
a better pack; repacking the v2 header with other addresses changes nothing. The
host-only packing workflow is unchanged and remains the way individual artifacts
are made and checked; what is missing is a loader that reads them from RAM. | owner approved, per run |

Action 1 needs either a U-Boot console or a `getvar`. A `getvar` cannot print
environment variables, so this most likely needs the serial/U-Boot console that
is not available on this unit.

## 3. Handoff artifact

One host-built artifact is the candidate for any later trial. It is a repack of
the diagnostic Image and ramdisk with the `loader` placement of
`scripts/build/boot-layout-lab.sh`, so its declared v2 header fields name the
addresses `boot_android` uses rather than the stock fixture's
`0x10008000`-family values.

**Build inputs** (build VM `/home/nexusbuild/nexus`):

| Input | SHA-256 |
|---|---|
| `work/diagpolicy.ssHA5HZ2/diag/arch/arm64/boot/Image`, 35,823,624 B | `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee` |
| `work/loader.SOlfW051/ram-kmsg/ramdisk.cpio.gz`, 264,482 B | `fe4687c11bb8daa829e1c4b3c1b43da29fc2a276acf1a2c6abc750c7741b3116` |

The ramdisk is the current `scripts/build/build-diagnostic-ramdisk.sh` output:
the `/dev/kmsg` mirror, the early and `PROOF_END` markers, the `NEXUS_DIAG_TREE`
provenance line, the bounded idle that panics back to the normal boot path, and
one read-only procfs mount. `smoke-packed.sh` pins this ramdisk
(`f9e4aaa6…`), so it accepts only an artifact built from the current script.

Two earlier fixtures are superseded and must not be used:
`work/diagpolicy.ssHA5HZ2/ram/ramdisk.cpio.gz` (`fc795752…df33`, init
`97c1cae5…8dc7`) prints only the two legacy `NEXUS_DIAG:` lines and
`smoke-qemu.sh` rejects it; and any pack made before the `dtb_offset` fix, which
declared the DTB at `0x10100000`.

**Pack command** (from a checkout with `fdtput`, `dtc`, `cc` and `python3`):

```bash
bash scripts/build/boot-layout-lab.sh "$HOME/nexus/kernel-hk-a14" \
  "$HOME/nexus/work/diagpolicy.ssHA5HZ2/diag/arch/arm64/boot/Image" \
  "$RAMDISK" "$HOME/nexus/work/loader-new" original loader
```

**mkbootimg arguments** used by the `loader` profile, with the pinned
`scripts/mkbootimg`:

```text
--kernel <Image> --ramdisk <ramdisk.cpio.gz> --second resource.img --dtb rk-kernel.dtb
--board NEXUS-LAB --cmdline rdinit=/init --header_version 2 --pagesize 2048
--base 0x00a00000 --kernel_offset 0 --ramdisk_offset 0x09800000
--tags_offset 0x00000100 --dtb_offset 0x09700000
```

**Decoded header** (`unpack_bootimg`, v2, page size 2048):

| Field | Value |
|---|---|
| kernel | `0x00a00000`, 35,823,624 B |
| ramdisk | `0x0a200000`, 264,482 B |
| second | `0x01900000`, 159,744 B |
| tags | `0x00a00100` |
| dtb | `0x0a100000`, 158,571 B |
| command line | `console=ttyFIQ0,1500000n8 earlycon=uart8250,mmio32,0xfe660000 rdinit=/init panic=5 reboot=panic_warm` (`fiq-debugger` status `okay`) |
| header size / recovery dtbo | 1660 / absent |

**Artifact (final, rebuilt and verified 2026-12-27):** `layout.img`,
36,413,440 bytes, SHA-256
`e220db6eb8f807df5e27982a20f87188eaf5e799dc5627690a5f9625ffaa35be`, packed
from the diagnostic Image and the current diagnostic ramdisk with the `original`
console profile (the live `ttyFIQ0` FIQ console) and the `loader` placement.

| Input | SHA-256 | Size |
|---|---|---|
| diagnostic `Image` | `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee` | 35,823,624 B |
| diagnostic `ramdisk.cpio.gz` | `f9e4aaa640dac63a59e4b11ccb9461f78477cf9972d0ce491ca18df18f1e4df8` | 264,653 B |
| `init` inside it | `15bdfe940bcec520a01aa115b7637870186bfc35efbc35d04b6fe40065780da8` | — |

Verification sequence, all passing: `boot-layout-lab.sh` prints
`LAYOUT_ONLY_DONE` and every `SHA256SUMS` entry checks; `check-boot-memory.py`
with `--env-addr android_addr_r=0x00a00000 --env-addr ramdisk_addr_r=0x0a200000
--env-addr fdt_addr_r=0x0a100000` exits 0; `smoke-packed.sh` round-trips all four
payloads and reaches PID 1 in QEMU. Decoded with `unpack_bootimg`: kernel
`0x00a00000` / ramdisk `0x0a200000` / second `0x01900000` / tags `0x00a00100` /
dtb `0x0a100000`.

**The console token must match the tree.** The `original` profile keeps the
`ttyFIQ0` FIQ console that the unit actually uses, and its packed command line
names `console=ttyFIQ0`. The `uart2` profile is a fallback: it disables
`fiq-debugger`, enables `/serial@fe660000` and names `console=ttyS2,1500000n8`,
so a `uart2` pack carrying `console=ttyFIQ0` would point printk at a device that
tree removes. `boot-layout-lab.sh` now derives the token from the chosen profile,
and the verifier requires a `console=` token to be present.

**Rebuild and confirm the recorded values before any attempt.** On a build host
that has only `scripts/` and `device/`, point the guard at the document:

```bash
python3 scripts/build/check_handoff_artifact.py <layout.img> \
  --doc <checkout>/docs/recovery/HARDWARE_HANDOFF_STEPS.md
```

It exits 0 only when the size and SHA-256 match the record above, 1 on any
mismatch, and 2 when the document or file cannot be read. A rebuild that does not
reproduce `e9c04e99…` means either this page or the build is wrong; do not proceed
until that is resolved.

Superseded artifacts from earlier in the same day (do not use): the
36,411,392-byte packs before the `dtb_offset` fix, and any pack built from the
pre-marker init.

**What the declared fields do and do not mean.** `boot_android` takes the kernel
from `round_down(kernel_addr_r, 2 MiB)`, the ramdisk from `ramdisk_addr_r`, the
DTB from `fdt_addr_r`, and allocates `second` with `malloc`
([UBOOT_LOAD_PATH_AUDIT.md § boot_android](UBOOT_LOAD_PATH_AUDIT.md#boot_android-disassembly-2026-12-26-read-from-the-live-partition)).
The kernel, ramdisk and DTB fields repeat those destinations, so the header and
the environment agree; the agreement is a property of the values, not evidence
that the header is read. The `second` field cannot hold the requested
`0x09f00000`: the pinned `mkbootimg` adds `second_offset` to the ramdisk address
(`base + ramdisk_offset + second_offset`) and truncates the sum to 32 bits, and
`0x09f00000` lies below the ramdisk, which needs a negative offset. It keeps the
default and no path applies it. The `0x0a800000` variant of the same address is
also out of reach; see the comment block in the script.

**mkbootimg behaviours that constrain the fields** (pinned
`scripts/mkbootimg`, measured on the build VM): arguments are parsed with
`int(x, 0)`, so a value without `0x` is decimal; `second_addr` is
`base + ramdisk_offset + second_offset + tags_offset`, so it accumulates the
ramdisk address; `kernel_addr`, `ramdisk_addr`, `second_addr` and `tags_addr`
are packed with `pack('I')`, which truncates the summed value, so an offset that
pushes a sum past `0xffffffff` silently wraps; `dtb_addr` is `pack('Q')`.
With base `0x00a00000`, a `dtb_offset` of `0x0f700000` wraps to `0x10100000`, so
the DTB offset that works is `0x09700000`.

**Host-only results:**

* `check-boot-memory.py` with
  `--env-addr android_addr_r=0x00a00000 --env-addr ramdisk_addr_r=0x0a200000 --env-addr fdt_addr_r=0x0a100000`
  exits 0 with `ENV PLACEMENT CLEAN`. The `literal` line reports
  `kernel/second overlap: 159744 bytes` because the header repeats those
  destinations; literal lines are comparison output and do not affect the exit
  status.
* `verify-boot-layout.py` echoes
  `declared: kernel 0x00a00000, ramdisk 0x0a200000, second 0x01900000, tags 0x00a00100, dtb 0x0a100000`.
* `verify-loader-placement.py` reports `LOADER_HEADER_MATCH`.
* `unpack_bootimg` recovers kernel, ramdisk, second and DTB byte-identical to the
  inputs. QEMU virt prints `NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC`,
  `NEXUS_DIAG: PID=1`, `NEXUS_DIAG: IDLE`, `NEXUS_DIAG_PROOF_BEGIN/END` and then
  the init's own idle-then-panic (`Kernel panic - not syncing: Attempted to kill
  init!`), which is the designed end of that init. QEMU uses its own virt tree
  and PL011, so this proves the packed bytes only. `smoke-packed.sh` was not
  used end to end: it pins the older ramdisk hash, so it can only accept that
  pair; the same four `cmp` checks were run with the same pinned
  `unpack_bootimg` and `verify-boot-layout.py`.

None of this closes a gate: no mechanism that loads this image from RAM on the
board is proven, the header fields are inert, and the board behaviour is
untested. The artifact must not be flashed or written to the `boot` partition.

## 4. Consumed by the authoritative page

The four-row question table (header addresses honoured; component destinations;
`0x10008000` sentinel; `fastboot boot` via `bootm`) and the statement that
repacking the v2 header changes nothing on this board are recorded once, in
[RAM_BOOT_READINESS.md § The loader ignores v2 header addresses](RAM_BOOT_READINESS.md#the-loader-ignores-v2-header-addresses)
and [§ `fastboot boot` only arms a reboot](RAM_BOOT_READINESS.md#fastboot-boot-only-arms-a-reboot).

## 5. Current conclusion

**There is no established, evidence-backed way to run this project's kernel on
this unit from this environment.** The `fastboot boot` premise (that it runs the
image) is disproved, and kexec is impossible on stock 4.19. That leaves:

- a U-Boot console (`printenv` to read, `setenv` is a persistent change needing
  approval, `saveenv` is forbidden) to learn or alter `android_addr_r`, or
- writing the image to the `boot` partition (**forbidden**), or
- a serial console to watch a stock boot and infer placement.

The blocker is better characterised than before, but it is still a blocker.

## 6. Do-not list

Unchanged from [CABLE_RAM_BOOT_PROCEDURE.md §5](CABLE_RAM_BOOT_PROCEDURE.md#5-do-not-do-list).
In particular: no `fastboot flash`, no `fastboot erase`, no `fastboot oem`, no
`fastboot flashing`, no `saveenv`, and do not treat `fastboot boot` as proof this
project's kernel ran.

## Measured OTG behaviour (2026-12-28, read from the running stock system)

These values came from the unit over a Termux SSH session, not from a console.

| Source | Value |
|---|---|
| `dmesg` | `dwc3 fcc00000.dwc3: failed to enable ep0out` |
| `dmesg` | `phy phy-fe8b0000.usb2-phy.5: No vbus specified for otg port` |
| `extcon1/state` | `USB=0  USB-HOST=1  USB_VBUS_EN=1  SDP=0` |
| `/sys/class/udc/` | `fcc00000.dwc3` (a device controller exists) |
| `lsusb` | `Bus 005 Device 002: ID 2717:5013` — a Xiaomi device on the *box's own* host bus |
| DT | `usbdrd/dwc3@fcc00000` and `usbhost/dwc3@fd000000`; both PHYs expose an `otg-port` |

`USB-HOST=1` with `USB=0` means the OTG port is driving a host bus and is not
presenting itself as a USB device. A host controller cannot be seen by a PC,
which is why `fastboot devices` never enumerated from Android and why every
write failed. `failed to enable ep0out` is the gadget failing to bring up its
control endpoint for the same reason.

This is a measurement of the stock Android USB stack. It does not describe the
loader, which runs its own USB stack before Android starts; the operator saw a
serial number in `fastboot devices`, so the loader does enumerate. Whether the
loader's fastboot can complete a transfer is still NOT TESTED.

Consequence: no Android-era route to USB fastboot exists on this unit, and no
app-level privilege changes that. The remaining routes are the loader (MaskROM
via the hardware button) and removable storage. Neither has been attempted.
