# Handoff artifact — diagnostic RAM-boot image

**Throwaway branch. Not part of the project. Do not merge this branch.**

| | |
|---|---|
| File | `handoff/layout.img` |
| Size | 36,413,440 bytes |
| SHA-256 | `e220db6eb8f807df5e27982a20f87188eaf5e799dc5627690a5f9625ffaa35be` |
| Kernel inside | `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee` |
| Ramdisk inside | `f9e4aaa640dac63a59e4b11ccb9461f78477cf9972d0ce491ca18df18f1e4df8` |

This is the single artifact described in
[`docs/recovery/HARDWARE_HANDOFF_STEPS.md`](../docs/recovery/HARDWARE_HANDOFF_STEPS.md)
and reproduced by `scripts/build/build-diagnostic-ramdisk.sh` followed by
`scripts/build/boot-layout-lab.sh … original loader`. It is here only because the
operator's PC has git and no SSH client, and this branch is the shortest safe way
to move 36 MB without sending it through a chat window.

## Read this before using it

- It is a **diagnostic** image. It boots to a PID 1 that logs for about 60 seconds
  and then panics on purpose, so the board warm-resets with a pstore record.
- It is built for **one** unit — an RK3566 box whose console is `ttyFIQ0` and whose
  loader places components from its environment. **Booting it on any other board is
  unsupported and may leave that board unbootable.**
- `fastboot boot` loads it into RAM and writes no partition. That is what makes the
  attempt reversible.
- It has never completed a boot on hardware. Phase 4's gate is open; see
  [`docs/recovery/RAM_BOOT_READINESS.md`](../docs/recovery/RAM_BOOT_READINESS.md).


## Second file: a control image

`handoff/boot-control.img` is the **stock** `boot` image from the unit's own backup,
trimmed to its real content (37,789,696 bytes). It is here for one experiment: boot
it from RAM the same way.

| | |
|---|---|
| SHA-256 | `0c61544cf7701bc4e1724942ef0c0a0d7b57c855b541fa40a4222831abfbe704` |
| Size | 37,789,696 bytes |
| Kernel inside | stock `Linux version 4.19.172 (foxluo@hugsun02)` |

What it decides:

- **Stock boots from RAM** → the loader's RAM-boot path works, and the fault is in
  the diagnostic artifact.
- **Stock also hangs** → this loader cannot RAM-boot at all, and no artifact would
  have worked.

That is the experiment the diagnostic hang left unanswered.


## Third file: the rollback image

`handoff/recovery-stock.img` is the unit's **original `recovery` partition**, taken
from the verified backup. It exists so that whatever is written to `recovery` can be
put back exactly.

| | |
|---|---|
| SHA-256 | `9304fc42b95d17d47f10e4dcb3f885d0f876227a6a25916f830397c8d05caa51` |
| Size | 100,663,296 bytes (the whole 96 MiB partition, including AVB padding) |

Restore it with:

```sh
fastboot flash recovery handoff/recovery-stock.img
```

It is the full partition image, not a trimmed one, because an AVB footer sits in the
last 64 KiB and trimming would leave the partition subtly different from the backup.

Nothing here touches `boot`, `uboot`, `trust`, `vbmeta` or `dtbo`.


## Fourth file: the diagnostics reporter (aarch64, static)

`handoff/nexus-diag-arm64` is `tools/nexus-diag` cross-built for the unit. It prints
the facts a boot decision turns on in one pass — kernel release, the command line
the loader actually passed, the DRAM map with its holes, SoC identity, thermal,
pstore presence and the partition count.

| | |
|---|---|
| SHA-256 | `72319b1cc719aba671405d4fe35cd648397d9a1884d3b5cdebaebd50843912fb` |
| Size | 2,813,080 bytes |
| Format | ELF aarch64, statically linked, no interpreter |

Run it on the box after Android is back:

```sh
adb push handoff/nexus-diag-arm64 /data/local/tmp/nexus-diag
adb shell chmod 755 /data/local/tmp/nexus-diag
adb shell /data/local/tmp/nexus-diag
```

It only reads files; it never writes, mounts or opens a device node.

**Not yet exercised on the unit** — it was built and tested on the host only. The
first run on hardware is still owed.


## Fifth file: the same kernel at the stock header addresses

