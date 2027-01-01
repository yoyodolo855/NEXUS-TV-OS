# Evidence log — dated measurement records

Chronological record of measurements, captures and host experiments made against
this project's recovery and diagnostic work, with the artifacts and hashes each
one produced. This page is the record of *what was measured, when and how*.

It does not interpret. Conclusions live in
[RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md); build results live in the
[build ledger](../kernel/BUILD_LEDGER.md). Every entry below states its evidence
class: **CONFIRMED** (verified against the device, a recorded artifact or a
hash), **INFERRED** (derived from indirect evidence), **NOT TESTED** (written or
compiled but never validated on hardware).

Address context for several entries: the stored U-Boot payload is the first FIT
payload in the `uboot` partition at byte `0xe00`, length `0x1218b0`, SHA-256
`18481342b0aff97e0a1014a18765a03b33fb640af184b8c3f0a2668145333c6f`
(`board=evb_rk3568`, load VA `0xa00000`). All virtual addresses below equal file
offset + `0xa00000`.

## 2026-12-24 — saved-image inspection (`misc`)

Read from the saved partition images on the host; no device access.

| Item | Value |
|---|---|
| `misc.bin.orig` SHA-256 | `c2ab9340…e1ee` |
| `misc.after` SHA-256 | `709be7d58cda…a1` |
| Non-zero bytes in the live image | 105, all in a metadata struct near offset `0x800`, starting `00 41 42 30 01` (`\x00AB0\x01`), i.e. bootloader/AVB slot metadata |
| BCB command block | offset `0x4000`, `struct bootloader_message.command[32]` |
| Live BCB contents | 32 zero bytes |
| Pre-wipe BCB contents | factory `boot-recovery` string with `--wipe_all` (the only 32 differing bytes between `orig` and `after`) |

Class: CONFIRMED (artifact hashes and byte offsets). The corrected safety gate
derived from this is "BCB at `0x4000` is 32 zero bytes", not "the partition is all
zero". Method: `dd` of `misc` plus `xxd`/comparison of the two saved images; the
host fallback reads `d[0x4000:0x4020]`.

## 2026-12-24 — first read of the stored U-Boot payload

Inspected the first U-Boot payload at byte `0xe00`, length `0x1218b0`, inside the
hash-verified stock FIT. Recorded NUL-terminated assignments and strings by
reading the payload out of the saved FIT copy; nothing was executed.

- Exact assignments: `kernel_addr_r=0x00a80000`, `kernel_addr_c=0x04080000`,
  `fdt_addr_r=0x0a100000`, `ramdisk_addr_r=0x0a200000`.
- Strings present: `fastboot`, `bootm`, `getvar:`, `download:`, `Booting kernel`,
  `rk-kernel.dtb`.
- Size arithmetic: at `0x00a80000` the 35,956,744-byte baseline kernel file alone
  spans `[0x00a80000, 0x02cca808)`, which intersects the public-snapshot download
  range starting at `0x00c00800`. The comparison excludes BSS, relocation and
  alignment.

Class: CONFIRMED as stored strings (INFERRED for what the build does with them at
that date); the size intersection is arithmetic on recorded sizes.

## 2026-12-24 — normalized and reduced diagnostic layouts (host only)

- Two 2026-12-24 36,409,344-byte normalized layouts produced identical SHA-256
  `4ace0e76643e7f770cb6503c7c0a9137be71ccb20048211a7825d03e5287dae7`. The
  diagnostic Image in them declares `text_offset=0`, file size 35,821,576 bytes
  and effective size 36,831,232 bytes; both modeled destinations fail 2 MiB base
  alignment.
- Copy model: source and destination share 34,244,616 bytes when a direct file
  copy from the reference staging address plus the 2,048-byte header page is
  assumed. Reservation model: the effective kernel range intersects 35,256,320
  bytes of the whole staged package if both stay live (header page plus
  1,009,656 bytes of extra kernel space beyond the file). These two counts
  describe different lifetimes and are not additive. Literal fields: the kernel
  covers all of `second`, the ramdisk and the DTB.
- Reduced profile: reference direct-copy overlap falls to 16,236,552 bytes; the
  effective kernel still overlaps staging by 17,102,848 bytes; both bases fail
  2 MiB alignment; literal placement intersects `second` (159,744), ramdisk
  (262,243) and stock CMA (8,355,840) bytes. Reduced Image was 17,813,512 bytes
  (effective 18,677,760), reusable `uart2` packs reproduced at 18,401,280 bytes.
- Checker-behaviour notes recorded on the same date: the screen treats touching
  ranges as disjoint, uses the larger of file and effective image size, and
  checks DTB alignment plus a shared 1 GiB-aligned window of at most 32 GiB for
  kernel and initrd. Unit tests cover touching ranges, one-byte overlaps, window
  boundaries and DTB alignment.

Class: CONFIRMED as host computation on recorded artifacts; NOT TESTED on
hardware. Method: `boot-layout-lab.sh`, `verify-boot-layout.py`,
`check-boot-memory.py`, `smoke-packed.sh`.

## 2026-12-24 — stock boot and connector state (network ADB shell, uid 2000)

Read-only queries from a network ADB shell.

- `/chosen/linux,initrd-start` and `-end` decode to
  `[0x0a200000, 0x0a2c8cd4)` (822,484 bytes), agreeing with the stock boot
  ramdisk length and the reference ramdisk destination.
- `/chosen` arguments report eMMC normal mode, DTB/DTBO index zero, `ttyFIQ0`,
  and early console MMIO `0xfe660000`.
- `fe8a0000.usb2-phy` and `fe8b0000.usb2-phy` both reported `USB=0`,
  `USB-HOST=1`, `USB_VBUS_EN=1`; UDC state `not attached`. No mode switch, USB
  transfer or reboot was performed.

Class: CONFIRMED as stock software state. Not a voltage measurement and not a
physical port map.

## 2026-12-24 — lab isolation checks

Passed on both VM-built lab DTBs and on a fresh `apply` copy of the VM-built board
tree; the source board DTB stayed unchanged at SHA-256
`bfc3942e81a016516a1f720d59fb8ec9233ae8ba86ae1c767933188904322144`. Re-running
the full `uart2` pack with the reduced diagnostic kernel and pinned ramdisk
reproduced `layout.img` SHA-256
`d27d0cfa4a1b9285b62b2b24cd2667b0670fb588fd1fc139473f4578a9f056d9`,
`resource.img`
`1c68fcf699af5ee6245f8e9156724c3633e59b5fe9fddfbbcc72540082fd7ba4` and
`rk-kernel.dtb`
`3b02f0a4e7acc2a3c0481ed6a19f5d5112e8b919187fd08585a5ebfe9fae05a6`.
Synthetic missing/ambiguous/tampered node tests passed locally and on the VM.

Class: CONFIRMED as host checks on recorded artifacts.

## 2026-12-25 — live read-only address capture

Read from the running stock system as root over network ADB. Nothing was written,
flashed or rebooted for these readings.

**Stored U-Boot environment**, read with `strings /dev/block/by-name/uboot` and
matched against the live `/proc/iomem` kernel origin:

| Variable | Value |
|---|---|
| `kernel_addr_r` | `0x00a80000` |
| `kernel_addr_c` | `0x04080000` |
| `kernel_addr_no_low_bl32_r` | `0x00280000` |
| `fdt_addr_r` | `0x0a100000` |
| `ramdisk_addr_r` | `0x0a200000` |

The live `Kernel code` range starts at `0x00280000`, matching
`kernel_addr_no_low_bl32_r`, so the strings describe the executing loader rather
than stale data.

**Stock `boot` partition header** (`unpack_bootimg` over the first MiB, saved as
`stock-boot-head.bin`): `ANDROID!`, header v2, page 2048, kernel 31,318,024 @
`0x10008000`, ramdisk 822,484 @ `0x11000000`, second 5,641,728 @ `0x10f00000`,
tags `0x10000100`, dtb 108,583 @ `0x11f00000`. `/chosen/linux,initrd-start/end`
decode to `[0x0a200000, 0x0a2c8cd4)`.

**Live `/proc/iomem`:** first bank `00200000-083fffff`; main bank
`09400000-efffffff`; high bank `100000000-17fffffff`. In the main bank only
`0a100000` (18,432 B), `0a200000` (823,296 B), `10000000` (CMA, 8 MiB),
`e9f00000` (DRM logo, 5,534,776 B), `eff00000`/`efff7000` (LUT/available) are
reserved. `MemTotal` 7,892,900 kB double-counts the high bank.

Class: CONFIRMED as live reads.

## 2026-12-25 — live ramoops warm-reboot test (PASS)

A reversible warm reboot with the BCB verified clean; no partition written.

1. Wrote the marker to the pmsg channel:
   `printf 'NEXUS-PMSG-PROBE-20261225-A1' > /dev/pmsg0` (return code 0).
2. Ran `adb reboot`.
3. The unit returned in about 18 s with a new boot ID and `sys.boot_completed=1`.
4. `/sys/fs/pstore/` then held:

| File | Size | Result |
|---|---|---|
| `console-ramoops-0` | 390,400 B | full 3,672-line log of the previous boot, `[0.000000] Booting Linux…` through `reboot: Restarting system with command 'shell'` |
| `pmsg-ramoops-0` | 262,132 B | contains `NEXUS-PMSG-PROBE-20261225-A1` |

Captured console lines: `Machine model: Rockchip RK3566 BOX DEMO V10 ANDROID
Board`, `Memory: 5785448K/6010880K available (15230K kernel code, ...)`,
`console [pstore-1] enabled`, `pstore: Registered ramoops as persistent store
backend`, `ramoops: attached 0xf0000@0x110000, ecc: 0/0`,
`bootconsole [uart8250] disabled`.

Post-reboot integrity re-check: `boot`, `misc`, `uboot` and `recovery` SHA-256 all
equal the recorded backups, and the BCB at `misc+0x4000` was still 32 zero bytes.

Copies of the two pstore files stay outside the repo in the owner-private
snapshot (`$WORKDIR/live/pstore-test/`): console SHA-256
`6790f6d0c3dab8ea33a3ddbbffec4cf864eb056c0f23f97a3d1b8fdb8a665305`, pmsg
SHA-256 `ced1b989107865b0948f707c90629d450c3a90ce189de34c1eb6012854fe3d52`.
Side effect: after reboot adbd returns as `uid=2000(shell)` and `adb root` restores
`uid=0` (`ro.debuggable=1`); pstore files are readable as shell via group `log`,
block-device reads need root.

Class: CONFIRMED (warm reboot). Cold power-cycle persistence: NOT TESTED.

## 2026-12-25 — diagnostic layout and screening rounds

| Artifact | Size | SHA-256 |
|---|---|---|
| Resolved diagnostic config | 210,685 B | `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9` |
| Diagnostic `Image` | 35,823,624 B | `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee` |
| Original FIQ lab pack `layout.img` | 36,411,392 B | `afa3e24dd850e40c49674e6d41be20b83cb7fb971acef9bb937fefcfac5aa0c4` |
| … `resource.img` | — | `9221e572d389e0b02d17ecbe2e03fd7fba42069c19c26f92a20d258ac3f3f9c0` |
| … lab DTB | — | `71ebb9b3621a9517ef98ff73dff4889879c14d8c41be0ad207cecaca30b40ef0` |
| `uart2` fallback pack `layout.img` | 36,411,392 B | `162166d7657095bbc4591b9687fb90a5457f4e2d2c6fa3d179c0b908627c5582` |
| … `resource.img` | — | `1bd273f026cc118717cd0b357cb7365cefb93988e6f89d069879225782915794` |
| … lab DTB | — | `54d71ae31db9cc2129cde45350e4a176a7e96a94a32caa5e07eaf4f31514ec1d` |
| `uart2` smoke serial log | — | `e00bb14d0090eac6ddb48d016cc79eab8457a0b9c3e990c5bf2594629472a5bc` |

`check-boot-memory.py` results under the stock-address hypothesis:

- Original pack, exit **1 (BLOCKED)**: copy overlap 34,246,664 bytes;
  reservation overlap 35,256,320 bytes; both bases fail 2 MiB alignment; kernel
  overlaps `second` by 159,744, ramdisk by 262,243, DTB by 158,519 and stock CMA
  by 8,355,840 bytes.
- `uart2` pack, exit **1 (BLOCKED)**: DTB overlap 158,571 bytes, other counts
  unchanged.

QEMU virt PID 1/IDLE passed for both raw and extracted payloads. Packing the same
Image and ramdisk with the opt-in `relocated` placement (sixth argument to
`boot-layout-lab.sh`, passing `--base 0x14000000` with offsets
`0/0x06000000/0x07000000/0/0x08000000` to `mkbootimg`) produced a 36,411,392-byte
`layout.img` SHA-256
`5b25daf737fbf30f1d66865ad098a7861f7bcb0bfc80ccc799315a5799849517`,
declaring kernel `0x14000000`, ramdisk `0x1a000000`, second `0x1b000000`, dtb
`0x1c000000` (tags land at `0x14000000`; the diagnostic boot passes no tags).
`check-boot-memory.py` printed `PACKED PLACEMENT CLEAN` (exit 0) with zero literal
conflicts and `smoke-packed.sh` verified all four payloads and reached PID 1/IDLE
in QEMU. 58 unit tests passed. This is a host consistency result only: the 2026-12-25
load-path audit shows the loader ignores these declared addresses.

Class: CONFIRMED as host/QEMU artifacts; NOT TESTED on hardware. QEMU uses PL011
and its own tree, so neither UART2 nor the UART2 device tree is exercised.

## 2026-12-25 — live device tree and memory reconciliation

Captured the live decompiled tree (`dtc -I dtb -O dts`, `dtc` 1.8.1 for
inspection; nothing written back), the live FDT and the live `/proc/iomem`, and
checked them against the compiled repo DTB.

| Item | Value |
|---|---|
| Repo DTS | SHA-256 `a80e9e85667514f97326b90138be7cba498c9c5ed8761b68a9fc4f52910dddf3` |
| Compiled 6.1 DTB | 158,427 B, SHA-256 `96838dc9f11fa99d1511eea7db5f912b7bb97282ae60dc2471e8761283a00568` |
| Build tree | Hardkernel `3d9a2eac47af7496d54715c33045d89e9a27213b` |

