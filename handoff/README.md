# Handoff artifacts — current test files

**Throwaway branch. Not part of the project. Do not merge this branch.**

Updated 2027-01-01. Older files still in `handoff/` are kept only for provenance and are
**superseded** — several predate the DTBO-offset fix or carry no DTBO at all. Do not
flash them. The two current files are below.

## 1. `handoff/led1.img` — primary next test

| | |
|---|---|
| Size | 100,663,296 bytes (whole 96 MiB recovery partition) |
| SHA-256 | `5be656715c69ab390942f6a39993bdbefadd7bfa136e0fef148a8eb9fab8ab53` |
| Kernel | our 6.1 `rockchip_defconfig` kernel with the LED boot marker, 36,821,000 bytes |
| Rest | stock recovery ramdisk, stock DTB, stock resource, valid DTBO at `0x4d11800`, `kernel_addr 0x10000000` |

The marker writes to `work-led` (GPIO `0xfdd60000`, pin 19) at `primary_entry`, before
any console or driver runs. The image is stock recovery with only the kernel replaced.

**What to observe.** Power on through recovery and watch `work-led`:

- **Lit** — the CPU executed our 6.1 kernel. It may still hang, panic or power off
  afterwards; the LED stays lit, so that outcome is a kernel/debug problem, not a
  loader hand-off problem.
- **Dark** — the hand-off never reached our kernel code.

No serial adapter is needed for this one test. Verified with `nexus-boot-verify`
(10/10 checks).

**Writing it.** From running Android with root over adb:

```sh
adb push led1.img /data/local/tmp/
adb shell su -c "dd if=/data/local/tmp/led1.img of=/dev/block/by-name/recovery bs=1048576"
adb shell sync
adb reboot recovery
```

It is also the `recovery` row in RKDevTool, address `0x0002E800`; tick only that row.
Never write `uboot`, `trust` or `boot`. After a failed recovery test, clear the boot
command before powering on again (`scripts/flash/box-test.py --clear-misc`, or write
`misc-clean.img` to `misc` at `0x00008000`).

## 2. `handoff/diag-fixed.img` — prepared diagnostic image (not yet queued)

| | |
|---|---|
| Size | 100,663,296 bytes (whole 96 MiB recovery partition) |
| SHA-256 | `144812e4e03429b68712ab230d544655f136884a3279b8505c0a8a0297ea20eb` |
| Kernel | script-built diagnostic Image, 35,823,624 bytes, `6.1.172-nexus-diagnostic`, SHA-256 `f7194f98170508ae2b6cf05be8e7f8f873d8c9ccc0b48cf27cf99ee0f2db1667` |
| Ramdisk | diagnostic initramfs, 264,723 bytes, SHA-256 `f9e4aaa640dac63a59e4b11ccb9461f78477cf9972d0ce491ca18df18f1e4df8` |
| DTB / resource | our 6.1 tree in both places, SHA-256 `71ebb9b3621a9517ef98ff73dff4889879c14d8c41be0ad207cecaca30b40ef0` / `9221e572d389e0b02d17ecbe2e03fd7fba42069c19c26f92a20d258ac3f3f9c0` |
| DTBO | stock 623 bytes, offset `0x2293000`, magic `0xd7b7ab1e` |

Stock recovery base with the components above and a diagnostic command line appended
(`earlycon=uart8250,mmio32,0xfe660000 rdinit=/init panic=5 reboot=panic_warm`).
Verified with `nexus-boot-verify` (10/10 checks) and its kernel+ramdisk pass the QEMU
virt smoke test. Not for the LED test; keep it for a serial-backed attempt.

## 3. `handoff/recovery-stock.img` — rollback

| | |
|---|---|
| Size | 100,663,296 bytes |
| SHA-256 | `9304fc42b95d17d47f10e4dcb3f885d0f876227a6a25916f830397c8d05caa51` |

Original `recovery` partition from the verified backup. Write it to the `recovery` row
(`0x0002E800`) or the same `dd` path to restore stock recovery.

## Verify after downloading

```sh
sha256sum handoff/led1.img handoff/diag-fixed.img handoff/recovery-stock.img
```

If any digest differs, the copy is damaged and must not be written.

## Why this is on a branch

Binary artifacts are deliberately not tracked on project branches;
`tests/build/run_static_checks.sh` fails if one is committed. This branch exists only
to move files from the build host to the operator's PC, with CI skipped. Delete the
branch once no longer needed.
