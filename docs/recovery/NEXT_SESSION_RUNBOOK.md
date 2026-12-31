# Next session at the box

> **Status as of 2026-12-31: this page is partly superseded. Read this block first.**
>
> What changed since it was written on 2026-12-29:
>
> - **The image header's `kernel_addr` is ignored.** The loader places the kernel at
>   `0x00a00000` from `kernel_addr_r`. Anything here that reasons about that field is moot.
> - **The `misc` trap is avoidable.** `python3 scripts/flash/box-test.py --clear-misc
>   --device HOST:PORT` zeroes the boot command from a running system, so Loader mode is no
>   longer needed to undo a failed test.
> - **Writes are one command now.** `scripts/flash/box-test.py` verifies locally, pushes,
>   verifies on the device, writes, reads back, verifies again, and optionally triggers.
>   The hand-typed sequence below is kept only as historical detail.
> - **The diagnostic profile builds.** A fresh rebuild from the merged fragments on
>   2026-12-31 finished with exit 0, zero errors, Image 35,823,624 bytes, and a `.config`
>   byte-identical to the documented `afe3d2f06d…`. Both vendor drivers labelled
>   "do not compile" in an earlier note compile and link; that note came from a
>   corrupted reused build directory and is retracted (see `BUILD_HISTORY.md`).
> - **Two out-of-band instruments exist**: the [serial console](SERIAL_CONSOLE.md), and the
>   [status-LED progress channel](KERNEL_PROGRESS_CHANNEL.md), which needs no hardware.
>
> **When you are back at the unit, in order:**
>
> 1. Serial: capture an ordinary boot first, as the control. If that produces nothing, stop
>    — the capture path is wrong and every later result would be uninterpretable.
> 2. Capture one 6.1 image. The question is only whether the log shows U-Boot then nothing,
>    or U-Boot then kernel messages.
> 3. If no adapter yet: boot the LED-marked kernel and watch the `work-led`. Lit means the
>    CPU executed our code.
> 4. After any failure, `--clear-misc` before powering on, so the unit returns to Android.

## Historical procedure, 2026-12-29 (kept for detail)


**Written 2026-12-29. Nothing here has been run.** Read
[EVIDENCE_LOG.md](EVIDENCE_LOG.md) 2026-12-29 first: the previous attempt left a
`boot-recovery` command in `misc` and trapped the unit, because the diagnostic
kernel cannot clear it (no `CONFIG_MMC_BLOCK`, so no block device exists inside the
initramfs).

## What this cycle answers

One question: **does the diagnostic kernel reach PID 1 when it is started from a
partition, rather than from RAM?**

- If it does, pstore will hold `console-ramoops-0` with a `NEXUS_DIAG` line, and
  Phase 4 has its first hardware evidence.
- If it does not, the kernel itself does not start on this board, and the next work
  is the kernel rather than the transport.

The previous attempt could not answer it, because the write was never read back and
the unit then trapped itself.

## Files, from the `handoff-20261228` branch

| File | Bytes | SHA-256 (first 8) | Purpose |
|---|---|---|---|
| `layout.img` | 36,413,440 | `e220db6e` | the diagnostic image |
| `misc-clean.img` | 4,194,304 | `bb9f8df6` | clears the boot command |
| `misc-boot-recovery.img` | 4,194,304 | `02852d21` | arms `boot-recovery` |
| `recovery-stock.img` | 100,663,296 | `9304fc42` | puts stock recovery back |

The two `misc` images differ in exactly 13 bytes — the `boot-recovery` string at
offset 16384 — so they are each other's exact inverse.

## The cycle

Order matters. Everything is done in Loader mode in one session, so the unit can
never trap itself.

**1. Loader mode.** Power off, hold reset, connect USB to the port beside it,
release. RKDevTool reports **LOADER**.

**2. Write `recovery`** — row `recovery`, address `0x0002E800`, file
`handoff\layout.img`, tick only that row.

> Record the log: the byte count and the final status. This is the read-back
> substitute — the previous attempt had no such record and could not be trusted.