`handoff/layout-stockaddr.img` is the diagnostic image rebuilt with the **same
header addresses the stock recovery declares** - kernel `0x10008000`, ramdisk
`0x11000000`, second `0x10f00000`. The original `layout.img` declares them at
`0xa00000`/`0xa200000`, and `0xa00000` is where U-Boot itself is loaded.

| | |
|---|---|
| SHA-256 | `d59fe569152cf32029f0c50ddcfd895dcd12b1ea38c015255894dd377df47c43` |
| Size | 36,413,440 bytes |

Why it exists: the unit's own recovery image boots from the `recovery` partition,
and this artifact does not. The components are identical apart from these declared
addresses, so if this one boots the header fields are being consulted - and the
`0xa00000` kernel address was the fault.

Write it exactly like `layout.img`: `recovery` row, address `0x0002E800`, tick only
that row.


## Sixth file: our kernel inside the stock recovery image

`handoff/ourkernel-recovery.img` is the unit's **own stock recovery image with only
its kernel replaced by ours**. Ramdisk, device tree, command line, addresses and
padding are all the stock ones.

| | |
|---|---|
| SHA-256 | `6d90d280d29d062a5dbd60e31f3e3a76c4ff26950aa20734e12966c90c51e762` |
| Size | 100,663,296 bytes (the whole partition) |

Why: stock recovery boots from the `recovery` partition and our full artifact does
not, and both were written the same way. This image changes **one component**. If it
boots, our kernel is fine and the fault is our ramdisk or our device tree; if it
powers off, the kernel is the component to work on.

Built with `scripts/build/repack-boot-image.py`, which was proven correct first by
repacking the stock image with its own components and checking the result is
byte-identical (`ROUNDTRIP: PASS — 75423744 bytes identical`). An earlier version of
that tool had the wrong header offsets and produced a wrong image; the round-trip
caught it, which is the whole reason it exists.


## Seventh file: our kernel, stock everything else, at an aligned address

`handoff/ourkernel-aligned.img` is `ourkernel-recovery.img` with **one field changed**:
the kernel load address moves from `0x10008000` to `0x10000000`.

| | |
|---|---|
| SHA-256 | `127db751b3649f9d2babd2fa71caf6ba0004b52f1067dc85580f5df5fc51d9ea` |
| Size | 100,663,296 bytes |

Why: our kernel declares `text_offset = 0`, and an arm64 kernel with that value must
be placed at a **2 MiB aligned** address. `0x10008000 / 2 MiB = 128.015625` - not
aligned. The stock 4.19 kernel declares `text_offset = 2048`, which is why that same
address works for it.

Three failures, three different causes:

| Image | kernel address | aligned? | result |
|---|---|---|---|
| `layout.img` | `0x00a00000` | yes | **powered off** - collides with U-Boot's own load address |
| `ourkernel-recovery.img` | `0x10008000` | **no** | **hangs at the boot logo** |
| this one | `0x10000000` | yes | the test |

If it boots, the alignment rule was the fault and one field fixes the artifact.


## Eighth file: a plain `rockchip_defconfig` kernel — the bisection

`handoff/bisect-defconfig.img` is the stock recovery image with our **diagnostic**
kernel replaced by a **plain `rockchip_defconfig` 6.1 kernel** (`6.1.172-nexus-defconfig`).
Stock ramdisk, stock device tree, stock command line, aligned load address.

| | |
|---|---|
| SHA-256 | `85b4241e02ce7d1083c148c6e9b6ac109d55d717b0d4d0e98bceb85834a32240` |
| Size | 100,663,296 bytes |

Why this is the next test and not another guess: every artifact-level variable has
now been excluded — the write path (stock recovery boots), the header addresses, the
2 MiB alignment rule, our device tree (stock DTB used), and our initramfs (stock
Android recovery ramdisk used). What is left is the kernel and its configuration.

| If this boots | If it does not |
|---|---|
| the **diagnostic configuration** is at fault, and it can be bisected | this tree and toolchain do not produce a kernel that runs on this board, and the kernel approach needs rethinking |

It was built with `-j4`, `EXIT=0`, `Image` 36,821,000 bytes. Write it like the others:
`recovery` row at `0x0002E800`, tick only that row.


## Ninth file: a 6.1 kernel with a 6.1 device tree

`handoff/ourdtb-recovery.img` — plain `rockchip_defconfig` kernel, **our 6.1 device
tree**, stock Android recovery ramdisk, aligned load address.

