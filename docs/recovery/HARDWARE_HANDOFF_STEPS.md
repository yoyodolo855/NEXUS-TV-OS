# Hardware handoff: exact step-by-step (X88 Pro 20, RK3566)

**Status: procedure only. NOT executed, NOT authorized by this document.**
This is the concrete checklist for one deliberate RAM-only diagnostic boot
through the stock U-Boot fastboot handler. Every step below has been grounded
in evidence collected read-only from this unit (see the citation per step).
No step writes a partition.

Read [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md) first; it defines the six
gates that must all close. This page assumes gates 1–2 are closed and focuses
on the physical actions for gates 3–5.

See also [CABLE_RAM_BOOT_PROCEDURE.md](CABLE_RAM_BOOT_PROCEDURE.md) for the
route analysis and the full DO-NOT list.

---

## 0. What has to be true before you start

| Prerequisite | How we know / status |
|---|---|
| A PC with a USB-A port and `fastboot` installed (Android platform-tools) | Operator provides |
| A **data** USB-A ↔ USB-A cable (or C-to-A) that fits the box's OTG port | Port is **INFERRED** to be the OTG/MaskROM port; confirm physically |
| The box reachable over ADB now (so you can read pstore after it returns) | `adb connect 192.168.1.173:5555` works |
| The exact artifact hashes recorded | `layout.img` SHA-256 `5b25daf7…` (relocated pack, see §2) |
| Owner sign-off on placement | **You are giving this by choosing to run §4** |
| BCB clean | Checked in §1 |

If any row is missing, stop.

---

## 1. Pre-flight (read-only, run from your PC while the box is in Android)

```bash
adb -s 192.168.1.173:5555 root
adb -s 192.168.1.173:5555 shell 'getprop ro.boot.bootreason; getprop ro.bootmode'
# expect: bootreason is anything; bootmode = normal

# BCB must be all-zero (32 bytes at misc+0x4000):
adb -s 192.168.1.173:5555 shell 'dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null' | xxd
# expect 32 x "00"

# Record the partition hashes to compare afterwards:
adb -s 192.168.1.173:5555 shell 'sha256sum /dev/block/by-name/boot /dev/block/by-name/uboot /dev/block/by-name/misc' | tee before-hashes.txt
```

Save `before-hashes.txt`. If the BCB is not zero, **stop** and escalate — do
not "clear" it.

---

## 2. Prepare the artifact on a build host (already done; re-verify the hash)

The diagnostic image set is produced by the first entry in
[RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md) and packed with the relocated
placement:

```bash
# On the Linux build host (VM), from the repo root:
bash scripts/build/boot-layout-lab.sh \
  "$HOME/nexus/kernel-hk-a14" \
  "$STAGE/diag/arch/arm64/boot/Image" \
  "$STAGE/ram/ramdisk.cpio.gz" \
  "$HOME/nexus/work/handoff" original relocated
```

Expected output ends `LAYOUT_ONLY_DONE` and `$HOME/nexus/work/handoff/`
contains `layout.img`, `resource.img`, `rk-kernel.dtb`, `SHA256SUMS`.

**Verify before moving the file to the PC:**

```bash
cd "$HOME/nexus/work/handoff"
sha256sum -c SHA256SUMS
python3 -I -B ../../NEXUS-TV-OS/scripts/build/check-boot-memory.py layout.img
# expect the last line: PACKED PLACEMENT CLEAN ... and exit code 0
```

Copy **only** `layout.img` to the PC (it is self-contained: kernel + ramdisk +
RSCE `second` + DTB all inside one Android v2 image).

Current reference hashes (relocated profile):
- `layout.img` 36,411,392 B → `5b25daf737fbf30f1d66865ad098a7861f7bcb0bfc80ccc799315a5799849517`
- declared loads: kernel `0x14000000`, ramdisk `0x1a000000`, second `0x1b000000`, dtb `0x1c000000`

If your rebuilt hash differs, that is fine **only** if `SHA256SUMS` and the
`check-boot-memory.py` verdict both match your new file. Re-record them.

---

## 3. Enter U-Boot fastboot (mode change — the one irreversible-feeling step)

Connect the USB-A↔A cable to the PC and the box **first**. Then, from the PC:

```bash
adb -s 192.168.1.173:5555 reboot bootloader
```

What happens:
- ADB dies immediately. That is expected and is why nothing later depends on it.
- The box screen blanks or shows a bootloader logo.
- The PC should enumerate a USB device in fastboot mode.

Confirm on the PC:

```bash
fastboot devices
# expect a line like  <serial>   fastboot
```