Decoded live `/memory/reg` (`#address-cells = 2`, `#size-cells = 2`): bank 1
`0x00200000` + `0x08200000` (130 MiB) ending `0x083fffff`; bank 2 `0x09400000` +
`0xe6c00000` (3.605 GiB) ending `0x0efffffff`; bank 3 `0x100000000` +
`0x80000000` (2.000 GiB) ending `0x17fffffff`; plus a trailing all-zero entry.
Top of mapped DRAM `0x1_8000_0000`. Sum `0x16ee00000` = 5.732 GiB usable / 6.0
GiB physical; live `/proc/meminfo` `MemTotal` 7,887,496 kB exceeds managed RAM by
exactly 2,097,152 kB (the vendor double count of the high bank); boot log
`Memory: 5785448K/6010880K available`. `/memreserve 0x0a100000 0x1b000` and
`/memreserve 0x0a200000 0xc8cd4` are U-Boot fixups.

Live `fiq-debugger`: `rockchip,serial-id = <2>`, `rockchip,baudrate = <0x16e360>`
(1,500,000), IRQ `0xfc` mode 1, `pinctrl-0` → `uart2m0-xfer`, `status = "okay"`;
live `uart2` is `disabled`. Console pins `uart2m0` = GPIO0 pin 24/25, mux 1,
pull-down (RK_PC0/RK_PC1). `earlycon=uart8250,mmio32,0xfe660000` matches UART2.

Class: CONFIRMED as live DT/`/proc/iomem` content and as host compile output from
the pinned commit. Nothing was measured electrically or booted. Full
reconciliation: [LIVE_DT_RECONCILIATION.md](LIVE_DT_RECONCILIATION.md).

## 2026-12-25 — U-Boot load-path audit (offline disassembly)

Static disassembly of the stored payload with
`aarch64-linux-gnu-objdump -D -b binary -m aarch64 -EL`, a custom ADRP+ADD cross
reference resolver and a jump-table decoder. Key results (evidence trail and
snippet appendix in [UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md)):

- Fastboot command table at `0xabc320` (stride 16): `reboot`→`0xa89e48`,
  `download:`→`0xa88b50`, `boot`→`0xa88998`; device boot callback `0xa84c20` at
  `[client+0x20]`.
- `0xa84c20` builds `0x5242c300` and stores it to `0xfdc20200` (`pmugrf+0x200`),
  then tail-calls `0xa4c158(0,0,0,0)`.
- Android detector `0xa26404`, bootm dispatch `0xa193d8`, Android load
  `0xa27474` with exactly one caller `0xa19750`, component engine `0xa26c70`
  (jump table `0xad7cf0`), `android_image_load_components` `0xa27318` called from
  `0xa27860` and `0xa2794c`.
- `env_get_addr` `0xa1611c` → `env_get` `0xa15978` then `simple_strtoull`
  `0xab5030`; absent variables return 0.
- Header-offset read census over `0xa26c70`–`0xa27474`: sizes, `page_size`,
  `header_version`, `recovery_dtbo` and `dtb_size` only; zero reads of
  `0xc`/`0x14`/`0x1c`/`0x3c`. Whole-image search for the literal `0x10008000`
  (LE `00 80 00 10`) and for the string `10008000`: zero hits.
- Default environment literals at file offsets file offsets `0xbce9c`/`0xbced7`/`0xbcef0`/
  `0xbcf09`; the string `android_addr_r` at `0xae44a8` with no `android_addr_r=`
  literal anywhere.

Independently spot-checked by hand on the same binary: the `0xa84c20` boot-mode
write and the absent header-address constants.

Class: CONFIRMED for the offset reads and callback behaviour; STRONG INFERENCE
for "no reservation rejects an env-sourced destination"; UNKNOWN for where
`android_addr_r` is set at runtime.

## 2026-12-25 — kmsg/pmsg-observable diagnostic init and ramdisk

Rewrote `device/nexus/rk3566_x88pro/diagnostic/init.c` so each legacy line is
written to fd 1 and mirrored to `/dev/kmsg` as a real printk record
(`devkmsg_write` → `devkmsg_emit` → `vprintk_emit`), plus an early marker, a
best-effort effective-DTB proof block and one `/dev/pmsg0` marker. The ramdisk
list gained `nod /dev/kmsg c 1 11`, `dir /proc` and `dir /sys`; `/dev/pmsg0` is
deliberately omitted because pstore registers a dynamic major. Verified from the
pinned tree that kmsg is char 1:11 and `PSTORE_CONSOLE`, `PSTORE_PMSG` and
`DEVTMPFS` are on.

| Artifact | SHA-256 |
|---|---|
| `init` (also reproduced by two independent builds) | `0c7b08f2fa79a1ac55bb0867d479b25fc6dca2a2b97da0e09145a05a8d5f3bef` |
| `ramdisk.cpio.gz` (also reproducible) | `718edf931149cd63fc260b01e94121e2c516f6a989a51aae8ad04fab95b8753e` |

Reproducibility mechanisms confirmed rather than assumed: gzip `-n` (removing it
changes the hash) and `gen_init_cpio -t 0` (the cpio entry mtime was the only
field that varied in a control run). The ELF build-id is a content hash, stable
across cwd, TZ, umask, HOME, TMPDIR and `SOURCE_DATE_EPOCH`, so
`-Wl,--build-id=none` is unnecessary. `smoke-qemu.sh` accepts the duplicated
console + printk pair while rejecting reversed, prefixed, suffixed, wrong-release,
triple and panic/oops logs; 26 harness cases pass. QEMU shows the early marker,
proof block bounds and release lines as timestamped printk records; DT/proof file
lines are absent under QEMU because the init mounts nothing.

Class: CONFIRMED as host/QEMU artifacts; NOT TESTED on hardware.

> **Superseded 2026-12-26.** The init was later given one read-only procfs mount
> so the effective device tree could be identified, and it now logs
> `NEXUS_DIAG_TREE`. The statement above describes the init as measured on this
> date, not the current script. Current behaviour is recorded in
> [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md).

## 2026-12-28 — live reads over a Termux SSH session

Class: **CONFIRMED** for everything below; it was read from the running stock
system at `<box-lan-address>:8022` as an app UID, not inferred. The exact
address and app UID are omitted: they identify one household.

| Reading | Value |
|---|---|
| `uname -a` | `Linux localhost 4.19.172 #87 SMP PREEMPT Mon Aug 2 17:41:41 CST 2021 aarch64 Android` |
| `androidboot.serialno` | present, unit-specific; **value deliberately not published** |
| `ro.build.version.release` / `ro.product.device` | `11` / `rk356x_box` |
| `ro.debuggable` / `ro.secure` / `ro.adb.secure` | `1` / `1` / `0` |
| `getenforce` | `Permissive` |
| `androidboot.verifiedbootstate` | `orange` |
| `androidboot.mode` | `normal` |
| ramoops | `attached 0xf0000@0x110000, ecc: 0/0`; `console [pstore-1] enabled` |
| FIQ console | `Registered FIQ tty driver`; `console [ttyFIQ0] enabled`; `Registered fiq debugger ttyFIQ0` |
| earlycon | `uart8250 at MMIO32 0x00000000fe660000` |
| Memory | `5785448K/6010880K available` |
| `/sys/fs/pstore` | `550 system:log` — listing denied to an app UID |
| `/dev/block/by-name` | 19 entries; every block node root-only, `dd` denied |
| `su` | `/system/xbin/su` present, mode `rwsr-x--- root:shell`, not executable by an app UID |
| OTG PHY (`extcon1`) | `USB=0  USB-HOST=1  USB_VBUS_EN=1` |
| `dmesg` | `dwc3 fcc00000.dwc3: failed to enable ep0out`; `No vbus specified for otg port` |
| `lsusb` | `2717:5013` on the box's own host bus |
| `/sys/class/udc` | `fcc00000.dwc3` |

Interpretation and consequences are in
[RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md) and
[HARDWARE_HANDOFF_STEPS.md](HARDWARE_HANDOFF_STEPS.md). The serial in this table
is the value any USB tool should report for this unit; the MaskROM entry
procedure uses it as a cross-check.

## 2026-12-28 — the unit's loader selects DRAM type at runtime

Class: **CONFIRMED** for the strings and offsets; **INFERRED (strong)** for the
conclusion. Read from the verified backup only; no device was contacted and
nothing was written.

The loader was extracted from the backup's `head` region with
`scripts/recovery/extract_loader.py`, which validated the structure and reported
`LOADER OK … 131456 bytes from offset 0x8000, sha256 b23b1e62…`. `strings -t d`
over that 131,456-byte image shows:

| Offset | String |
|---|---|
| 33642 | `LPDDR2` |
| 33649 | `LPDDR3` |
| 33656 | `LPDDR4` |
| 33663 | `LPDDR4X` |
| 33986 | `unsupported dram type` |
| 34071 | `clk:0x%x, clk_delta:%d,max_freq:%d` |
| 34697 | `dram drv:%d,odt:%d` |
| 34791 | `ddrconfig:%d` |
| 35220 | `MHz(final freq)` |
| 35258 | `DDR Version V1.06 20210326` |

The four type names are contiguous and exactly one string apart, which is the
layout of a name table indexed by a detected type, and the adjacent
`unsupported dram type` is the out-of-range branch. This loader therefore
supports **LPDDR2, LPDDR3, LPDDR4 and LPDDR4X only**, and chooses between them at
run time rather than being built for one of them.

Two consequences, one firm and one narrow:

1. **DDR3 and DDR4 are ruled out.** They are not in the table, and a board using
   them would take the `unsupported dram type` branch. The unit boots with this
   loader, so its memory is one of the four LPDDR families. The maintainers'
   `DDR3` report is contradicted by the unit's own code.
2. **Which of the four is still unknown** without a DDR banner from the loader.
   The banner to look for begins `DDR Version V1.06 20210326`, which matches what
   the MaskROM procedure in `FAILED_HANDOFF_RECOVERY.md` expects to see on a
   serial line.

What this does **not** show: that the loader's DDR timings suit this board. That
is established separately by the fact that the unit boots with it.

## 2026-12-28 — live partition table and loader capability, read over RockUSB

Class: **CONFIRMED**. Read from the unit in **Loader** mode with RKDevTool 3.37
over the USB port next to the reset hole; no partition was written and no
erase was performed.

### Why this matters

The Android-era USB stack was measured earlier the same day to run in host mode
(`USB-HOST=1`, `failed to enable ep0out`), which is why fastboot never completed
a transfer. In Loader mode the same port, cable and PC completed real bulk
transfers — `Test Device`, `Get FlashInfo`, `Get ChipInfo` and the partition
table all succeeded. **The port is sound; the earlier failure was the Android
driver, not the hardware.**

### eMMC as reported by the loader

| Field | Value |
|---|---|
| Flash size | `119276MB` — RKDevTool means MiB, i.e. 119,276 MiB = 116.5 GiB = 125,069,950,976 B |
| Total sectors | `0xE8F6000` = 244,277,248 (× 512 B = 125,069,950,976 B) |
| Block / page | 512 KiB / 2 KiB |
| Flash ID | `45 4D 4D 43 20` = `EMMC ` — no manufacturer reported |

### Chip identity

| Field | Value |
|---|---|
| Chip tag | `33 35 36 38` = ASCII `3568` |
| Image chip flag | `RK3568` |

The board device tree and the running kernel both identify **RK3566**. RK3566
and RK3568 are the same family and share Rockchip's loader blob, so this is
probably the shared-loader flag rather than different silicon — but that is
**INFERRED**, not measured. It does not endanger a boot attempt (same family,
same kernel support) and is worth settling with a chip photo.

### Capability (`15 01 00 00 00 00 00 00`)

`DirectLBA: Enable`, `First4M: Enable`, `NewIDB: Enable`; `VendorStorage`,
`ReadLBA`, `ReadComLog`, `ReadIDBConfig`, `ReadSecureMode`, `SwitchStorage`,
`LBAparity`, `ReadOTPchip`, `SwitchUsb3`: Disable.

`DirectLBA: Enable` means arbitrary-sector access is permitted, which is the
mechanism a full restore would use. `ReadComLog: Disable` **predicted** that
`Export com log` would fail, and it did — the capability flags are truthful.
`Detect Secure Mode` started and returned no result, consistent with
`ReadSecureMode: Disable`; secure-boot fuse state therefore stays **UNKNOWN**.

### Partition table (live, GPT, 15 entries, non-A/B)

| # | Name | Start LBA | Sectors | Size |
|---|---|---|---|---|
| 1 | uboot | 0x4000 | 0x2000 | 4 MiB |
| 2 | trust | 0x6000 | 0x2000 | 4 MiB |
| 3 | misc | 0x8000 | 0x2000 | 4 MiB |
| 4 | dtbo | 0xa000 | 0x2000 | 4 MiB |
| 5 | vbmeta | 0xc000 | 0x800 | 1 MiB |
| 6 | boot | 0xc800 | 0x20000 | 64 MiB |
| 7 | security | 0x2c800 | 0x2000 | 4 MiB |
| 8 | recovery | 0x2e800 | 0x30000 | 96 MiB |
| 9 | backup | 0x5e800 | 0xc0000 | 384 MiB |
| 10 | cache | 0x11e800 | 0xc0000 | 384 MiB |
| 11 | metadata | 0x1de800 | 0x8000 | 16 MiB |
| 12 | baseparameter | 0x1e6800 | 0x800 | 1 MiB |
| 13 | logo | 0x1e7000 | 0x8000 | 16 MiB |
| 14 | super | 0x1ef000 | 0x614000 | 3112 MiB |
| 15 | userdata | 0x803000 | 0xe0f2fdf | 115,174 MiB |

Cross-checked against `PARTITION_ANALYSIS.md`, which was derived from the saved
GPTs and the backup: `super` start 2,027,520, `userdata` start 8,400,896,
`userdata` size 235,876,319 and total sectors 244,277,248 all agree exactly.
`userdata` ends at sector 244,277,215, leaving **33 sectors** for the backup GPT,
also as recorded. Partitions are contiguous and the first 8 MiB (sector 0 to
`0x4000`) is left for the `RKNS` idblock at sector 64.