| | |
|---|---|
| SHA-256 | `f28a9b5b05c377b7118d45660814a1391e6bfbeae955e92b2733b9aaa99b84de` |
| Size | 100,663,296 bytes |

**Why this combination and not another.** Every earlier attempt changed two things at
once, which is why three failures produced two different symptoms and no conclusion:

| Image | kernel tree | device tree | result |
|---|---|---|---|
| `layout.img` | 6.1 diagnostic | **ours** | powered off (kernel at `0xa00000`, where U-Boot lives) |
| `ourkernel-recovery.img` | 6.1 diagnostic | stock | hangs |
| `bisect-defconfig.img` | 6.1 defconfig | stock | hangs |
| this one | 6.1 defconfig | **ours** | the test |

The stock 4.19 device tree is the common factor in both hangs. A 6.1 kernel may need
bindings that tree does not carry. This is the first artifact that pairs a 6.1 kernel
with a 6.1 tree at a safe aligned address, so a boot or a hang now means something
specific.


## Tenth file: a kernel under 32 MiB — testing a size limit

`handoff/smallkernel-recovery.img` — an existing minimal 6.1 kernel (**17,813,512
bytes**) in the stock recovery shell, aligned address, stock ramdisk, stock DTB.

| | |
|---|---|
| SHA-256 | `337a5d39dafba7cddd287d7da1663cb0fca405920130917c6feabb4349e93e2a` |
| Size | 100,663,296 bytes |

**The pattern that prompted it:**

| Kernel | Size | Boots? |
|---|---|---|
| stock 4.19 | **29.9 MiB** | yes |
| our diagnostic 6.1 | 34.2 MiB | no |
| our defconfig 6.1 | 35.1 MiB | no |
| this one | **17.0 MiB** | the test |

Every kernel that boots is under 32 MiB; every kernel that fails is over it, by
2–3 MiB. `0x02000000` is 32 MiB and the loader has a documented 2 MiB rounding step,
so a size ceiling is a plausible explanation that has never been ruled out.

**How to read the result.** This kernel is deliberately minimal and will not run the
Android recovery userspace, so a recovery UI is *not* expected. What matters is
whether the box behaves **differently from the hang**: a panic, a reset, or any
change means the kernel was executed and size was the blocker. Exactly the same
motionless logo, again, means size is not the answer.


## Eleventh file: our kernel with our device tree in BOTH places

`handoff/final61-recovery.img`

| | |
|---|---|
| SHA-256 | `b9f73996c19194f80f49f5403889ff3ccc3ccd980f7e10caf263471e8f570947` |
| Size | 100,663,296 bytes |

**Why this one is different.** A v2 boot image stores the device tree in two places:
the `second` section (a Rockchip resource image, entry `rk-kernel.dtb`) and the v2
`dtb` block at `dtb_addr`. On this unit both held the **identical 108,583-byte 4.19
tree**. So `ourdtb-recovery.img`, which replaced only `second`, left the v2 `dtb`
field pointing at the stock tree - and if the loader reads that field, our 6.1 tree
was never loaded at all.

This image puts our 158,519-byte 6.1 tree in **both** places, so it cannot be
bypassed, and drops the DTBO entirely (the stock `boot` image carries none either).

| component | value |
|---|---|
| kernel | our diagnostic Image, 35,823,624 bytes at `0x10000000` |
| second | rebuilt resource, 5,691,392 bytes: our tree + the stock logos, all SHA-1s valid |
| v2 dtb | the same 158,519-byte tree, `dtb_size` 158519 |
| dtbo | none (`dtbo_size` 0, `dtbo_offset` 0) |
| ramdisk | stock Android recovery, unchanged |
| addresses | stock except the kernel's |

Verified before shipping: same tree in both places, resource hash valid, `dtb_size`
equals the FDT's own totalsize.

**How to read the result.** A boot means the device tree was the fault. A hang means
it is genuinely exonerated this time, because it could not be bypassed.

## Verify after downloading

```sh
sha256sum handoff/layout.img
```

It must print the value in the table above. If it does not, the copy is damaged and
must not be booted.

## Why this is on a branch instead of main

Binary artifacts are deliberately not tracked on the project branches; `tests/build/
run_static_checks.sh` fails if one is committed. This branch carries it anyway, with
CI skipped, because getting the operator an unverified substitute would be worse than
a throwaway branch. Delete the branch once the transfer is done.