Then capture the environment evidence (READ-only, this is the file we have been
missing):

```bash
fastboot getvar all 2>&1 | tee fastboot-getvar-all.txt
fastboot getvar product
fastboot getvar version-bootloader
fastboot getvar max-download-size
fastboot getvar secure
fastboot getvar unlocked
```

**STOP conditions here:**
- `fastboot devices` shows nothing after 30 s → the box is not in U-Boot
  fastboot (maybe RockUSB/MaskROM). Unplug, long-press power to return to
  Android, and report. Do **not** enter MaskROM.
- `getvar` reports `secure: yes` and `unlocked: no` **and** the `boot` command
  later refuses → stop; do not disable verification.

---

## 4. The boot itself (RAM-only; nothing is written)

Transfer size check first:

```bash
ls -l layout.img          # 36,411,392 bytes
# compare to max-download-size from step 3; it must be larger.
```

Then:

```bash
fastboot boot layout.img
```

What you will see:
```
Sending 'boot.img' (35558 KB)              OKAY [  x.xxx s]
Booting                                    OKAY [  0.00x s]
Finished. Total time: x.xxx s
```

**Critical: `OKAY` does NOT mean Linux ran.** The reference U-Boot acknowledges
the transfer before `do_bootm`. Do not conclude anything from it.

---

## 5. Observe the result (three possible outcomes)

### Outcome A — the box hangs / black screen
Most likely if the relocated addresses are rejected. Leave it 60 s, then hold
the power button until it powers off and power it back on. It boots stock
Android from the untouched `boot` partition.

### Outcome B — it returns to Android by itself
Go straight to §6 and check pstore.

### Outcome C — you have a serial console (best case)
If you ever attach UART2 at 1,500,000 8N1, you would see the kernel banner and
`NEXUS_DIAG: PID=1 … / IDLE` directly. Without it, rely on §6.

---

## 6. Post-run verification (from the PC, once Android is back)

```bash
adb connect 192.168.1.173:5555
adb -s 192.168.1.173:5555 root
adb -s 192.168.1.173:5555 shell 'ls -la /sys/fs/pstore/'
```

Two evidence paths:

**6a. Did our kernel run?** Look for the banner:
```bash
adb -s 192.168.1.173:5555 shell 'grep -aF "Linux version 6.1.172-nexus-diagnostic" /sys/fs/pstore/console-ramoops-0'
adb -s 192.168.1.173:5555 shell 'grep -a NEXUS_DIAG /sys/fs/pstore/console-ramoops-0 /sys/fs/pstore/pmsg-ramoops-0'
```
Note: today's init writes to stdout, not kmsg, so these may be absent even on
success — that limitation is being fixed (see `init-proposal.md`).

**6b. Did anything persistent change?**
```bash
adb -s 192.168.1.173:5555 shell 'sha256sum /dev/block/by-name/boot /dev/block/by-name/uboot /dev/block/by-name/misc' | tee after-hashes.txt
diff before-hashes.txt after-hashes.txt
adb -s 192.168.1.173:5555 shell 'dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null' | xxd
# BCB must still be 32 x "00"
```

Then pull the ramoops files for the record:
```bash
adb -s 192.168.1.173:5555 pull /sys/fs/pstore/console-ramoops-0 ./
adb -s 192.168.1.173:5555 pull /sys/fs/pstore/pmsg-ramoops-0 ./
```

---

## 7. Rollback and "what if it went wrong"

| Symptom | Action |
|---|---|
| Booted, nothing changed | Done. Nothing to roll back. |
| BCB has `boot-fastboot`/`boot-recovery` after two normal boots | Stop, escalate. Do not hand-clear `misc`. |
| Box stuck on a logo | Hold power 10 s, power on. Stock `boot` is untouched. |
| Box will not return to Android after 3 power cycles | Stop all work; use the documented MaskROM recovery (NOT part of this procedure). |

**Never** use `fastboot flash`, `fastboot erase`, `fastboot oem`, or
`fastboot flashing` as part of this procedure or its rollback. Persisted
changes (MAC, RPMB counters) cannot be rolled back and are listed as unknowns.

---

## 8. What this procedure cannot promise

- It cannot promise `boot` is compiled into this U-Boot build. Only
  `getvar`/strings evidence exists so far; a failed `boot` command is a clean
  failure, not a brick.
- It cannot promise the loader honors the header's relocated addresses. That
  is exactly what the audit in `docs/recovery/` is trying to settle offline.
- It cannot promise pstore will capture our init output today.

Each of those is a reason to fix it **before** the run, not during it.