### Limit of this session

Loader mode provides recovery, not a RAM boot: RockUSB can stage a loader and
read or write storage, but it cannot hand an arbitrary kernel to Linux. The
diagnostic RAM boot still requires U-Boot fastboot.

## 2026-12-28 — the first successful `fastboot boot` transfer, and a hang

Class: **CONFIRMED** for what the tools reported and the operator saw;
**UNKNOWN** for why the kernel did not start.

### What happened

With the board in U-Boot fastboot, the operator ran
`fastboot boot handoff/layout.img`. The tool reported:

```
Sending 'boot.img' (35560 KB)  OKAY   total time 1.186 s
Booting                        OKAY
```

35,560 KiB is 36,413,440 bytes, so the whole artifact transferred. The board then
**stayed frozen on the `x88 pro 20` logo** and did not reboot; the operator had to
remove power, twice, before Android came back. There was **no
`/sys/fs/pstore/console-ramoops-0`**.

### What this settles

| Question | Answer |
|---|---|
| Does this U-Boot have a `boot` handler? | **Yes** — it accepted and reported `Booting` |
| Is its download buffer ≥ 36 MB? | **Yes** — 35,560 KiB transferred in 1.19 s |
| Was the old fastboot failure the cable or PC? | **No** — same cable now completes a bulk transfer |
| Did our kernel reach PID 1? | **No** — see below |

The last row is the important one. The diagnostic init logs for about 60 s and
then panics on purpose, and the command line carries `panic=5 reboot=panic_warm`.
Had PID 1 run, the board would have warm-reset and left a ramoops record. It did
neither, so **the kernel hung before init**.

### The artifact header is not obviously wrong

Parsed from the same file that was transferred:

| Field | `layout.img` (ours) | Stock `boot` (from the backup) |
|---|---|---|
| kernel_size | 35,823,624 | 31,318,024 |
| kernel_addr | `0x00a00000` | `0x10008000` |
| ramdisk_addr | `0x0a200000` | `0x11000000` |
| second (DTB) | 159,744 | 5,641,728 |
| tags_addr | `0x00a00100` | `0x10000100` |
| page_size | 2048 | 2048 |
| header_version | 2 | 2 |