**3. Write `misc`** — row `misc`, address `0x00008000`, file
`handoff\misc-boot-recovery.img`, tick only that row.

This arms the command, so the next power-on goes straight to recovery without any
ADB, and it works even if the kernel hangs.

**4. Unplug USB. Power on. Start a timer.**

Watch the screen and note the time:

| Observation | Meaning |
|---|---|
| Reboots by itself at about 60 s | **init ran** and panicked as designed. pstore will have the log |
| Reboots by itself, repeatedly | same, and it is looping through recovery because the command is still armed |
| Sits on the logo past 4 minutes | the kernel did not reach init |
| Nothing at all, no logo | earlier failure than either |

**5. Loader mode again. Write `misc`** = `handoff\misc-clean.img`, address
`0x00008000`, tick only that row. This disarms the command.

**6. Power on.** Android should boot normally.

**7. Read the log.** With the unit on Wi-Fi:

```sh
adb connect <box-ip>:5555
adb shell "ls -la /sys/fs/pstore/"
adb shell "cat /sys/fs/pstore/console-ramoops-0" > console-ramoops-0.txt
```

**8. Restore stock recovery** — row `recovery`, address `0x0002E800`, file
`handoff\recovery-stock.img`, tick only that row.

## Stop conditions

- **Step 2 reports anything other than success:** stop. Do not arm `misc`, because
  there would be nothing valid to boot.
- **Step 4 shows nothing at all and the box does not respond to power:** hold reset
  to reach MaskROM, then write `misc-clean.img` with the loader from
  `handoff\loader.bin` (`LoaderToDDR`, never the persistent `Loader` write).
- **Never tick** `uboot` (`0x4000`), `trust` (`0x6000`) or `boot` (`0xc800`).

## If the kernel does reach init

Then the next questions are the ones the diagnostic already answers: the tree tag,
the proof block, and whether the panic was the announced one. `tools/nexus-pstore`
prints all of it in one line.

## If it does not

The candidates are, in order: the DTB we pass as `second`, the console/FIQ
initialisation, and the kernel configuration. The memory map, PSCI, the ARMv8
timer and GICv3 were compared against the live tree on 2026-12-29 and **match**,
so the DTB's most load-bearing parts are already ruled out.

## One-command test loop

`scripts/flash/box-test.py` replaces the hand-typed sequence. It verifies the image
locally, pushes it, verifies the hash **on the device**, writes the partition, reads it
back and verifies again, and only then can trigger. Any mismatch stops the run before the
next step.

```sh
# check reachability and partition size without writing anything
python3 scripts/flash/box-test.py IMAGE --sha256 <sha256> --device HOST:PORT --dry-run

# write and verify, do not boot it yet
python3 scripts/flash/box-test.py IMAGE --sha256 <sha256> --device HOST:PORT

# write, verify, boot it, and wait for the unit to return
python3 scripts/flash/box-test.py IMAGE --sha256 <sha256> --device HOST:PORT --trigger

# clear the Android boot command so the next power-on goes to Android
python3 scripts/flash/box-test.py --clear-misc --device HOST:PORT
```

Exit codes: **0** verified (and returned), **1** a verification step failed, **2** usage or
device unreachable, **3** written and triggered but the unit did not come back.

`--trigger` reports the uptime before and after, and only counts as returned when the
uptime is **lower**, because adb keeps answering for several seconds during shutdown and
a plain reachability poll would score the old boot as a success.

## The hard limit, stated once

**No script can recover a unit that stops responding.** When a test image fails, the box
is unreachable on every interface and the only recovery is a physical power cycle. That is
why the loop still needs a person at the unit, and no amount of host automation changes it.

Removing that dependency needs hardware, not software:

| Option | Effect |
|---|---|
| **Smart plug / relay on the 12 V supply** | power cycle remotely; then `--clear-misc` over adb recovers the unit unattended |
| **USB-TTL on UART2 `0xfe660000` at 1,500,000 8N1** | not just power, but the boot log that says *why* it failed |
| Neither | every failed test costs one power cycle and one Loader-mode `misc` clear by hand |

The second option is the one that pays for itself, because it removes the guessing rather
than the button pressing.