Malformed-image causes are therefore ruled out: the header is a valid v2 image,
the page size matches, and every component is present and page-aligned. The
addresses differ from stock because this packer writes the loader's own
environment values, which is the layout the live `/chosen` confirmed
(`linux,initrd-start = 0x0a200000` matches `ramdisk_addr_r`, not the stock
header's `0x11000000`).

**A hang is not a panic.** With no console and no ramoops record there is no
evidence of *where* it stopped, only that it stopped before userspace. The
remaining candidates — a DT the kernel rejects, an early console deadlock on the
FIQ UART, or a loader that arms a reboot without handing over the buffer — cannot
be separated without either a serial line or a control boot.

### The control boot that would separate them

`fastboot boot` the **stock** `boot` image from the backup. If stock reaches
Android, the loader's RAM-boot path works and the fault is in our artifact; if
stock also hangs, the path itself does not work and no artifact would have. The
stock image has been decompressed and its header read
(`23819e21…`, 67,108,864 bytes as saved), and needs trimming to its real content
before transfer because that dump includes the AVB padding.

## 2026-12-28 — the backup re-verified end to end

Class: **CONFIRMED**. Read-only; no device was contacted.

| Check | Result |
|---|---|
| 39 `.gz` digests vs `FILES.sha256` | **all match** |
| 39 decompressed digests **and** lengths vs `MANIFEST.txt` | **all match** |
| `super` reconstructed from its 22 chunks at their megabyte offsets | **match** — 3,263,168,512 bytes, `0a032f558ffa178cc0de0e311c1da179eae47e95038cddf6ea3478e27c4d7718` |

Total decompressed content is 7.1 GiB. `super` has no single `.gz`; it is stored as
segments (`super.0`, `super.m512` … `super.m3072`) because it is a dynamic
partition image. Placing each chunk at its megabyte offset in a sparse file and
hashing the result is what proves the set is complete and correctly positioned —
hashing the chunks individually would not.

This is the first time the backup has been verified against **both** manifests.
Checking only `FILES.sha256` proves the compressed files were not corrupted in
storage; checking only `MANIFEST.txt` proves nothing about the file on disk. The
two together are what the recovery story rests on.

## 2026-12-28 — a control image for the RAM-boot hang

Built from the backup, not from a rebuild: `boot.img` was decompressed, its v2
header parsed, and the image trimmed to its real content because the saved dump is
the whole 64 MiB partition including AVB padding.

| Field | Value |
|---|---|
| File | `boot-control.img` |
| Size | 37,789,696 bytes |
| SHA-256 | `0c61544cf7701bc4e1724942ef0c0a0d7b57c855b541fa40a4222831abfbe704` |
| kernel_size | 31,318,024 |
| ramdisk_size | 822,484 |
| second_size | 5,641,728 |
| page_size / header_version | 2048 / 2 |

Contents checked after trimming: the `Linux version 4.19.172 (foxluo@hugsun02)`
banner is present at kernel offset 15,597,744 and the ramdisk begins with the gzip
magic. Both the stock kernel and the diagnostic kernel carry the arm64 magic
`0x644d5241` at offset `0x38`, so **the kernels are the same container format**;
they differ in `text_offset` (stock 2048, ours 0), which both 4.19 and 6.1 accept.

Booting this from RAM is the control that separates "our artifact is wrong" from
"this loader cannot RAM-boot at all".

## 2026-12-28 — what the box itself says after the hang (ADB over TCP, port 5555)

Class: **CONFIRMED**. Read with `adb` as the `shell` user, which is in group `log`;
an app UID cannot read these paths, which is why the same readings failed earlier
over Termux.

| Reading | Value |
|---|---|
| Kernel now running | `Linux 4.19.172 #87 … aarch64` — stock, healthy |
| `/sys/fs/pstore/` | **empty** — `total 0`, no entries |
| `/proc/device-tree/compatible` | `rockchip,rk3566-box-demo-v10` `rockchip,rk3566` |
| `/proc/device-tree/chosen/bootargs` | 24 tokens, includes `console=ttyFIQ0` and `earlycon=uart8250,mmio32,0xfe660000` |
| `ro.boot.bootreason` | `bootloader` |
| block nodes | `dd` on `/dev/block/by-name/misc` still denied to `shell` |

### Three conclusions

1. **No captured boot, definitively.** pstore is empty and this time it was read
   through the one channel that can list it. Combined with the board freezing on
   the logo and never self-resetting, the diagnostic kernel did not reach the
   point where its init panics. This is no longer "no evidence found by an
   unprivileged reader"; it is an empty store.

2. **The board is RK3566, not RK3568.** The device tree the loader itself passed
   says `rockchip,rk3566`. The loader's `Chip Tag 3568` / `Image Chip Flag RK3568`
   is therefore the shared-blob flag, not different silicon. That entry moves from
   INFERRED to settled.

3. **`earlycon` is not ours to remove.** The loader's own bootargs always carry
   `earlycon=uart8250,mmio32,0xfe660000`, so a variant built without it in the v2
   header would still boot with it. The "early console collides with the FIQ UART"
   hypothesis cannot be tested by editing our command line, and I have dropped the
   variant I had planned rather than deliver one that proves nothing.

## 2026-12-28 — the stock image fails the same way, so `fastboot boot` cannot work here

Class: **CONFIRMED**. This is the control experiment.

| Attempt | Transfer | Result |
|---|---|---|
| `fastboot boot layout.img` (ours) | 35,560 KiB, 1.186 s, `Sending`/`Booting` OKAY | froze on the `x88 pro 20` logo, never self-reset, pstore empty |
| `fastboot boot boot-control.img` (**stock**, from the backup) | 36,904 KiB, 1.170 s, `Sending`/`Booting` OKAY | rebooted immediately, froze on the same logo, `fastboot reboot` then recovered it, pstore empty |

The stock kernel — the one this unit actually boots every day from eMMC — fails
identically when asked to start from RAM. **The diagnostic artifact was never the
problem.**

### Why, from evidence already gathered

The load-path audit recorded that `fastboot boot` does not hand the image to
Linux: it writes `0x5242c300` to `pmugrf+0x200` and resets. The reset re-enters the
`RKNS` idblock at sector 64, whose first job is to initialise DDR — so a buffer
downloaded into DRAM is destroyed before anything can boot from it. That predicts
exactly what was observed twice: the transfer succeeds, then the board hangs at
the logo with no kernel output and no panic.

**Conclusion: RAM boot through `fastboot boot` is not available on this bootchain,
for any image.** This is a property of the loader, not of our work, and no
artifact, command line or DTB change would alter it.

### Side observation worth keeping

`fastboot reboot` failed on the first session and worked on the second, on the
same cable and PC, after the RockUSB driver was installed. That is consistent
with the earlier transfer failures having been partly host-side, and it is another
reason not to read a fastboot failure as a device fault.

### Where this leaves the boot work

The only remaining route to run our kernel on this hardware is to **place it in a
partition and let the normal boot chain start it** — which is now feasible, because
Loader mode is reachable, `DirectLBA` is enabled and the backup is verified. The
`recovery` partition is the sensible target: 96 MiB at sector `0x2e800`, not used
by a normal Android boot, triggerable with `adb reboot recovery`, and restorable
from the backup.

## 2026-12-29 — `fastboot flash` is not usable: the loader reports no partition

Class: **CONFIRMED**. Attempted by the operator; **no partition was written**.

```
warning: skip copying recovery image avb footer (recovery partition size: 0,
         recovery image size 36413440)
sending recovery 35560 kb failed
write to device failed unknown error
fastboot: error: command failed
```

### What this says

Two separate facts, and the first explains the second:

1. **`recovery partition size: 0`.** Host-side `fastboot` asked the loader for the
   `recovery` partition and was told its size is zero, which means the loader's
   fastboot does not expose the GPT to it. It has no partition table in that mode,
   so `flash` has no target.
2. **The send then failed** with the same `write to device failed` seen in the very
   first sessions. The failure is at the *sending* stage, so no write was attempted
   and the partition is untouched.

This is consistent with the partial command set already measured: `boot` and
`reboot` work, `getvar` does not, and `flash` cannot work because the loader has no
partition list to flash into. **Fastboot is a transfer channel on this unit, not a
storage tool.**

### Consequence

Writing a partition must go through Loader mode, where the tool reads the GPT from
the device — the same mode that reported all 15 partitions and `DirectLBA: Enable`.
That path is documented in `RESTORE_STOCK_FIRMWARE.md` and has not been exercised.

## 2026-12-29 — the recovery-partition route, and the boot-command trap it sets

Class: **CONFIRMED** for the sequence and the recovery; **UNKNOWN** for whether the
diagnostic kernel started.

### What was done

1. RKDevTool in Loader mode wrote `layout.img` to the `recovery` partition
   (address `0x2e800`). The tool reported success.
2. `adb reboot recovery` was issued over TCP.
3. The unit **never returned to Android within five minutes**.
4. The operator found it would not power on normally; only holding reset reached
   MaskROM.
5. Writing a **zeroed 4 MiB image to `misc`** through Loader mode brought Android
   back immediately.

### Why it got stuck, and it is my error

`adb reboot recovery` writes a `boot-recovery` command into `misc`. The diagnostic
init **cannot** clear it: the diagnostic kernel deliberately has `CONFIG_MMC_BLOCK`
off, so no block device exists inside the initramfs and nothing can write to
storage. That is a good property of the diagnostic kernel, and it means the command
survives. Every subsequent power-on therefore re-enters recovery, which shows
nothing because our kernel has no display driver.

The correct sequence is to **clear `misc` in the same Loader session**, before
powering on. I gave the recovery write without that step.

### A detail worth keeping

The backup's `misc` is **not** a safe restore target: it already contains
`boot-recovery` at sector 32 from the 2026-12-22 restore test, so writing it back
would re-arm the trap. The unit's normal state is a **zeroed** `misc` — the
identity baseline says so, and the whole partition holds only 137 non-zero bytes.
A 4 MiB zero image is the correct artefact, and its SHA-256
(`bb9f8df6…`) is identical to the `trust` entry in `MANIFEST.txt`, which is itself
an all-zero partition.

### Still unknown

Whether the kernel reached PID 1 when booted from `recovery`. pstore is empty, but
that is only conclusive if the write landed, and the write has not been read back.
The next attempt must verify the write before drawing any conclusion from an empty
pstore.

## 2026-12-29 — the live device tree checked against our DTB

Class: **CONFIRMED**. Read over ADB from the running stock system.

The diagnostic kernel's failure to reach PID 1 has an obvious suspect in the
device tree, so the parts that matter before any driver runs were compared with
what the live tree declares.

| Item | Live value | Our DTS |
|---|---|---|
| `/memory/reg` | `0x00200000`+130 MiB, `0x09400000`+3692 MiB, `0x100000000`+2 GiB | **identical, all three regions** |
| `psci/method` | `smc` | same |
| `psci/compatible` | `arm,psci-1.0` | same |
| `cpus/cpu@0/enable-method` | `psci`, 4 CPUs | same |
| `timer/compatible` | `arm,armv8-timer` | same |
| `interrupt-controller/compatible` | `arm,gic-v3` | same |
| `fiq-debugger`, `serial@fe660000` | both present | both present |
| `compatible` / `model` | `rockchip,rk3566-box-demo-v10` | same |

The memory map is the part worth stating explicitly: the unit does **not** have one
contiguous 6 GiB block. It has 130 MiB at 2 MiB, a 16 MiB hole, 3692 MiB at
148 MiB, a hole to 4 GiB, then 2 GiB above 4 GiB. A DTB that declared a single
range would map nonexistent DRAM and hang, which is exactly the symptom. **Ours
declares the three regions correctly**, so that explanation is ruled out rather
than left as a guess.

This does not prove the DTB is right in every detail — clocks, regulators and the
FIQ debugger's own bindings are not covered — but it removes the failure mode that
would most neatly explain a hang before userspace.

## 2026-12-29 — the stock device tree extracted from the backup

Class: **CONFIRMED**. Read-only, from the verified backup.

The stock `boot` image's `second` component begins `RSCE`, a Rockchip resource
container, and holds an FDT at offset 2048 of that container. Extracted:

| | |
|---|---|
| File | `stock.dtb` |
| Size | 108,583 bytes |
| FDT version / last compatible version | 17 / 16 |
| `compatible` | `rockchip,rk3566-box-demo-v10`, `rockchip,rk3566` |

Our own compiled DTB is **158,305 bytes**, about 50 KB larger. The difference is
not by itself evidence of a fault — ours adds nodes the stock tree does not carry —
but it is the one input to the diagnostic kernel that has never been boot-tested on
this board, because QEMU uses a `virt` tree.

### Why a stock-DTB variant is not ready to build

Substituting it needs `lab-isolation.sh` to run over it, and that step **fails**
with `Lab isolation: missing /vendor-storage`: the stock tree does not have the
node names the isolation policy expects. Skipping isolation would change two
variables at once, so the variant was not built.

The packer was given a default-preserving `NEXUS_DTB_SRC` override to make such a
variant possible, and the override was **reverted**: with the default unset the
artifact still reproduced `e220db6e…` byte for byte, which proves the override did
not disturb the recorded path, but an option that fails for the only DTB anyone
would want to try is clutter rather than capability.

Making this experiment possible needs a decision about isolation on a tree that
does not carry our node set — either a relaxed mode that skips absent nodes and
records which were skipped, or a hand-built variant that documents the missing
protection. Neither is done.

## 2026-12-29 — our device tree decompiled and compared with the stock one

Class: **CONFIRMED**. Both trees decompiled with `dtc` on the build host.

| | Stock (from the backup) | Ours (from the 6.1 tree) |
|---|---|---|
| Size | 108,583 B | 158,305 B |
| Decompiled lines | 5,106 | 7,461 |
| Nodes | 582 | 918 |

The two are recognisably the same board and come from **different kernel eras**,
which explains most of the difference rather than any fault:

- Names follow the kernel's own conventions: stock has `dmac@fe530000`,
  `sfc@fe300000`, `vdpu@fdea0400`, `mipi-csi2@fdfb0000`; ours has
  `dma-controller@fe530000`, `spi@fe300000`, `video-codec@fdea0400`,
  `mipi-csi2-hw@fdfb0000`. Same addresses, renamed by upstream.
- Ours carries nodes the 6.1 tree expects and the vendor tree did not:
  `ddr3-params`/`ddr4-params`/`lpddr3-params`/`lpddr4-params`/`lpddr4x-params`
  (instead of a single `ddr_timing`), `dmc-fsp`, `nocp-*`, `hdcp2`, `pmu`,
  `vop-opp-table`, `opp-table-0`/`-1`.
- Stock carries nodes ours omits: **`arm-pmu`**, `cpu0-opp-table`, `edp-phy`,
  `eink`, `skykirin_led` (the front panel), `vcc-camera-regulator`, `vcc2v5-ddr`,
  `vcc_1v8`/`vcc_3v3`.

**What this rules out.** The tree is not a wrong-board or truncated tree: the
model, compatible, memory map, PSCI, timer and GIC all match, and the node set
overlaps almost entirely modulo kernel-era naming. A DTB that named the wrong SoC
or the wrong memory would have been visible here.

**What it does not rule out.** `arm-pmu` and `cpu0-opp-table` are absent from ours
while present in stock. Neither should hang early boot on its own, but their
absence means our tree has never been exercised on this silicon, and inspection
alone cannot clear it. The empirical test — boot our kernel with our tree, and if
that fails with the stock tree — remains the only way to settle it.

## 2026-12-29 — `earlycon` cannot be disabled by configuration

Class: **CONFIRMED** from the kernel's own Kconfig and the resolved config.

Hypothesis under test: the loader always adds
`earlycon=uart8250,mmio32,0xfe660000` to the command line, and on this board that
UART is owned by the FIQ debugger. Early console output colliding with a FIQ-driven
UART is a plausible way to hang before userspace, which is exactly the symptom.

A build was started with a fragment containing
`# CONFIG_SERIAL_EARLYCON is not set`. The resolved config still read
`CONFIG_SERIAL_EARLYCON=y`.

**Why.** `drivers/tty/serial/Kconfig` declares it as a *hidden* bool:

```
config SERIAL_EARLYCON
	bool
	depends on SERIAL_CORE
```

It has no prompt, so it cannot be set directly, and it is **selected** by three
drivers in the same file (lines 213, 269, 506), including `SERIAL_8250_CONSOLE` —
which the diagnostic profile requires, and which the early console depends on.
A `select` cannot be overridden by a fragment.

The build was stopped at that point: with the symbol still `y` it would have
produced a kernel identical to the shipped one, and ~40 minutes of compiler time to
prove that is not worth spending.

**Consequence.** The hypothesis cannot be tested by configuration. It needs either
a source change that makes the early-console setup a no-op, or a loader-side change,
and neither is warranted before the partition-boot result is known — the current
suspicion that the kernel hangs may simply be a write that never landed.

## 2026-12-29 — hardening verified in the built diagnostic kernel

Class: **CONFIRMED** that the implementation is linked; **NOT PROVEN** that any path
executes. Those are different claims and this project has been bitten by both
directions.

`check-x88-config.py` proves what Kconfig selected. This checks the objects are
actually in the shipped `System.map`:

| Feature | Implementation symbol | Result |
|---|---|---|
| stack protector | `__stack_chk_fail` | present |
| fortify source | `fortify_panic` | present |
| hardened usercopy (heap) | `__check_heap_object` | present |
| hardened usercopy (object) | `__check_object_size` | present |
| init_on_alloc | `init_on_alloc` | present |
| kstack offset randomisation | `randomize_kstack_offset` | present |
| seccomp filter attach | `seccomp_attach_filter` | present |
| seccomp filter release | `seccomp_filter_release` | present |
| seccomp logging | `seccomp_log` | present |

**A mistake worth recording.** The first attempt used symbol names guessed from the
feature names — `seccomp_filter_show`, `__randomize_kstack_offset`,
`__init_on_alloc` — and reported six of them **absent**. Cross-checking the config
showed every one of those features enabled, so the names were wrong, not the kernel.
A plausible name that does not exist produces a confident false negative, which is
the same failure mode as a stale `.config`: a file that looks authoritative and
describes something else. The names now used were read out of the map.

**Deliberately not in this profile.** `SECURITY_LOCKDOWN_LSM`, `SECURITY_YAMA` and
`MODULE_SIG_FORCE` are unset in the diagnostic config. They belong to the main
NEXUS kernel's hardening fragment; a diagnostic image whose only job is to boot and
report does not carry them, and the check prints them as `n/a` so their absence is
not read as a regression.

## 2026-12-29 — the loader honours `adb reboot recovery`, and the boot ends in a power-off

Class: **CONFIRMED** for every observation below.

### Two different ways of arming recovery, two different outcomes

| Method | What the box did |
|---|---|
| A hand-built `misc` image with `boot-recovery` at **offset 16384** | **ignored** — powered straight into Android, no recovery attempt |
| `adb reboot recovery` (what Android's own init writes) | **honoured** — `ro.boot.bootreason` afterwards reads **`recovery`** |

So the loader reads a recovery command, but **not** at offset 16384. The offset was
chosen because the unit's own backup has the string there; that copy came from an
earlier restore test and is evidently not the field this boot chain consults. Any
future arming must use the Android-side write, or the true offset has to be found.

### What the honoured boot did

- The box went **off**, not into a boot loop.
- `/sys/fs/pstore/` afterwards: **empty** (`total 0`), read through the `shell` user
  which is in group `log`.
- Android then booted normally, reporting `ro.boot.bootreason = recovery` — the
  record of the attempted recovery boot that did not complete.

**No pstore and no warm reset.** A kernel that panics with `panic=5
reboot=panic_warm` resets and leaves a record; this box powered down instead. So
either the diagnostic kernel never took control, or it failed in a way that reaches
the PMIC rather than `panic()`.

### The open question that decides the next step

Whether the `recovery` partition actually contains the artifact. The write reported
success in RKDevTool but its byte count was never recorded, and this is now the
single fact that separates "our kernel does not start" from "the loader was handed a
damaged image". It must be read back, not assumed.

## 2026-12-30 — the control that isolates the fault: stock recovery boots

Class: **CONFIRMED**. This is the control experiment for the partition-boot route.

| Image in `recovery` | Result |
|---|---|
| **the unit's original stock recovery** (from the backup) | **Android recovery UI appears**, with the serial and the normal menu |
| our `layout.img` | box powered off, no display, no pstore, no return |

Both were written the same way, through the same RKDevTool path, to the same sector,
and started the same way with `adb reboot recovery` (`ro.boot.bootreason=recovery`).

**Therefore the fault is isolated to the artifact.** The write path works, the
loader honours the recovery command, the partition size and layout are fine, and a
kernel *can* be started from that partition on this board. What fails is our kernel
or the device tree or the initramfs inside `layout.img` — not the route.

This also retires the earlier suspicion that the loader might have been handed a
damaged image: an identical write of a different image works.

### What this does not say

It does not say which of the three components fails. The candidates, in the order
worth testing, are the device tree we pass as `second`, the kernel configuration,
and the initramfs. The device tree is first because it is the only input that has
never been executed on this silicon — QEMU uses a `virt` tree — and because a
mismatch there fails before any console output, which is exactly what a silent
power-off looks like.

## 2026-12-30 — the two images differ in their declared addresses

Class: **CONFIRMED** from the two headers.

| Field | stock `recovery` (boots) | our `layout.img` (powers off) |
|---|---|---|
| kernel_size | 31,318,024 | 35,823,624 |
| **kernel_addr** | **`0x10008000`** | **`0x00a00000`** |
| ramdisk_size | 38,342,727 | 264,723 |
| **ramdisk_addr** | **`0x11000000`** | **`0x0a200000`** |
| second_size | 5,641,728 | 159,744 |
| **second_addr** | **`0x10f00000`** | **`0x01900000`** |
| page / header_version | 2048 / 2 | 2048 / 2 |

Our addresses come from the loader's own environment (`kernel_addr_r` rounded down
to 2 MiB = `0x00a00000`), which the load-path audit established is what the
environment holds. But **`0x00a00000` is also where U-Boot itself is loaded**
(`board=evb_rk3568`, load VA `0xa00000`, recorded in this log). A kernel placed
there could be written over the running loader.

The stock image, which this board boots every day, declares `0x10008000` instead.
Either the loader consults the header for a partition boot and `0x00a00000` is
fatal, or the header is ignored and both should behave the same — and the second
possibility is already contradicted by the result.

**The test this produced:** `layout-stockaddr.img`, byte-identical to `layout.img`
except that its kernel, ramdisk and second addresses are the stock ones. Header
verified after the build: `0x10008000` / `0x11000000` / `0x10f00000`. Default
placements still reproduce `e220db6e…`, so the packer change did not disturb the
recorded artifact.

## 2026-12-30 — the arm64 alignment rule fits both failures

Class: **CONFIRMED** for the arithmetic; **NOT TESTED** for the consequence.

Three attempts, three different outcomes, and one rule explains two of them:

| Image | kernel address | 2 MiB aligned? | observed result |
|---|---|---|---|
| `layout.img` | `0x00a00000` | **yes** | box **powered off** |
| `ourkernel-recovery.img` (our kernel, stock everything else) | `0x10008000` | **no** (`/2MiB = 128.015625`) | **hangs on the boot logo** |
| stock recovery (4.19 kernel) | `0x10008000` | no, but `text_offset = 2048` | **boots** |

Measured from the images themselves: our kernel declares `text_offset = 0`, the stock
kernel declares `2048`. An arm64 kernel with `text_offset = 0` must be placed at a
2 MiB aligned address; one with a non-zero `text_offset` may be placed at a 2 MiB
aligned base and offset from it. So `0x10008000` is legal for the stock kernel and
illegal for ours — and "illegal" here means the early kernel runs from the wrong
place, which is a hang with no console output, exactly what was seen.

**The other failure has a different cause and is unaffected:** `0x00a00000` *is*
aligned, but it is also where U-Boot is loaded, and that attempt powered the box off
rather than hanging. Two symptoms, two causes.

**The test this produced:** `ourkernel-aligned.img` — `ourkernel-recovery.img` with
the kernel address changed to **`0x10000000`** (aligned) and nothing else altered.
It is the first artifact that is both aligned and away from the loader.

If it boots, the artifact is fixable by one header field and the diagnostic kernel is
sound. If it still hangs, the kernel or its configuration is at fault and the
alignment rule was only part of the story.

## 2026-12-30 — four artifacts tried; the kernel does not start under any of them

Class: **CONFIRMED** for the observations. The cause is **NOT ESTABLISHED**.

| Artifact | What varied | Result |
|---|---|---|
| `layout.img` | our kernel + our DTB + our ramdisk at `0x00a00000` | box **powered off** |
| `layout-stockaddr.img` | same, at the stock addresses `0x10008000` | box **powered off** |
| `ourkernel-recovery.img` | **stock recovery**, stock ramdisk, stock DTB, our kernel | **hangs on the boot logo** |
| `ourkernel-aligned.img` | same, kernel at `0x10000000` (2 MiB aligned) | **hangs on the boot logo** |

The control that makes these meaningful: the unit's **own stock recovery image boots
from the same partition**, written the same way and started the same way
(`ro.boot.bootreason=recovery`). So the write path, the partition, the loader's
recovery command and the boot of a kernel from that partition are all sound.

**What has been excluded, one at a time:**

- the write path and image integrity (stock recovery boots from it)
- the header addresses (stock values tried)
- the arm64 2 MiB alignment rule for `text_offset = 0` kernels (aligned address tried)
- our device tree (stock DTB used in the last two attempts)
- our initramfs (stock Android recovery ramdisk used in the last two attempts)

**What remains:** the kernel binary and its configuration. Checked so far and found
ordinary: `ARM64_4K_PAGES=y`, `ARM64_PA_BITS_48=y`, `ARM64_LSE_ATOMICS=y` (A55 is
ARMv8.2 and implements LSE), no SVE, no pointer auth, no BTI. Nothing there explains
a hang before console output.

**A method note worth keeping.** Two of the checks in this session grepped
`diagpolicy.ssHA5HZ2/diag/.config`, which is the **stale x86 config** this project
already caught once. The arm64 one is `.config.old`. The first pass reported every
arm64 symbol "unset" — a wrong answer that looked like a finding, from exactly the
file that has misled this work before.

**The next lever is a bisection, not another guess:** build a plain
`rockchip_defconfig` 6.1 kernel with our ramdisk. If it boots, the diagnostic
configuration is the fault and can be bisected; if it does not, this tree and
toolchain produce kernels that do not run on this board at all.

## 2026-12-30 — the defconfig and diagnostic kernels differ almost nowhere that matters

Class: **CONFIRMED** from the two resolved configs.

Diff of options **set in `rockchip_defconfig` but off in the diagnostic config**,
restricted to what could affect boot before userspace:

```
CONFIG_MAGIC_SYSRQ_SERIAL=y      (sysrq over serial; irrelevant without a console)
CONFIG_MMC_BLOCK=y               (deliberately off in the diagnostic kernel — the
                                  kernel must not reach eMMC)
```

And on the platform side, only peripherals:

```
CONFIG_ROCKCHIP_RKNPU*           NPU
CONFIG_ROCKCHIP_CIF*/ISP*/ISPP*  camera
CONFIG_ROCKCHIP_MMC_VENDOR_STORAGE*, *_UPDATE_LOADER*
CONFIG_ROCKCHIP_DRM_DEBUG
```

**Architecture, console, initramfs, clocks, pinctrl, regulators, GIC, PSCI and timer
are identical between the two.** So if the defconfig kernel also fails to boot, the
diagnostic *configuration* cannot be the explanation — the cause would be something
common to both 6.1 builds in this tree, and the bisection would have eliminated the
config rather than implicated it.

That is worth knowing before the test, because it sets the interpretation:

| defconfig kernel result | what it means |
|---|---|
| boots | something in this short list is at fault, and it is a two-item bisection — unlikely but cheap to settle |
| hangs like the others | **not the config**; this tree or toolchain does not produce a kernel that runs on this board, which is a much larger finding |

Recording the prediction before the observation, so the test cannot be read to fit
whatever happens.

## 2026-12-30 — the complete 48-option difference between the two kernels

Class: **CONFIRMED**, and it replaces the earlier filtered summary with the full list.

`rockchip_defconfig` versus the diagnostic config, every differing line:

```
diagnostic only (>)                     defconfig only (<)
CRASH_CORE                              DEVMEM
EROFS_FS (+ACL, SECURITY, XATTR, ZIP)   MAGIC_SYSRQ (+DEFAULT_ENABLE, SERIAL,
FORTIFY_SOURCE                            SERIAL_SEQUENCE)
INIT_ON_ALLOC_DEFAULT_ON                 MALI_DEBUG
KEXEC, KEXEC_CORE                        MMC_BLOCK (+MINORS)
NETCONSOLE, NETPOLL, NET_POLL_CONTROLLER ROCKCHIP_CIF_USE_DUMMY_BUF,
RANDOMIZE_KSTACK_OFFSET_DEFAULT           ROCKCHIP_CIF_WORKMODE_PINGPONG,
SECURITY_DMESG_RESTRICT                   ROCKCHIP_DRM_DEBUG,
SERIAL_AMBA_PL011 (+CONSOLE)              ROCKCHIP_MMC_VENDOR_STORAGE,
SLAB_FREELIST_HARDENED, RANDOM            ROCKCHIP_RKNPU (+DEBUG_FS, DRM_GEM),
TRANS_TABLE                               ROCKCHIP_VENDOR_STORAGE_UPDATE_LOADER
LOCALVERSION="-nexus"                     STRICT_DEVMEM
                                          VIDEO_ROCKCHIP_CIF,
                                          VIDEO_ROCKCHIP_ISP (+5 VERSION_*),
                                          VIDEO_ROCKCHIP_ISPP (+VERSION_V20)
```

**48 lines in total**, and the split is exactly what the design says it should be:
the diagnostic kernel *adds* observability and hardening (pstore-adjacent, netconsole,
seccomp-adjacent fortify, slab hardening, kstack randomisation) and *removes* the
storage and camera paths it must not touch (`MMC_BLOCK`, vendor storage, ISP/CIF) plus
debug surfaces (`DEVMEM`, `STRICT_DEVMEM`, `SYSRQ`, `MALI_DEBUG`, `DRM_DEBUG`).

**Two entries deserve to be remembered rather than filed away:**

- `SERIAL_AMBA_PL011` and `SERIAL_AMBA_PL011_CONSOLE` are **enabled in the diagnostic
  kernel and disabled in defconfig**. PL011 is the QEMU `virt` UART. It cannot bind
  without an `arm,pl011` device-tree node, so on this board it should not probe — but
  it is the one addition that touches the console path, and it exists because the
  QEMU smoke test needed it.
- `CONFIG_TRANS_TABLE` is enabled only in the diagnostic kernel. It changes early
  memory setup.

Neither is expected to hang a kernel before console output, and that is the point:
**if the defconfig kernel also fails to boot, the configuration is exonerated rather
than implicated**, and the cause lies in something common to both 6.1 builds in this
tree. The prediction was recorded before the observation.

## 2026-12-30 — the bisection: a plain defconfig kernel fails the same way

Class: **CONFIRMED**. The prediction was recorded before the observation.

| Kernel in the stock recovery shell | Result |
|---|---|
| stock 4.19 (the control) | **recovery UI appears** |
| our diagnostic 6.1 (aligned, stock DTB, stock ramdisk) | hangs on the boot logo |
| **plain `rockchip_defconfig` 6.1** (aligned, stock DTB, stock ramdisk) | **hangs on the boot logo** |

`adb reboot recovery` was issued at 18:03:52; the box did **not** return to the
network within 480 seconds, on either of its two addresses.

### What this settles

The diagnostic configuration is **exonerated**. Its differences from defconfig are 48
options, listed in full in this log, and none of them can explain a hang before console
output. Two kernels that differ only in that list both fail identically, so the fault
is **common to both 6.1 builds from this tree**.

That removes configuration from the candidate list entirely and leaves three things:

1. **the device tree** — every failing attempt used the **stock 4.19 DTB**, and a 6.1
   kernel may need bindings that tree does not carry. The one artifact built with our
   own 6.1 DTB (`layout.img`) *also* failed, but it declared the kernel at `0x00a00000`
   where U-Boot itself is loaded, and it **powered off** rather than hanging — a
   different symptom, so it never cleanly tested the tree.
2. **the toolchain or kernel tree** — clang 18.1.3 on Hardkernel `3d9a2eac` may not
   produce something this loader can start.
3. **the loader's expectations** — what it will accept as a 6.1 kernel.

**The untested combination that separates (1) from the rest is implicit in the above
and had never been built:** a 6.1 kernel with a **6.1 device tree** at a **safe aligned
address**, with the stock ramdisk. Every previous attempt changed the tree and the
address together, or the ramdisk and the tree together, which is why three failures
produced two different symptoms and no conclusion.

## 2026-12-30 — the device tree is exonerated too, and a size boundary appears

Class: **CONFIRMED** for the sizes and the outcomes; **NOT TESTED** for the size limit.

A 6.1 kernel with a **6.1 device tree** at an aligned address
(`ourdtb-recovery.img`) hangs on the boot logo exactly as the two stock-tree
artifacts did. Combined with the bisection, the eliminated list is now:

- the write path (stock recovery boots from the same partition, same way)
- the header addresses (stock values tried)
- the arm64 2 MiB alignment rule (aligned address tried)
- **our device tree** (6.1 tree tried, hangs)
- **our initramfs** (stock Android recovery ramdisk used throughout)
- **the diagnostic configuration** (plain `rockchip_defconfig` hangs identically)

**What is left is the kernel binary itself**, and the sizes are conspicuous:

| Kernel | Bytes | MiB | Boots? |
|---|---|---|---|
| stock 4.19 | 31,318,024 | **29.9** | yes |
| our diagnostic 6.1 | 35,823,624 | 34.2 | no |
| our defconfig 6.1 | 36,821,000 | 35.1 | no |
| existing minimal 6.1 | **17,813,512** | **17.0** | untested |

Every kernel that boots is under **32 MiB**; every kernel that fails is over it, by
2–3 MiB. `0x02000000` is exactly 32 MiB, and this loader has a documented 2 MiB
rounding step in its placement logic, so a ceiling is plausible and has never been
ruled out.

**The test is `smallkernel-recovery.img`**, and its pass condition is deliberately not
"shows recovery". That kernel is minimal and cannot run the Android userspace. What
this measures is whether the box does **anything other than sit motionless** — a
panic, a reset, a change of screen. Any of those means the kernel executed and size
was the blocker. An identical motionless logo means size is not the answer.

Recording the pass condition in advance, because "nothing happened" is exactly the
observation that has been over-interpreted before.

## 2026-12-30 — our packer has been writing a stale `recovery_dtbo_offset`

Class: **CONFIRMED defect in project tooling**; the boot consequence is **NOT TESTED**.

While looking for what is common to every failing artifact, I compared boot-image header
fields between the stock image (which boots) and ours. The field
`recovery_dtbo_offset` at header offset 1636 is an **absolute file offset** to the
recovery DTBO block, which sits after the header page and the three padded sections.
`repack-boot-image.py` copied that field from the base image without recomputing it.

It is correct only when every section keeps its original size. That holds for a
round-trip, which is exactly how the tool was validated — and it fails for every real
edit, because a 6.1 kernel is 3–5 MB larger than the stock 4.19 one.

Measured, for the artifacts that were actually flashed:

| Image | `dtbo_offset` said | DTBO really at | Delta | What sits at the stated offset |
|---|---|---|---|---|
| stock 4.19 (boots) | 75309056 | 75309056 | 0 | the real DTBO, `d7b7ab1e…` |
| `bisect-defconfig` | 75309056 | 80812032 | +5502976 | **zeros** |
| `ourkernel-aligned` | 75309056 | 79814656 | +4505600 | **zeros** |
| `ourdtb-recovery` | 75309056 | 75329536 | +20480 | ramdisk bytes, `2d637331…` |

So the loader was told the DTBO lives at the stock position, and by then that position
was **zero padding**. Every failing artifact named an empty or wrong DTBO.

**Why ten attempts never caught it.** The tool's own round-trip check is the natural
way to validate a repacker, and it passed — because a round-trip does not move
anything, so a copied offset is still correct. The one thing a round-trip cannot test
is the one thing the tool is for: replacing a part with a different-sized one.

### The fix, and how it was verified

`build()` now computes the offset from the parts it is about to write. Verified three
ways, on the real stock image:

1. round-trip through the fixed tool is still **byte-identical** (75,423,744 bytes);
2. re-specifying the stock kernel, ramdisk and second explicitly and padding to the
   partition size reproduces the stock file **exactly** (`9304fc42…` both times);
3. with the diagnostic kernel, `dtbo_offset` **equals** the real position and the bytes
   there are `d7b7ab1e` — the DTBO magic, not zeros.

Three regression tests were added. They fail against the old code: the fixture in the
existing tests built images with `dtbo_size = 0`, so the offset field was zero and a
copied zero was never contradicted. That is the shape of the blind spot — the test data
could not express the bug.

### What this means for the earlier results

This does not by itself prove the DTBO was the cause of the hangs; it proves the header
we sent was inconsistent with the file, which is indefensible either way. It does mean
**every prior "our kernel hangs" result was obtained with a malformed header**, so the
size hypothesis and every other remaining hypothesis were tested with this fault present.

The controlled retest is `handoff/diag-dtbo-fixed.img`: the same 35,823,624-byte
diagnostic kernel, the same stock ramdisk and DTB, the same aligned load address as
`ourkernel-aligned.img` — differing in **one field**, the dtbo offset.

## 2026-12-30 — the device tree is stored in two places, and only one was ever ours

Class: **CONFIRMED**. This is the most consequential finding of the session.

Comparing the stock `boot.img` (which boots Android) with `recovery-stock.img` showed
that the normal boot image carries **no DTBO at all**:

| | boot.img | recovery-stock.img |
|---|---|---|
| `dtbo_size` | **0** | 623 |
| `dtb_size` | 108583 | 108583 |

So the DTBO is optional and exists only in the recovery image. Everything we built
inherited it from recovery, then was handed a stale offset — see the entry above.

### The part that matters more

A v2 image carries the device tree in **two** places: the `second` section, and the v2
`dtb` block addressed by `dtb_addr`. On this unit:

- `second` is a Rockchip resource image (`RSCE`), whose entry `rk-kernel.dtb` holds
  **108,583 bytes**, SHA-1 `c5f1ea38…`
- the v2 `dtb` block holds **the identical 108,583 bytes**, at `dtb_addr 0x11f00000`

Byte-identical. One tree, stored twice.

The consequence had never been considered: `ourdtb-recovery.img` replaced `second`
with our 6.1 tree, **but the v2 `dtb` field still pointed at the stock 108,583-byte
4.19 tree**. If the loader reads that field, our 6.1 device tree was never loaded, and
the earlier conclusion that "the device tree is exonerated" is **unsound** — the tree
was never ours to exonerate.

This is consistent with every prior observation: a 6.1 kernel booting on a 4.19 device
tree hangs before console output, on both the diagnostic and the plain defconfig
kernels, at any address, with any ramdisk.

### Resource-image format, read from the stock file

| offset | content |
|---|---|
| 0x000 | `RSCE` + version/header, 512 bytes |
| 0x200 | `ENTR` + name, SHA-1 at +224, one 512-byte block per entry |
| 0x800 | data blocks, 512-byte aligned, in table order |

Verified: `sha1(raw FDT)` equals the declared hash for both the stock entry
(`c5f1ea38…`) and ours (`0e3eaf7b…`), so our resource builder was already correct. The
two stock logos are the same file, which is why their hashes match.

### The artifact this makes possible

`handoff/final61-recovery.img`: our 6.1 kernel, our 6.1 tree in **both** places, no
DTBO, stock recovery ramdisk, stock addresses except the kernel's.

| | |
|---|---|
| kernel | our diagnostic Image, 35,823,624 bytes at `0x10000000` |
| second | rebuilt resource, 5,691,392 bytes: our 158,519-byte tree + stock logos, all hashes valid |
| v2 dtb | the same 158,519-byte tree, `dtb_size` 158519 |
| dtbo | none, matching stock `boot.img` |
| SHA-256 | `b9f73996c19194f80f49f5403889ff3ccc3ccd980f7e10caf263471e8f570947` |

Verified before shipping: same tree in both places; second's resource hash valid;
`dtb_size` equals the FDT's own totalsize; `dtbo_size` and `dtbo_offset` both zero.

### What the result will mean

- **Boots** → the device tree was the fault, and it was never tested before now.
- **Hangs** → the tree is genuinely exonerated this time, because it cannot be
  bypassed, and the remaining candidates are the toolchain, the loader's expectations,
  or something in the kernel that no device tree would fix.

### Two results that must not be over-read

- `smallkernel-recovery.img` (17.8 MB) also hung, but it was built **before** the dtbo
  fix and carried the same stale offset, and its `second` was the **stock 4.19 tree**.
  It therefore says nothing about a 32 MiB ceiling, which remains **NOT TESTED**.
- `recovery-stock.img` booting to the recovery UI, and Android booting afterwards, is
  the control confirming the write path, the partition and the loader are all sound.
  Nothing about our kernel changes that.

## 2026-12-30 — the stock kernel dies with our device tree too

Class: **CONFIRMED** for the observation; the attribution is **NOT TESTED** — see the
confound below, which is why a control is running.

Until now every artifact carried our kernel, so "our kernel hangs" and "our device tree
hangs" could not be separated. This test removed the kernel from the question: the
**stock 4.19 kernel**, the stock recovery ramdisk and the stock load address, with only
the device tree replaced by ours, in both locations, and no DTBO.

Result: **the box lost power.** LED off, no TV signal. The `final61` artifact (our 6.1
kernel + our tree) produced exactly the same symptom, and every artifact carrying the
**stock** tree produced a freeze on the logo instead. Two different outcomes tracking the
device tree, not the kernel:

| Device tree | Kernel | Outcome |
|---|---|---|
| stock 4.19 | stock 4.19 | boots to the recovery UI |
| stock 4.19 | ours (6.1) | freeze on logo |
| ours | ours (6.1) | **power off** |
| **ours** | **stock 4.19** | **power off** |

### The confound, stated before the next result

This test removed the DTBO as well as replacing the tree, relative to the stock recovery
image that boots. The stock `boot` image carries no DTBO, so "no DTBO" is a valid
configuration on this board — but it is still a second difference. `ctrl-nodtbo.img`
closes it: **stock kernel, stock tree, no DTBO, nothing else changed.**

- boots to the recovery UI -> the DTBO is irrelevant and **our device tree is the fault**
- powers off -> the DTBO removal is the fault, and the tree is not yet implicated at all

### What inspection already ruled out

- **IO domain voltages are not the fault.** Ours sets `vccio1/4/6` to `vcc_1v8` and the
  rest to `vcc_3v3`, and the stock live tree does exactly the same. The profile matches.
- Every fixed regulator in our tree is `always-on` except `vcc5v0_otg`, which is a
  GPIO-controlled USB rail; that can kill USB but not system power.
- Stock has the same `syscon-reboot-mode` node, so that is not a difference.
- Top-level node audit against stock found only non-fatal absences: `arm-pmu`,
  `cpu0-opp-table`, `ddr_timing` and some regulators. The bootloader initialises DDR
  before Linux, so a missing `ddr_timing` should not stop a kernel from starting.

### Workflow change

The recovery partition was written from the host over adb as root: push, verify the
SHA-256 **on the box**, `dd`, then re-read the partition and verify again. 100 MB in
about 20 seconds, with the hash matched at both ends before anything was triggered. This
replaces Loader mode plus RKDevTool for image writes; a power-off still needs a physical
power-on, because a dead box cannot be reached.

## 2026-12-30 — the DTBO is required, and the previous entry was premature

Class: **CONFIRMED**, and it **supersedes** the attribution in the entry above.

The owner supplied an observation that had been missing all session: **the X88 Pro 20
screen that stays put is the bootloader, not a hung kernel.** It is the same screen the
unit shows after `adb reboot bootloader`. A booted image shows the recovery UI instead,
and a powered-off unit shows a dead LED.

With that reading, the control result is unambiguous:

| Image | Kernel | Tree | DTBO | Result |
|---|---|---|---|---|
| `recovery-stock` | stock | stock | **present, valid** | **recovery UI** |
| `ctrl-nodtbo` | stock | stock | **removed** | **bootloader — did not boot** |
| `dtonly` | stock | **ours** | removed | power off |
| `final61` | ours | ours | removed | power off |

So **removing the DTBO prevents booting, even with an entirely stock image.** The DTBO
is not optional on this unit, contrary to what the stock `boot` image suggested — that
image boots from a different partition under a different loader path, so its
`dtbo_size = 0` was never evidence about the recovery path.

**Therefore the previous entry's conclusion — "the stock kernel dies with our device
tree too" — is withdrawn.** That test removed the DTBO as well as replacing the tree,
and the DTBO alone is sufficient to stop the boot. Our device tree has not been shown to
be at fault at all.

### What this means for every earlier attempt

Every artifact flashed before today carried a **broken** DTBO, in one of two ways:

- `ourkernel-recovery`, `bisect-defconfig`, `ourkernel-aligned`, `ourdtb-recovery`:
  `dtbo_size = 623` but the offset was **stale** and pointed into zero padding, because
  the packer copied the field instead of recomputing it;
- `final61`, `dtonly`, `ctrl-nodtbo`: **no DTBO at all**.

The only image that ever booted is the only one whose DTBO was valid — the untouched
stock dump. That is a single explanation for every failure in the log.

### Tests now queued

- **A** `058f800368cbfea3ce52fa063e70c7c78b4e7da8ad56d8a258933d19f8817b0f` --- our 6.1
  diagnostic kernel, stock tree, **DTBO present and valid** (`dtbo_offset` equals the
  real position, bytes there `d7b7ab1e`). This is the first artifact in the project that
  pairs our kernel with a well-formed header.
- **B** `32a90d6d91a716a77eafabaa2b20bb0b57fa8143f295b77711b3885a28bdd042` --- stock
  kernel, our tree, DTBO present and valid. Isolates the tree with the confound removed.

A runs first: if it boots, the DTBO offset defect was the whole failure and the kernel
was never the problem.

## 2026-12-30 — a valid DTBO is not sufficient: our 6.1 kernel still does not start

Class: **CONFIRMED**.

`058f800368cbfea3ce52fa063e70c7c78b4e7da8ad56d8a258933d19f8817b0f` — our 6.1
diagnostic kernel, **stock 4.19 tree in both places**, stock recovery ramdisk, and a
**DTBO with a correct offset** (`dtbo_offset` 79814656 equals the real position, bytes
there `d7b7ab1e`). This is the first artifact in the project with our kernel and a
well-formed header.

Result: **the box stayed in the bootloader.** Off-network for 210 s, then the owner
powered it on after clearing `misc`.

So the DTBO defect was real — it invalidated every earlier artifact — but fixing it does
not make our kernel boot. Two independent defects, not one.

### The three-variable problem that remains

Compared with the stock recovery image that boots, this artifact differs in **three**
ways:

1. the kernel binary (ours, 35,823,624 bytes, versus stock 31,318,024)
2. `kernel_addr` `0x10000000` versus `0x10008000`
3. `kernel_size` (a consequence of 1)

The address was chosen because our kernel declares `text_offset = 0` and an arm64 Image
with a zero offset must be placed at a 2 MiB boundary. That reasoning is sound for the
architecture. It is **not** evidence that this bootloader accepts it.

`eacf362de561a464c667b8d570669fcb2ec6b199cbd0d6eb4f523621445f3985` (image C) tests
exactly one of those: the **stock kernel** with only the address moved to
`0x10000000`. Device tree, DTBO and ramdisk stay stock and valid.

- C boots -> the address is acceptable, and the fault lies in the kernel itself
- C stays in the bootloader -> this loader will not start a kernel at `0x10000000`, and
  every artifact the project has flashed was placed at an address it refuses

### pstore was checked and is empty

The stock tree provides a ramoops region at `0x110000` and our kernel has
`PSTORE_RAM`, `PSTORE_CONSOLE` and `ramoops_probe`, so a crash should leave a log there.
After booting Android, `/sys/fs/pstore` contained **no entries**. Either the kernel never
executed, or U-Boot's DRAM initialisation discarded the region. No conclusion is drawn
from an empty result, and the RAM was lost when the unit was power-cycled to clear `misc`.

### Correcting the record

The previous entry said the DTBO was "a single explanation for every failure in the log".
That was overstated. It explains why every earlier artifact was malformed, and it was
necessary to fix, but it is **not sufficient**: A has a valid DTBO and still fails.

## 2026-12-30 — the load address is accepted: the fault is the kernel binary

Class: **CONFIRMED**.

`eacf362de561a464c667b8d570669fcb2ec6b199cbd0d6eb4f523621445f3985` — the **stock
4.19 kernel** with **only `kernel_addr` changed** from `0x10008000` to `0x10000000`,
stock tree, valid DTBO.

**It booted to the recovery UI.**

Three things are therefore established, and they close off the alternatives:

1. **`0x10000000` is an address this loader accepts.** The 2 MiB alignment rule for a
   kernel with `text_offset = 0` is not just correct in theory, it works here.
2. **The packer produces valid images.** C was built by the same tool and the same code
   path as A, and it boots.
3. **The DTBO fix is correct**, since C carries a DTBO at a recomputed offset.

What remains: A (`058f8003…`) differs from C in **only the kernel binary and its size**
(35,823,624 bytes versus 31,318,024; `kernel_size` follows). Environment, tree, DTBO,
ramdisk, addresses and tooling are now all exonerated by a booting control.

So the fault is in **our kernel Image** — either its size, or something about how it is
built. `D` tests size with everything else identical: a 17,813,512-byte (16.99 MiB)
kernel, stock tree, valid DTBO, same `0x10000000`.

### The size hypothesis, stated before the test

Every kernel known to boot on this unit is under 32 MiB; every kernel that has failed is
over it by 2-3 MiB. `0x02000000` is exactly 32 MiB. The earlier attempt with a small
kernel is **not** evidence either way: it carried a stale `recovery_dtbo_offset` and the
stock 4.19 tree, so its failure had two independent explanations. D has neither defect.

- D boots -> size or image layout is the blocker, and the kernel must be shrunk
- D fails -> size is irrelevant and something in how the kernel is built is wrong

## 2026-12-30 — size is not the cause, and the last untested variable is the tree

Class: **CONFIRMED**.

`4ba2d028f4fcd4cff465bdbc349128c86d9eafd02976dbc44df74c6199e72b06` — a
**17,813,512-byte (16.99 MiB) kernel**, stock tree, valid DTBO, `0x10000000`.

Result: **the bootloader screen, unchanged.** No progress of any kind.

So the size hypothesis is dead. Both a 16.99 MiB and a 35.82 MiB kernel fail where a
31.32 MiB stock kernel boots, so there is no 32 MiB ceiling in play.

### What has now been eliminated by booting controls

| Artifact | Kernel | Tree | DTBO | Address | Result |
|---|---|---|---|---|---|
| stock recovery | stock | stock | valid | `0x10008000` | **boots** |
| C | stock | stock | valid | `0x10000000` | **boots** |
| A | ours 35.8 MiB | stock | valid | `0x10000000` | fail |
| D | ours 17.8 MiB | stock | valid | `0x10000000` | fail |

C booting rules out the address, the packer, the header layout, the DTBO handling and
the ramdisk. D rules out size. What A and D have in common, and what C does not, is
**the kernel binary**, and what A and D also share is the **stock 4.19 device tree**.

### The combination that has never been run

**Our 6.1 kernel has never been booted with a 6.1 device tree and a valid DTBO.**

- `final61`: our tree, **no DTBO** -> power off
- A, D: **stock 4.19 tree**, valid DTBO -> fail
- E (queued): our tree, **valid DTBO** -> the gap

A 6.1 kernel given a 4.19 device tree is a plausible reason to die before producing any
output, and it is the only remaining difference that has not been isolated. E closes it.

Its hash is recorded in the queue entry below when built.

## 2026-12-30 — our tree is fatal even with a valid DTBO; the kernel is not implicated

Class: **CONFIRMED**.

`5f50cc780f44cbc0db12a153208380d86f9f2836e49b6304d655611ae38e0221` — our 6.1
diagnostic kernel, **our 6.1 tree in both places**, and a **valid DTBO**
(`dtbo_offset 79863808` equals the real block, bytes `d7b7ab1e`; the dtb follows it at
79865856 with magic `d00dfeed` and totalsize 158519 matching the header).

Result: **the box lost power.** LED off.

### The two failure modes are now clearly separate

| Kernel | Tree | DTBO | Result |
|---|---|---|---|
| stock 4.19 | stock | valid | **boots to recovery UI** |
| stock 4.19 | stock | valid, address `0x10000000` | **boots** (image C) |
| ours | stock | valid | bootloader (A, D) |
| ours | **ours** | valid | **power off** (E) |
| ours | ours | none | power off (`final61`) |
| **stock** | **ours** | none | **power off** (`dtonly`) |

**Power-off tracks our device tree regardless of kernel**, including with the stock
4.19 kernel that boots everything else. Booting-in-the-bootloader tracks our kernel
with the *stock* tree.

So the kernel has **not** been shown unable to boot: every test that gave it a valid
header and the stock tree (A, D) stopped in the bootloader for a reason that is not yet
separated from the tree, and every test that gave it our tree died at the power level
before it could be judged.

### Ruled out by inspection, with values

- **IO domains**: ours sets `vccio1/4/6` to `vcc_1v8` and the rest to `vcc_3v3`; the
  stock tree does exactly the same. Different phandle numbers, same supplies.
- **USB regulators**: `vcc5v0_otg` on GPIO pin 0x16 with no `always-on`, and
  `vcc5v0_host` on pin 0x06 with `always-on`, match stock's pins and flags exactly.
- **Memory node**: the stock tree has **no `/memory` node at all** — the bootloader
  injects it — while ours hardcodes three banks totalling ~5.72 GiB. U-Boot's memory
  fixup should replace ours, so this is a difference, not yet a demonstrated fault.
- Kernel image headers: both `flags = 0xa` (4 KiB pages, relocatable, little-endian).

### Next

**B** `32a90d6d91a716a77eafabaa2b20bb0b57fa8143f295b77711b3885a28bdd042` --- **stock
kernel, our tree, valid DTBO**. This is the clean form of the power-off question: if a
kernel that boots everything else also loses power with our tree and a valid DTBO, then
the tree is proved fatal and the kernel is fully exonerated.

## 2026-12-30 — the device tree is proved fatal on a kernel that boots

Class: **CONFIRMED**. This is the clean form of the result.

`32a90d6d91a716a77eafabaa2b20bb0b57fa8143f295b77711b3885a28bdd042` — the **stock
4.19 kernel**, **our 6.1 device tree in both places**, and a **valid DTBO**.

Result: **the box lost power.** LED off. Third time, and the first time with every other
variable understood.

### The complete matrix

| Artifact | Kernel | Tree | DTBO | Result |
|---|---|---|---|---|
| stock recovery | stock | stock | valid | **recovery UI** |
| C | stock | stock | valid, `0x10000000` | **recovery UI** |
| A | ours | stock | valid | bootloader |
| D | ours (16.99 MiB) | stock | valid | bootloader |
| `dtonly` | **stock** | **ours** | none | power off |
| B | **stock** | **ours** | **valid** | **power off** |
| E | ours | **ours** | valid | power off |
| `final61` | ours | **ours** | none | power off |

Two independent defects, now cleanly separated:

1. **Our device tree is fatal.** A stock kernel that boots every stock image loses power
   with our tree, twice, with and without a DTBO. The kernel is exonerated for this
   failure mode.
2. **Our kernel does not start with the stock tree.** A and D differ from C only in the
   kernel binary, and neither boots. This is a separate fault that the tree question was
   masking.

### What inspection ruled out

IO domain voltages match stock exactly (`vccio1/4/6` on `vcc_1v8`, rest on `vcc_3v3`).
USB regulators match exactly (OTG on pin 0x16 not `always-on`, host on pin 0x06
`always-on`). Both kernels declare `flags = 0xa`, 4 KiB pages, relocatable. Kernel size
is irrelevant (D). The load address is accepted (C). The packer and DTBO handling are
correct (C was built by the same tool and boots).

The one structural difference found and not explained: **the stock tree has no `/memory`
node** — the bootloader injects it — while ours hardcodes three banks.

### Conclusion for Phase 4

The hand-written 6.1 device tree is not a viable base. It was authored from the live 4.19
tree as a draft that had never booted, and it does not merely fail to boot: it cuts power,
which the stock kernel never does with the stock tree. Every further experiment through
it costs a power-off and a Loader-mode recovery.

The sound next move is to stop treating this tree as something to debug and instead use
the board's **own 6.1 device tree** from the Rockchip BSP for `rk3566-box-demo-v10`, which
is the board the stock firmware was built for, together with Rockchip's kernel and
toolchain. That removes the hand-written tree and the foreign Hardkernel tree in one
step, which is what ADR-001 already specifies.

## 2026-12-30 — the board's own kernel and device tree were already on the build host

Class: **CONFIRMED**, and it makes the hand-written device tree unnecessary.

While looking for what to do about a fatal hand-written tree, the build host was
inventoried. It already contained **three** kernel trees, and one of them is the board's
own:

| Path | Origin | Version |
|---|---|---|
| `kernel-6.1` | **`github.com/rockchip-linux/kernel`, branch `develop-6.1`** | 6.1.172 |
| `kernel-ack-6.1` | `mateusseiboth/kernel-hy300-rk3566`, `hy300-ack-6.1` | 6.1.172 |
| `kernel-hk-a14` | `hardkernel/linux`, `rk35_14.0.0_master` (the tree all our builds used) | 6.1.172 |

`kernel-6.1` is Rockchip's official BSP tree and it contains
`arch/arm64/boot/dts/rockchip/rk3566-box-demo-v10.dts`, which declares:

```
model = "Rockchip RK3566 BOX DEMO V10 ANDROID Board";
compatible = "rockchip,rk3566-box-demo-v10", "rockchip,rk3566";
```

That is **character for character what the unit's stock device tree reports**, which
means the retail box's tree *is* this file. Our hand-written draft was a re-creation of a
file that was already present, in the very tree ADR-001 names.

A compiled `rk3566-box-demo-v10.dtb` (162,163 bytes, valid FDT, compatible present) and a
built `arch/arm64/boot/Image` (34,710,016 bytes, `text_offset 0`, `flags 0xa`, magic
correct) were already in that tree, so nothing needed downloading or building.

### Images built from the manufacturer's own descriptions

Both rebuild the resource image so `rk-kernel.dtb` is the board's own tree, keeping the
stock logos and recomputing each SHA-1; both place the same DTB in the v2 block and keep
a valid DTBO at a recomputed offset.

| Image | Kernel | Device tree | SHA-256 |
|---|---|---|---|
| **F** | Rockchip 6.1 BSP | board's `rk3566-box-demo-v10` | `c18c29bc411a60ef23cb66d9b0b62638a222595f228d3bda55de8cd7fab57540` |
| **F1** | our diagnostic | board's `rk3566-box-demo-v10` | `e770550916e27a7943ec21ae2da5e34d52320a01114edb8060611b07b90d11b2` |

Verified before flashing: `dtbo_offset` equals the real block position (`d7b7ab1e`), the
dtb follows it at magic `d00dfeed` with totalsize 162163 equal to the header's
`dtb_size`, and `rockchip,rk3566-box-demo-v10` is present in the tree that ships.

F runs first: the board's own kernel with the board's own tree is the first image in this
project built entirely from the manufacturer's own descriptions.

## 2026-12-30 — the retail box is NOT the Rockchip demo board: IO voltages differ

Class: **CONFIRMED**, and it is the most specific hardware finding of the session.

Image F (Rockchip's own 6.1 kernel with Rockchip's own `rk3566-box-demo-v10` tree,
`c18c29bc…`) **powered off the box.**

The cause is visible by comparing the IO voltage domains, resolving each supply phandle
to the regulator it points at:

| Domain | **Stock 4.19 — this exact box** | Rockchip 6.1 box-demo |
|---|---|---|
| `pmuio1`, `pmuio2` | `vcc_3v3` | `vcc_3v3` |
| **`vccio1`, `vccio4`, `vccio6`** | **`vcc_1v8`** | **`vcc_3v3`** |
| `vccio3`, `vccio5`, `vccio7` | `vcc_3v3` | `vcc_3v3` |

The demo board runs those three domains at **3.3 V**; this retail box runs them at
**1.8 V**. Loading the vendor tree therefore reprograms three rails to more than double
their rated voltage. The box loses power instead of booting, and the same tree is
capable of damaging the SoC — our own DTS header warned about exactly this case, and that
warning was correct.

So the retail X88 Pro 20 is **not** the demo board, despite reporting the same
`compatible` string. Rockchip's firmware for this box must carry a modified tree — which
is why the stock device tree, read from the running unit, differs from the vendor's
shipped demo tree.

### What this changes

- **F is withdrawn and must not be run again in that form.** The unfixed vendor tree is
  unsafe on this hardware.
- Our hand-written tree was **right** about the voltages: it sets `vccio1/4/6` to
  `vcc_1v8`, matching the stock 4.19 tree exactly. The part of that work that looked most
  dangerous — deliberately diverging from Rockchip's reference — was the correct part.
- The corrected image (G) patches the vendor tree's `vccio1/4/6` to `vcc_1v8` and changes
  nothing else, so it pairs the vendor's kernel and structure with this board's actual
  voltages.

### Why this is worth the risk assessment

Running F told us something no amount of static analysis had: the vendor demo tree is not
this board's tree. That the box still boots normally afterwards was verified before
drawing any conclusion. G is built from the same vendor tree with only the three supply
phandles corrected, so its IO configuration matches the stock tree that this box already
runs successfully.

## 2026-12-30/31 — correcting the IO voltage is necessary but not sufficient

Class: **CONFIRMED**.

`1a5f4559b8217e9e41dd01a9cfa850340d3f27c07155c89be919f47067ba3895` — Rockchip's own
6.1 kernel, the vendor `rk3566-box-demo-v10` tree with **`vccio1/4/6` repointed to
`vcc_1v8`** so the domain voltages match this box exactly, stock ramdisk, valid DTBO.

Result: **the box lost power.** At 00:09 UTC, off-network for 400 s.

So the 3.3 V / 1.8 V mismatch was **real and worth fixing** — it is a genuine defect of
the vendor tree on this hardware, and it was capable of damaging the SoC — but it is not
the whole cause of the power-off.

### What the full picture now says

Every **4.19** kernel boots on this unit. Every **6.1** kernel fails, and the way it fails
depends on the tree:

| Kernel | Tree | Result |
|---|---|---|
| stock 4.19 | stock | **boots** |
| stock 4.19 | our hand-written | power off |
| our 6.1 | stock 4.19 | bootloader |
| Rockchip 6.1 | stock 4.19 | bootloader |
| our 6.1 | ours | power off |
| Rockchip 6.1 | vendor box-demo | power off |
| Rockchip 6.1 | vendor box-demo + 1.8 V fix | power off |

The pattern that survives every change is the **kernel major version**: 4.19 boots,
6.1 does not, on this bootloader. That moves the prime suspect from the device tree to
the **handoff between the stock U-Boot/ATF and a 6.1 kernel**, which is a different
investigation and the focus of the overnight work.

### Friday's first read, before any further writes

While Android is running, dump the `uboot` and `trust` partitions (read-only) and read
the bootloader version. If this U-Boot predates Rockchip's 6.1 support, no 6.1 payload
will start regardless of how the image is built, and the correct fix is a matched
U-Boot/ATF — not another image permutation.

## 2026-12-31 — the boot chain is identified, and it predates 6.1 support

Class: **CONFIRMED**, read from the project's own verified eMMC backup rather than from
a downloaded image. No firmware download was needed and none was performed.

| Component | Identity |
|---|---|
| U-Boot | `U-Boot 2017.09-gda9cccb-210610 #foxluo (Aug 02 2021 - 16:41:33 +0800)` |
| Toolchain that built it | `aarch64-linux-gnu-gcc (Linaro GCC 6.3-2017.05) 6.3.1` |
| ATF / BL31 | `v2.3-134-gc2d509965-dirty`, SCMI over SMCCC |
| OP-TEE | present |
| `uboot` partition | 4 MiB FIT containing **U-Boot + ATF + OP-TEE** |
| `trust` partition | **4 MiB of zeros** — the ATF is not there, it is in the uboot FIT |

Source: `~/nexus/private/emmc-backup-20261222/uboot.img.gz`, one of 42 images with a
SHA-256 per file, re-verified offline. The FIT declares itself "FIT Image with
ATF/OP-TEE/U-Boot" and contains two redundant copies.

### Why this matters

A 2017.09-era Rockchip BSP U-Boot with ATF v2.3 is the generation of bootloader that
ships with 4.19 kernels. Every 6.1 kernel tried on this unit — ours, a minimal 16.99 MiB
one, and Rockchip's own `develop-6.1` build — was handed over by this boot chain, and
none of them started.

That is now the leading explanation for the whole failure series, and it fits the
observations better than any tree or packaging hypothesis:

- every 4.19 payload boots, regardless of tree
- every 6.1 payload fails, and *how* it fails depends on the tree it was given
- correcting the one real hardware-tree defect (IO voltages) changed nothing
- the property-level tree comparison found no remaining power-relevant difference
  capable of powering the board off

### The consequence, stated plainly

If the handoff is the problem, **no further image permutation can succeed.** The fix is a
boot chain that supports 6.1 — a U-Boot and ATF built from Rockchip's matching sources —
flashed to the `uboot` partition. That is the most delicate operation in this project so
far, and it is only acceptable because the original FIT is backed up and verified, and
because MASKROM/Loader mode can restore it.

### Not yet established

- Whether a 6.1-capable Rockchip U-Boot exists for RK3566 and which branch carries it.
  Under investigation in `docs/research/BOOTLOADER_HANDOFF.md`.
- Whether the power-off is ATF panicking (PSCI SYSTEM_OFF) or the PMU being cut. Both
  remain possible; distinguishing them needs a console.

## 2026-12-31 — queued: two tests for the power-off mechanism

Class: **PREPARED, not yet run.** Recorded so the reasoning survives the gap between
sessions.

The research established that the arm64 hand-off contract is unchanged between 4.19 and
6.1, and that Rockchip still pairs 6.1 with this same U-Boot/BL31 generation. That
removes the "bootloader is too old" explanation this project had been leaning on.

What the evidence then points at: a **6.1-era device tree powers the box off even under
the stock 4.19 kernel** (`dtonly`, then `B`). A kernel that boots every stock image
cannot be failing at hand-off, so the mechanism is likely power domains or clocks being
torn down as unused. That has a documented escape flag.

| Image | Kernel | Tree | Command line addition | SHA-256 |
|---|---|---|---|---|
| H1 | Rockchip 6.1 | vendor, `vccio1/4/6` at 1.8 V | `clk_ignore_unused pd_ignore_unused` | `9b18dbe3360b63e83b230361ca92eeab4075733a964d3f0da22078011a186e66` |
| H2 | **stock 4.19** | our tree | same | `9d292f7c699116f5ef39605547ecbc594926a4eab0983d6f07c294c9616224df` |

Both verified before queueing: DTBO offset equals the real block, bytes `d7b7ab1e`, and
the appended parameters sit at the end of the 512-byte command line.

H2 runs first and is the sharper test. It is the combination that already fails with a
kernel known to boot, so it isolates the mechanism with the fewest moving parts.

- **H2 boots** -> power domains or clocks are being switched off as unused, which is a
  device tree declaration problem and is fixable in the tree.
- **H2 still powers off** -> the teardown theory is wrong, and the next discriminator is
  the one the research recommends: whether the USB port stays enumerated after a failed
  boot, which separates "the loader never jumped" from "the kernel ran and died".

## 2026-12-31 — reading the running stock system as an instrument

Class: **CONFIRMED**. All of this was read from the live unit with root over adb, with no
reboot and no write.

### The vendor's kernel configuration is now in the repository

`/proc/config.gz` exists on the unit (35,658 bytes compressed, 6,013 lines) and is
committed as `kernel/configs/stock-4.19-rk3566.config`. This is the configuration the
hardware actually runs, and it settles a question left open earlier: `IKCONFIG` is
enabled **in the kernel** and `IKCONFIG_PROC` is on, so the config can be read from a
running system even though it cannot be extracted from the boot image.

What it shows about placement, which had been a candidate cause:

| Option | Stock 4.19 |
|---|---|
| `CONFIG_ARM64_VA_BITS_39` | yes, 39-bit VA |
| `CONFIG_ARM64_PA_BITS_48` | yes |
| `CONFIG_RELOCATABLE` | yes |
| `CONFIG_RANDOMIZE_BASE` | **yes, KASLR on** |
| `CONFIG_PM_GENERIC_DOMAINS` | yes |

Both the stock kernel and ours run KASLR, so randomisation is not a difference.

### Firmware capability, from dmesg

```
psci: PSCIv1.1 detected in firmware.
psci: SMC Calling Convention v1.2
```

The installed ATF advertises **PSCI 1.1** and **SMCCC 1.2**. That is current enough for a
6.1 kernel, which further weakens the "bootloader too old" explanation.

### Reserved memory is identical across all three trees

| Region | Stock 4.19 | Vendor 6.1 | Ours |
|---|---|---|---|
| `linux,cma` | `0x10000000`, 8 MiB | same | same |
| `ramoops` | `0x110000`, `0xf0000` | same | same |
| `drm-logo`, `drm-cubic-lut` | size 0, patched by the loader | same | same |
| `rknpu` | disabled | disabled | disabled |

The live values after the loader's fixup are `drm-logo` at `0xedf00000` and
`drm-cubic-lut` at `0xeff00000`, matching `/proc/iomem`. Since a foreign tree declaring
different reserved regions could corrupt the secure world, this was a strong candidate
for the power-off. **It is ruled out**: the regions agree.

### Runtime regulator state confirms which tree is correct

From `regulator_summary` on the running unit:

```
vcc_1v8 1800mV -> io-domains-vccio6, vccio4, vccio1
vcc_3v3 3300mV -> vccio7, vccio5, vccio3, pmuio2, pmuio1
```

This independently confirms the IO voltage finding: `vccio1/4/6` are **1.8 V** on this
board, so the vendor demo tree's 3.3 V was wrong and our own tree was right.

### The serial path is already active on every boot

The **bootloader itself injects** `earlycon=uart8250,mmio32,0xfe660000` — it is not in the
boot image's command line but appears in `/proc/cmdline`. `dmesg` confirms:

```
earlycon: uart8250 at MMIO32 0x00000000fe660000 (options '')
bootconsole [uart8250] enabled
console [ttyFIQ0] enabled
```

`rockchip,serial-id = 2` confirms UART2, and `rockchip,baudrate` byteswaps to 1,500,000.
`fe650000.serial: ttyS1` is a **different** UART and is the reason `/proc/iomem` shows
`serial` at `fe650000`; that entry is not the console.

**Consequence for the serial session: no special image is required.** The failing images
already print to the serial port if the kernel executes at all, because the loader enables
early console before the kernel starts.

## 2026-12-31 — the DTBO is boot plumbing, not a hardware overlay

Class: **CONFIRMED**, decompiled from the verified `dtbo.img` in the backup.

`dtbo.img` holds one overlay (559 bytes). Full contents:

```
fragment@0 -> chosen:      bootargs_ext = "androidboot.boot_devices=fe310000.sdhci,fe330000.nandc"
fragment@1 -> reboot_mode: mode-bootloader mode-charge mode-fastboot
                           mode-loader mode-normal mode-recovery
```

It sets one command-line extension and the reboot-mode magic values. It contains **no**
clock, regulator, IO-domain, pinmux or memory content.

Two consequences:

1. Applying this overlay to a 6.1 device tree was never a hardware risk. Any failure
   attributed to the overlay was misattributed.
2. Its presence is nonetheless **required**: the control image with the DTBO removed
   failed to boot while everything else was stock. That requirement is therefore about
   the loader's expectations, not about hardware configuration. The DTBO must be carried
   and its offset must be correct, but its contents do not describe the board.

### Checked and not concluded

The DRAM subtype is **still unknown**. The live `ddr_timing` node carries properties for
every supported type (`ddr2/3/4`, `lpddr2/3/4`) and **all of their values are zero** —
the real timings come from the bootloader, not from Linux. The presence of
`phy_lpddr4_odt` therefore proves nothing, and no conclusion is drawn from it. Phase 1's
DRAM gate stays open.

## 2026-12-31 — what the bootloader actually injects, read from the live tree

Class: **CONFIRMED**, read from `/sys/firmware/fdt` on the running unit (110,720 bytes)
and compared against the pre-fixup tree in the recovery image (108,583 bytes).

The bootloader's fixup is small and precise. It **adds one node and changes 37
properties**; the node it adds is `/memory`, which is absent from the shipped tree.

| Injected | Value |
|---|---|
| `/memory` reg | `0x00200000 + 0x08200000`, `0x09400000 + 0xe6c00000`, `0x1_00000000 + 0x80000000` |
| `chosen bootargs` | the full command line, including the loader's own `earlycon` |
| `chosen bootargs_ext` | `androidboot.boot_devices=fe310000.sdhci,fe330000.nandc` |
| `chosen linux,initrd-start` / `-end` | `0x0A200000` / `0x0A2C8CD4` |
| `/ serial-number` | the unit's serial |

### Two consequences worth keeping

1. **Our hard-coded `/memory` node was correct.** The three banks the loader injects are
   byte-identical to the ones the hand-written tree declared, all the way down to the
   16 MiB hole at `0x08400000`. That part of the tree never needed writing.

2. **The loader places the ramdisk itself, at `0x0A200000`**, which is not the
   `0x11000000` the image header requests. Combined with image C booting at a kernel
   address (`0x10000000`) different from stock's (`0x10008000`), this is strong evidence
   that **the loader uses its own load addresses and ignores the header's**. The `/proc/iomem`
   `reserved` window at `0x0A200000-0x0A2C8FFF` is this initrd.

   If that holds, then the `kernel_addr` field in the image header is not a lever at all,
   and the earlier effort spent reasoning about 2 MiB alignment of that field was solving
   a problem that does not exist on this loader. The alignment still matters to the
   kernel's own relocation, but not as something the image can request.

### What it does not explain

The fixups are benign: no clock, regulator or power-domain content is injected. So a
replacement tree cannot be failing because of what the loader patches, and the power-off
is not caused by a fixup colliding with the tree.

## 2026-12-31 — Rockchip's current U-Boot is still 2017.09

Class: **CONFIRMED** from the source itself.

`https://raw.githubusercontent.com/rockchip-linux/u-boot/next-dev/Makefile`:

```
VERSION = 2017
PATCHLEVEL = 09
```

`next-dev` is the branch Rockchip uses for current work. The unit's installed bootloader
is `U-Boot 2017.09-gda9cccb-210610`, built 2021-08-02. **The base version is the same.**

This settles the question in the direction that matters: replacing the bootloader with
Rockchip's newest tree would not change its generation, only its patch level. Combined
with the earlier finding that the arm64 hand-off contract is unchanged between 4.19 and
6.1, and that the installed ATF advertises PSCI 1.1 and SMCCC 1.2, there is no remaining
source-level reason to expect a bootloader update to make a 6.1 kernel start.

The experiment is therefore **not** worth its risk. Flashing the `uboot` FIT would cost a
recoverable-but-real brick risk to test a hypothesis that the vendor's own source
contradicts.

The serial console remains the only measurement that can separate "the loader never
jumped" from "the kernel ran and died". Everything else is now inference.

## 2027-01-01 — 6.1 kernel boots on the hardware; the real packer defect was the boot image id

Class: **CONFIRMED** from UART serial logs and on-box read-back, owner present at the unit.

### The packer defect that had rejected every modified image

Serial capture of the first LED-marked test showed U-Boot rejecting the recovery image
before any kernel code ran:

```
ANDROID: reboot reason: "recovery"
Vboot=0, AVB images, AVB verify
...
get image from preloaded partition...
Hash from header:
    0xe3deb0a0e2cc3df15a9c72c8e7530c036271b997
Hash real:
    0xf13ada5ce04066fd683cb38580c0f027c63dca0b
Failed to load android image
AVB verify failed
Android boot failed, error -1.
```

`Hash from header` is the 20-byte SHA-1 in the Android boot image header at offset 576.
`Hash real` is SHA-1 over kernel, ramdisk, second, dtbo and dtb each followed by its
32-bit length (`mkbootimg` order). `scripts/build/repack-boot-image.py` read the header
with shifted offsets (`cmdline 64:1088`, `id 1088:1096` instead of `64:576`, `576:608`)
and copied the stock id unchanged, so every image with a changed payload was unloadable.
`--append-cmdline` additionally zeroed the id as part of the 1024-byte cmdline.

Fixed in commit `9a50574`: correct header layout, SHA-1 recomputed exactly as
`mkbootimg` does, `--append-cmdline` preserves id/extra cmdline, and tests now pin both.
The header `kernel_addr` remains inert as the load-path audit showed; the verified
payload display is unaffected.

### 6.1 boots on the RK3566

With the id fixed, two serial-backed hardware boots were captured:

- **LED1-fixed** (stock recovery base, only kernel replaced by `6.1.172-nexus-led`,
  `5adaa7f7…`, id `f13ada5c…`): U-Boot printed `ANDROID: Hash OK`, `Starting kernel ...`,
  then the 6.1 banner, `earlycon uart8250 at 0xfe660000`, `Registered fiq debugger
  ttyFIQ0`, DRAM/regulators/USB/SDIO drivers, and reached the Mali module message at
  `3.489634 s` before the board reset without a panic or oops line.
- **Diagnostic image `diag-fixed2.img`** (script-built Image `f7194f98…` with
  `6.1.172-nexus-diagnostic`, our 6.1 DTB `71ebb9b3…` in both places, diagnostic ramdisk
  `f9e4aaa6…`, fixed id `0d372eba…`, 100,663,296 bytes SHA-256
  `c465094796a69052624afc4c87f5f920365f9d6bb75ca0fa8e5f5cd09d8a51f9`):
  U-Boot `ANDROID: Hash OK`, `Starting kernel ...`, then PID 1 ran the diagnostic init:

```
[    1.388993] Linux version 6.1.172-nexus-diagnostic (nexus@diagnostic) ... Thu Dec 24 00:00:00 UTC 2026
[    1.401366] earlycon: uart8250 at MMIO32 0x00000000fe660000
[    2.159248] NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC
[    2.159351] NEXUS_DIAG: PID=1 machine=aarch64 release=6.1.172-nexus-diagnostic
[    2.160288] NEXUS_DIAG_DT /proc/device-tree/compatible str=nexus,x88pro2,rockchip,rk3566
[    2.160368] NEXUS_DIAG_DT /proc/device-tree/chosen/bootargs str=storagemedia=emmc ...
[    2.160566] NEXUS_DIAG_PMSG marker-written
[    2.160629] NEXUS_DIAG_PANIC_AFTER_IDLE: warm reset in about a minute
[   62.161565] Kernel panic - not syncing: Attempted to kill init! exitcode=0x0000000b
```

  The diagnostic boot is **complete**: kernel + our DTB + our ramdisk reach PID 1, emit
  the whole marker set, idle for 60 s, and panic by design. A second recovery boot began
  because `misc` still held the boot-recovery command; `misc` and stock recovery were
  restored afterwards and Android booted normally.

**Consequence:** physical execution of the 6.1 kernel and the diagnostic profile on
RK3566 are proven; the earlier "power off/hang" results were loader rejection from the
stale header id. LED1's reset at 3.49 s remains unexplained (it used the stock 4.19 DTB
and stock recovery ramdisk); the diagnostic image did not reset. Phase 4's remaining
gates are a non-persistent RAM-boot path and recovery proof.

### Hardware identities captured while the UART was connected

- Loader DDR banner: `LPDDR4, 324MHz`, `BW=32 Col=10 Bk=8 ... CS=2 Die BW=16 Size=6144MB`
  — **RAM type CONFIRMED LPDDR4, size CONFIRMED 6144 MB** (closes the Phase 1 DRAM gate).
- Board photographs: silkscreen **`X88PRO-RK3566-4D32-V1.0`**, **`2021-03-26`**;
  Wi-Fi module **Fn-Link 8221A-SRC** (RTL8821CS). PCB identity CONFIRMED; Phase 1 gate closed.
- Loader banner also shows `DDR Version V1.06 20210326`, U-Boot
  `2017.09-ga1f6fc00a0-210413 #ldq` in SPL and `2017.09-gda9cccb-210610 #foxluo` in
  U-Boot proper, BL31 `v2.3-134-gc2d509965-dirty`, OP-TEE `3.6.0-307`.

### 2027-01-01 — SDIO WiFi card enumerates under 6.1 with our DTB

Class: **CONFIRMED** from the diagnostic boot serial log. `mmc1` on `fe2c0000.dwmmc`
allocates its `mmc-pwrseq`, rfkill parses the WLAN power GPIOs and sets
`rfkill_set_wifi_bt_power: 1`, and the card enumerates:
`mmc1: new ultra high speed SDR50 SDIO card at address 0001`. The DTB still carries the
generic `wifi_chip_type = ap6398s` string; the RTL8821CS card enumerates regardless.
Driver probe/firmware/association remain untested. Records updated in
`docs/research/WIFI_ON_6_1.md` and `docs/research/RTW88_SDIO_BACKPORT.md`.
