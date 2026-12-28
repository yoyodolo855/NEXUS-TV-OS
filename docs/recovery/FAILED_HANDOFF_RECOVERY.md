# Failed handoff recovery — operator decision branches

**Status: DRAFT · operator procedure · NOT TESTED · 2026-12-26.** No branch below
has been exercised on this unit. The page exists so that a human in front of the
board, after a RAM-boot attempt that did not go as planned, has one ordered set of
checks to run instead of improvising. It authorizes nothing and writes nothing.

It does not restate the loader evidence, the gate definitions or the backup
records. Those are recorded once, elsewhere:

- [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md) — authoritative T13 status, six
  gates, measured loader facts, what a handoff requires.
- [CABLE_RAM_BOOT_PROCEDURE.md](CABLE_RAM_BOOT_PROCEDURE.md) — the two candidate
  routes, the DO-NOT list (§5) and the rollback notes (A.5, B.4).
- [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md) — pstore channels, markers, limits.
- [BACKUP_RECORD.md](BACKUP_RECORD.md) — what was backed up and what was tested.
- [RESTORE_STOCK_FIRMWARE.md](RESTORE_STOCK_FIRMWARE.md) — current restore state.
- [LOADER_DECISION_TREE.md](LOADER_DECISION_TREE.md) — §5 abort criteria and §6
  post-run verification, which this page extends for the case where the board
  does not return.
- [Engineering policy](../project/ENGINEERING_POLICY.md) — command classes.

Evidence classes are those of [the documentation index](../README.md):
**CONFIRMED**, **INFERRED**, **NOT TESTED**. A claim marked NOT TESTED is a
procedure that has been written but not performed, and the page says what
evidence would be needed to promote it.

**This page is not a rollback plan that has been proven.** The only restore
operation ever tested on this unit is a write-back of `misc`, on 2026-12-22
(**CONFIRMED**, [BACKUP_RECORD.md § Restore test](BACKUP_RECORD.md#restore-test-2026-12-22-pass)).
Every other recovery path here is either untested or does not exist.

---

## Before you start — one-page checklist

Tick every line **before** the handoff begins, not after it fails. A box that is
missing an item on this list should not be risked.

| # | Item | Done | Class |
|---|---|---|---|
| 1 | The exact command and artifact SHA-256 for this run are recorded in the maintainer approval | ☐ | n/a |
| 2 | [CABLE_RAM_BOOT_PROCEDURE.md §1 P1–P6](CABLE_RAM_BOOT_PROCEDURE.md#1-preconditions-common-to-both-routes) all hold, re-verified today | ☐ | READ |
| 3 | `DEVICE_ADB` is set to the current `host:5555` and `adb devices` lists exactly that box | ☐ | CONFIRMED method |
| 4 | **Before-hashes are recorded** (see §3.4): `boot`, `uboot`, `vbmeta`, `misc`, `recovery`, `dtbo` | ☐ | CONFIRMED method |
| 5 | The **before** BCB at `misc+0x4000` was captured and is 32 zero bytes | ☐ | CONFIRMED method, live value CONFIRMED for 2026-12-25 only |
| 6 | The backup manifest was re-validated offline against the recorded digests (see §3.5) | ☐ | CONFIRMED method |
| 7 | A PC with `adb`, `fastboot` and `rkdeveloptool` is present and stays present for the whole run | ☐ | tools present, use NOT TESTED |
| 8 | The **normal USB 2.0 port** (the OTG controller `fcc00000`) is identified and reachable with a data cable | ☐ | port mapping CONFIRMED for ADB, MaskROM use INFERRED |
| 9 | The reset button next to the LAN port is physically located | ☐ | REPORTED, function INFERRED |
| 10 | The loader package that would be used for last-resort (§7) is identified, pinned by SHA-256, on that PC | ☐ | **open — see §7.2** |
| 11 | A serial/UART capture route exists, or it is accepted in writing that there will be **no** console output from a failed diagnostic run | ☐ | **no route exists today — see §10** |
| 12 | The operator knows the **power-cycle limit** (§4.3) and the point at which to stop (§4.4) | ☐ | this page |
| 13 | The operator has read §8 and accepts, in writing, the risks that cannot be measured | ☐ | this page |
| 14 | A **warm** reset is available (ADB `reboot`, or a reset button that does a warm reset) — see §2.2 | ☐ | warm reboot CONFIRMED, button semantics NOT TESTED |
| 15 | The private evidence folder for this run exists; its path is recorded | ☐ | n/a |

If any of items 4, 5, 7, 8, 10 or 13 cannot be ticked, **do not start**. Items
2, 6, 12, 14 and 15 are hard stops too; items 9, 11 can be waived only with the
waiver recorded against this run.

---

## 0. How to use this page

1. Read the **symptom** you are looking at.
2. Follow **only** that branch. Do not mix branches.
3. Every branch starts with the same three preservation steps (§2). Do them
   first, in order, even if they look unnecessary.
4. When a branch says **STOP**, stop. Do not continue to another branch to "see
   what happens". A second unapproved action destroys the evidence the first one
   left.

Branch index:

| # | Symptom | Section | Ends in |
|---|---|---|---|
| 1 | Screen black, no response | [§1](#1-symptom-black-screen-no-response) | power cycle, then §3 |
| 2 | Boots back to Android normally | [§3](#3-symptom-boots-back-to-android-normally) | verdict: did anything persist |
| 3 | Stuck on a logo or boot loop | [§4](#4-symptom-stuck-on-a-logo-or-a-boot-loop) | bounded retries, then §7 |
| 4 | Enters recovery or an unrequested mode | [§5](#5-symptom-enters-recovery-or-a-mode-the-operator-did-not-ask-for) | STOP and escalate |
| 5 | ADB returns, but the box is wrong | [§6](#6-symptom-adb-returns-but-the-box-is-wrong) | verify against backup before concluding |
| 6 | Will not return to Android after N cycles | [§7](#7-symptom-will-not-return-to-android-after-n-power-cycles) | last resort (MaskROM), or accepted loss |
| 7 | What is not recoverable | [§8](#8-what-is-not-recoverable-and-must-be-accepted-in-advance) | reference |

§2 is the common prefix for every branch except §1 itself; §8 gives the verdicts
a run may be recorded with, and §9 and §10 are the reference material.

---

## 1. Symptom: black screen, no response

This is the common case and the least informative one. The screen is black, the
box does not respond to the remote, and ADB may or may not answer. Nothing about
this symptom says **why** the attempt failed; it only starts the diagnostic
sequence below.

### 1.0 Hold power for 10 s, then power on

1. **Hold the power button for 10 seconds.** On Android TV boxes this is the
   documented way to force an off. Whether it is a hardware off, a software
   shutdown or a reset on this board is **NOT TESTED**; record which button was
   used and what the LED did. The 10 s figure is a procedure convention, not a
   measured value for this unit.
2. **Release, confirm the LED is off**, wait ten seconds.
3. **Press power once** and do not touch the board again.

If the box comes up as Android, go to §3. If it shows a logo and stays there, go
to §4. If it shows a menu or a prompt of any kind, go to §5. If it stays dark,
continue below.

### 1.1 Check, in this order

Order matters: each check costs little and eliminates a whole class of cause
before the next one is tried. Do them in sequence and stop at the first that
answers.

| Order | Check | How | What it tells you |
|---|---|---|---|
| 1 | **Power** | Is the supply connected, and is the LED on at all? Swap to the original supply if there is any doubt | A dead supply looks exactly like a brick. This is the cheapest cause to eliminate and is **NOT TESTED** as a falsification on this unit |
| 2 | **Screen versus box** | Does the remote/side button change anything? Does the TV show "no signal", or the box's own output? | A box that is alive but not driving HDMI looks the same in a dark room. `lsusb` from the PC separates the two |
| 3 | **USB presence** | `lsusb \| grep -i 2207` on the PC | No device at all means the loader did not reach USB; a `2207:` device means some Rockchip endpoint is up |
| 4 | **ADB over the network** | `adb devices`, then `adb -s "$DEVICE_ADB" shell 'cat /proc/version'` | If ADB answers with a `4.19.172` kernel, Android is running and the problem is display, not boot. Go to §3 |
| 5 | **ADB over USB** | Only if a USB cable is already attached and `adb devices` shows a USB serial | Gives the system a second chance to answer if Wi-Fi is down. `adb` over USB was never validated on this unit; **NOT TESTED** |
| 6 | **Mesh/route to the box** | `ping -c 3 <host>` for the last known address | A changed DHCP lease makes a healthy box look dead. Expected on this setup (**CONFIRMED**, [LIVE_HARDWARE_STATE.md § Reconnect note](LIVE_HARDWARE_STATE.md#reconnect-note-2026-12-25)) |

### 1.2 Then choose

| Outcome | Branch |
|---|---|
| Android answers on ADB, screen still black | §3 (collect evidence before judging the screen) |
| Logo shown, never advances | §4 |
| Menu, prompt or unrequested screen | §5 |
| ADB answers but the system is not the one expected | §6 |
| Nothing at all, after the §4.3 cycles | §7 |

Whether the power button and the LED behave as this table assumes is **NOT
TESTED** on this unit. Evidence that would close it: one recorded observation of
a 10 s hold and a power-on, with the LED state and the resulting screen.

---

## 2. Do this first, in every branch

### 2.1 Preserve what is in front of you

| # | Action | Why |
|---|---|---|
| 2.1.1 | Photograph or record exactly what the screen shows, including a dark or frozen screen, and the time | The screen state is the only evidence of which boot stage was reached when there is no serial console |
| 2.1.2 | Note whether the PC still enumerates the board: `lsusb \| grep -i 2207` | `2207:350a` is the RK3566 RockUSB/MaskROM ID ([SOURCES.md](../research/SOURCES.md), **CONFIRMED** for the ID; what a given PID implies for this board is **INFERRED**) |
| 2.1.3 | Do **not** unplug power yet if the board may still be running the diagnostic kernel (see §2.2) | A cold power cycle loses the ramoops record (**cold persistence NOT TESTED**) |
| 2.1.4 | Do **not** press any other button, do not hold reset, do not connect a different cable | Each of these is a mode change that may write the BCB or start an unintended boot |

### 2.2 Warm reset before cold power

The one validated way to keep the log of the failed run is a **warm** reboot: the
ramoops console record of the previous boot was captured end to end after a clean
warm reboot on 2026-12-25 (**CONFIRMED**,
[BOOT_LOG_CAPTURE.md § Live validation](BOOT_LOG_CAPTURE.md#live-validation-2026-12-25--pass)).
Cold power-cycle persistence is **NOT TESTED** and must not be relied upon.

A warm-reset route exists only if the booted system can be asked to reset. When
the board is stuck and ADB is absent, the only reset available on this hardware
is a **power cycle**, which is cold. That is a real and unavoidable evidence
loss; record it.

A reset button exists next to the LAN port
([HARDWARE_INVENTORY.md](../hardware/HARDWARE_INVENTORY.md)). Whether it is a
warm reset, a power reset, or a MaskROM/recovery key is **REPORTED/INFERRED and
NOT TESTED**; treat its effect as unknown on first use.

### 2.3 Save the evidence as soon as ADB comes back

Once any branch reaches a booted Android, before anything else:

```bash
adb -s "$DEVICE_ADB" shell 'ls -la /sys/fs/pstore/'
adb -s "$DEVICE_ADB" pull /sys/fs/pstore/console-ramoops-0 ./
adb -s "$DEVICE_ADB" pull /sys/fs/pstore/pmsg-ramoops-0 ./
adb -s "$DEVICE_ADB" shell 'dmesg' > dmesg-after.txt
```

Pstore files are readable as shell (group `log`); block-device reads need root
(**CONFIRMED**, [LIVE_HARDWARE_STATE.md](../recovery/LIVE_HARDWARE_STATE.md)).
Copy these three files out of the device immediately: the next reboot overwrites
the ramoops record.

---

## 3. Symptom: boots back to Android normally

This is the **good failure**. The board came back on its own, from the unchanged
stock `boot` partition. Nothing here may be assumed to have persisted nothing;
the branch produces evidence, not comfort.

### 3.1 Read pstore first

```bash
adb -s "$DEVICE_ADB" shell 'ls -la /sys/fs/pstore/'
adb -s "$DEVICE_ADB" shell 'grep -aF "Linux version 6.1.172-nexus-diagnostic" /sys/fs/pstore/console-ramoops-0'
adb -s "$DEVICE_ADB" shell 'grep -aF "NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC" /sys/fs/pstore/console-ramoops-0'
adb -s "$DEVICE_ADB" shell 'grep -aF "NEXUS_DIAG: IDLE" /sys/fs/pstore/console-ramoops-0'
adb -s "$DEVICE_ADB" shell 'grep -aF "NEXUS_DIAG_PROOF_BEGIN" /sys/fs/pstore/console-ramoops-0'
adb -s "$DEVICE_ADB" shell 'grep -aF "NEXUS_DIAG_PROOF_END" /sys/fs/pstore/console-ramoops-0'
adb -s "$DEVICE_ADB" shell 'grep -aF "NEXUS_DIAG_PMSG_MARKER_6_1" /sys/fs/pstore/pmsg-ramoops-0'
```

Read the result with the marker table, not with intuition
([BOOT_LOG_CAPTURE.md § marker table](BOOT_LOG_CAPTURE.md#diagnostic-kernel-config-additions),
[LOADER_DECISION_TREE.md §6.1](LOADER_DECISION_TREE.md#61-markers-in-console-ramoops-0)):

| pstore contents | Reading | Class |
|---|---|---|
| No `console-ramoops-0` at all | Either ramoops was not written, or the record was overwritten by the return boot. **Ambiguous.** Do not conclude the diagnostic kernel did not run | limitation **CONFIRMED** (cold persistence NOT TESTED) |
| `console-ramoops-0` holds only a 4.19 stock boot | The recorded boot is the stock one; the diagnostic kernel left no console record on this channel | INFERRED |
| A 6.1 banner but no `NEXUS_DIAG: PID=1` | The kernel began; the ramdisk did not reach PID 1 | markers **CONFIRMED** as strings, this state **NOT TESTED** |
| `NEXUS_DIAG: IDLE` and both `PROOF_BEGIN/END` present | The diagnostic kernel ran this init to its idle loop. The handoff, if this was a handoff, worked | markers **CONFIRMED**, hardware occurrence **NOT TESTED** |
| `NEXUS_DIAG_FDT` / `NEXUS_DIAG_DT` disagree with the pinned tree | A different DTB was passed. This is abort criterion 7 | **NOT TESTED** in practice |

A missing pmsg marker alone proves nothing: `/dev/pmsg0` has a dynamic major and
exists only with devtmpfs and a live ramoops backend (**CONFIRMED** limit).

### 3.2 Re-check the BCB at `misc+0x4000`

Needs root for block reads (**CONFIRMED**):

```bash
adb -s "$DEVICE_ADB" root
adb -s "$DEVICE_ADB" shell 'dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null' | xxd | head -2
```

`skip=32` is `32 × 512 = 0x4000`. Expected first line:

```
00000000: 0000 0000 0000 0000 0000 0000 0000 0000
```

Any `boot-recovery`, `boot-fastboot` or `--wipe_all` string is a **STOP**: go to
§5. Do not clear it. A single normal boot is expected to consume and clear
`bootonce-bootloader` (**INFERRED** from the public reference source,
**NOT TESTED** for this build,
[CABLE_RAM_BOOT_PROCEDURE.md § A.5](CABLE_RAM_BOOT_PROCEDURE.md#a5-rollback-route-a)).
If the BCB is still non-zero after two normal boots, escalate; do not hand-clear.

### 3.3 Compare the partition hashes against the backup

```bash
adb -s "$DEVICE_ADB" shell 'sha256sum /dev/block/by-name/boot /dev/block/by-name/uboot /dev/block/by-name/vbmeta /dev/block/by-name/misc /dev/block/by-name/recovery /dev/block/by-name/dtbo'
```

Compare each digest against the values in
[BACKUP_RECORD.md § Hashes](BACKUP_RECORD.md#hashes-raw-uncompressed-images):

| Partition | Recorded SHA-256 |
|---|---|
| `boot` | `23819e21961248597dfd3fe99c48d5b60687dd248ec9289a4fbf16044602c33a` |
| `uboot` | `b797a2d68ee7b6ba05cde4cc382354e199cf5d9bec2456a32117a7b3f039998c` |
| `vbmeta` | `76ff77959f2451ee3838de5b2d90a0e21017345cac4f7ce56c9da7a630edc752` |
| `misc` | `c2ab93407bfab2e256943f9e3400c7a806e4b63716061d6ee1c9d6d92fd8e1ee` (backup image) |
| `recovery` | `9304fc42b95d17d47f10e4dcb3f885d0f876227a6a25916f830397c8d05caa51` |
| `dtbo` | `59b971b4300092de56164904d6a1747276eb569acfc31c09dda6569aa5c8e57d` |

Three caveats that decide how the table is read:

- **The `misc` figure above is the backup image from 2026-12-22.** The live `misc`
  diverged from it on 2026-12-22 as a result of the restore test itself: the live
  digest recorded on 2026-12-25 is
  `709be7d58cdad9db99b7503a37e44f72de0a0a48983d5a97d81b91d4b43d36a1`
  (**CONFIRMED**, [LIVE_HARDWARE_STATE.md § Backup integrity](LIVE_HARDWARE_STATE.md#backup-integrity-verified-against-live-device)).
  Compare `misc` against the **before** capture taken for this run, not against
  the backup, unless the before capture equals the backup.
- **A matching hash is not proof of non-persistence.** It is the necessary,
  insufficient check: identical hashes miss transient writes and cannot see RPMB.
  (**CONFIRMED** limitation,
  [LOADER_DECISION_TREE.md §6.3](LOADER_DECISION_TREE.md#63-partition-hash-diff-and-bcb-re-check).)
- `trust` and `security` hashes equal 4 MiB of zeros in the backup
  (**CONFIRMED**); their equality today says nothing about TEE state on the SoC,
  which is not on the eMMC.

### 3.4 Record the before-hashes

The §3.3 comparison is only meaningful against a capture taken **before** the
run. That capture is checklist item 4 and it is the same command shape:

```bash
adb -s "$DEVICE_ADB" root
adb -s "$DEVICE_ADB" shell 'sha256sum /dev/block/by-name/boot /dev/block/by-name/uboot /dev/block/by-name/vbmeta /dev/block/by-name/misc /dev/block/by-name/recovery /dev/block/by-name/dtbo'
adb -s "$DEVICE_ADB" shell 'dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null' | xxd | head -2
```

**NOT TESTED:** the exact live-digest capture sequence on the day of a handoff has
never been run here. Evidence that would close it: one recorded before/after pair
from a run that did not write, showing all six digests stable.

### 3.5 Verify the backup itself before trusting the verdict

If you are about to declare a partition "restored" or "damaged", first confirm
the copy you are comparing against is the verified one:

```bash
python3 -I -B scripts/recovery/validate_stock.py "${BACKUP_DIR:?set BACKUP_DIR to the backup directory}"
```

Exit 0 ends with `PASS: 39 archives, 18 images, 22 super pieces`
(**CONFIRMED**, [scripts/recovery/README.md](../../scripts/recovery/README.md)).
This validates the offline copy; it does not read the device.

### 3.6 Decide whether the attempt counts as "nothing persisted"

The attempt may be recorded as **nothing persisted** only when **all** of the
following hold. Otherwise record it as **unknown persistence** and escalate.

| Condition | Class |
|---|---|
| Every §3.3 digest equals its §3.4 before-capture value | CONFIRMED method |
| The BCB at `misc+0x4000` is 32 zero bytes | CONFIRMED method |
| No unexpected mode was entered (§5) and no `saveenv`/`setenv` was typed | operator record |
| The board is the same build it was before (§6) | CONFIRMED method |
| It is understood that RPMB, TEE rollback state, a generated LAN MAC and any loader write in a region outside these six partitions are **not observable** by this check | **CONFIRMED limitation, values UNKNOWN** |

The closing sentence must remain literally true: *identical hashes alone do not
exclude transient writes or changes elsewhere* (**CONFIRMED**,
[RAM_BOOT_READINESS.md § Persistent effects to exclude](RAM_BOOT_READINESS.md#persistent-effects-to-exclude)).

---

## 4. Symptom: stuck on a logo, or a boot loop

### 4.1 What it means

The board is spending time in a stage before or during Linux and not finishing.
With no serial console, the branch cannot tell apart loader failure, kernel
failure before console registration, and a kernel that reached PID 1 and idled
with no visible output. The diagnostic init idles indefinitely by design
(**CONFIRMED**,
[CABLE_RAM_BOOT_PROCEDURE.md § A.4](CABLE_RAM_BOOT_PROCEDURE.md#a4-verification-after-the-attempt)),
so **a still screen is an expected possible outcome of a working diagnostic
run**, not automatically a failure. That ambiguity cannot be resolved from the
screen.

### 4.2 What to try, in order

| Step | Action | Stop condition |
|---|---|---|
| 4.2.1 | Wait the full idle window recorded in this run's approval before touching anything. Do not use a shorter window | If the window is not recorded, stop and escalate; it should have been in the approval |
| 4.2.2 | Check for ADB over the last known address: `adb devices` and, if listed, `adb -s "$DEVICE_ADB" shell 'cat /proc/version'` | If `/proc/version` shows `6.1.172-nexus-diagnostic`, the diagnostic kernel is alive: go to §3.1, not here |
| 4.2.3 | **One** warm reset if any channel can request it (`adb reboot`, if ADB is alive) | After it, go to §3 |
| 4.2.4 | **One** power cycle (§4.3), then observe the next boot | If Android returns, go to §3 |
| 4.2.5 | A second power cycle, only if 4.2.4 produced a different screen state | If Android returns, go to §3 |
| 4.2.6 | **Stop.** Go to §4.4 | — |

Interpreting step 4.2.2: the diagnostic ramdisk starts no ADB and no shell
(**CONFIRMED**,
[RAM_BOOT_READINESS.md § `kexec-load` utility](RAM_BOOT_READINESS.md#kexec-load-utility-offline-only)),
so ADB answering with a `4.19.172` kernel means Android is running, not the
diagnostic kernel, even if the screen stays black. Treat that as §3 (Android
returned) and collect evidence before concluding anything about the screen.

### 4.3 The power-cycle rule

- **Definition:** one power cycle is power off at the wall or switch, wait for the
  status LED to go dark, wait at least ten seconds, power on, and do not touch the
  board until it either shows Android or has been still for at least five minutes.
- **Limit: two power cycles.** The number is a procedure decision, not a measured
  limit. Nothing in this repository establishes how many power cycles the stock
  loader tolerates before it stops retrying or enters a different mode; that is
  **NOT TESTED** and is one of the reasons the limit is low.
- **Every power cycle is cold.** It loses any ramoops record of the run that was
  not already captured (**cold persistence NOT TESTED**). Record the number of
  cycles; it belongs in the run's evidence.
- **Never** hold the reset button while applying power as part of this branch. On
  Rockchip boards that is a loader/MaskROM entry combination
  (**INFERRED**,
  [DEVICE_TREE_ANALYSIS.md](../hardware/DEVICE_TREE_ANALYSIS.md)); it is a
  mode change and belongs to §5 and §7 only.
- **Never** disconnect and reconnect USB during the cycle to "help enumerate";
  `fastboot`/RockUSB enumeration during a power-up can itself be a mode entry.

### 4.4 When to stop trying

Stop and go to §5 (if a mode was entered) or §7 (if not) when **any** of these is
true:

1. Two power cycles are done.
2. The screen shows anything other than a plain logo: a recovery menu, a
   fastboot/RockUSB prompt, an Android error page, a vendor menu.
3. The PC enumerates a RockUSB device (`2207:` prefix) during an ordinary
   power-up.
4. The BCB looks dirty (§3.2) and the board is reachable.
5. ADB returns with a build that is not the one in §6.1.
6. Any doubt exists about which cycle this is. Stop; the count is evidence.

Continuing past these points converts a recoverable failure into an
unrecoverable one, because the recovery breadcrumb (§5) may be consumed by an
unplanned boot.

---

## 5. Symptom: enters recovery or a mode the operator did not ask for

**STOP. Take no further device action.** Then:

| # | Do | Do not |
|---|---|---|
| 5.0.1 | Record the screen and clock time | Do not select anything in the menu |
| 5.0.2 | With the board as it is, do **not** power-cycle a menu state to "get out of it" | Do not press volume keys to navigate |
| 5.0.3 | If ADB is reachable, read the BCB (§3.2) and the hashes (§3.3); record, do not change | Do not clear, erase or rewrite `misc` |
| 5.0.4 | If the PC sees `2207:` USB, record `lsusb -v` style identity only | Do not run `rkdeveloptool db` (it is RAM-ONLY, needs approval, and is the last resort in §7) |
| 5.0.5 | Escalate to the maintainer with the §2.1 record, the §3.2 BCB bytes, the §3.3 hashes and the power-cycle count | Do not factory reset, wherever the offer appears; it is a WRITE and it destroys the data the recovery is meant to preserve |

### 5.1 Why the BCB must not be cleared by hand

The BCB at `misc+0x4000` holds `struct bootloader_message.command[32]`. It is the
**only** record on the box of what the last boot was told to do. It is what
turned the factory image into a `boot-recovery`/`--wipe_all` boot and what a
normal boot consumed to get back to `misc` being clean
(**CONFIRMED** by byte comparison of the 2026-12-22 images,
[EVIDENCE_LOG.md § 2026-12-24](EVIDENCE_LOG.md#2026-12-24--saved-image-inspection-misc)).

Consequences of hand-clearing it:

- The command that put the board in the unexpected mode is erased, so the
  cause cannot be determined afterwards.
- If the divergent boot had a pending side effect that had not yet run, clearing
  the command removes the interlock without replacing it; the next boot becomes
  the first boot under unknown conditions.
- The BCB is a WRITE
  ([Engineering policy §1](../project/ENGINEERING_POLICY.md#1-device-safety)) and
  is explicitly prohibited as a recovery step
  ([CABLE_RAM_BOOT_PROCEDURE.md §5](CABLE_RAM_BOOT_PROCEDURE.md#5-do-not-do-list)).

`misc` is also **not** wholly zero by design: 105 non-zero bytes of slot
metadata sit near offset `0x800` and are normal (**CONFIRMED**). "The partition
is not all zeros" is not a defect and is not a reason to write anything.

### 5.2 Why the recovery partition is not a safe route out

Booting recovery with a dirty BCB consumes the command, and recovery itself can
write to partitions and to `cache`. Whether this unit's recovery supports any
operation useful here is not established; `recovery` was never booted in this
work. Recovery is not part of any approved return path (**NOT TESTED** as a
recovery route).

---

## 6. Symptom: ADB returns but the box is wrong

The box answers, but the build, the data or the identity looks different. Verify
against the record before concluding anything. A "wrong-looking" box is more often
a different network address, a stale ADB key or an unrooted shell than a changed
system.

### 6.1 The identity check

Collect, and compare with the pre-run capture:

```bash
adb -s "$DEVICE_ADB" shell 'getprop ro.build.fingerprint'
adb -s "$DEVICE_ADB" shell 'getprop ro.bootloader'
adb -s "$DEVICE_ADB" shell 'getprop ro.build.date.utc'
adb -s "$DEVICE_ADB" shell 'getprop ro.build.version.release'
adb -s "$DEVICE_ADB" shell 'uname -r'
adb -s "$DEVICE_ADB" shell 'cat /proc/sys/kernel/random/boot_id'
adb -s "$DEVICE_ADB" shell 'getprop sys.boot_completed'
```

Reading rules:

| Observation | Meaning | Class |
|---|---|---|
| `uname -r` is `4.19.172` | The Linux kernel is stock | stock version **CONFIRMED** |
| `uname -r` is `6.1.172-nexus-diagnostic` | This project's diagnostic kernel is running **now**. That contradicts the premise of this branch: the board did not return to Android | release string **CONFIRMED**, occurrence **NOT TESTED** |
| `ro.build.fingerprint` is not the spoofed Pixel 5 fingerprint recorded at intake | The Android system is not the one that was backed up, or the property was changed. Stop | intake value **CONFIRMED** as spoofed ([HARDWARE_INVENTORY.md](../hardware/HARDWARE_INVENTORY.md)) |
| `boot_id` differs from the pre-run value | A reboot happened (expected). This is not evidence of damage | **CONFIRMED** mechanism |
| `sys.boot_completed` is not `1` | The system is not fully up; wait, then re-read; do not restart anything | **CONFIRMED** mechanism |
| The box answers at a different address | DHCP lease change, expected on this setup. Re-set `DEVICE_ADB` | **CONFIRMED** ([LIVE_HARDWARE_STATE.md § Reconnect note](LIVE_HARDWARE_STATE.md#reconnect-note-2026-12-25)) |

`getprop` for each name above has not been captured on this unit as a recorded
pre-run baseline. **NOT TESTED** as a baseline procedure. Evidence that would
close it: one recorded set of these seven outputs taken immediately before an
approved run.

### 6.2 The partition check

Run the full §3.3 hash list. Then, if any digest differs from the backup and the
system still boots, the question is *which copy is wrong*: the live partition or
the backup. Answer it with:

```bash
python3 -I -B scripts/recovery/validate_stock.py "${BACKUP_DIR:?set BACKUP_DIR to the backup directory}"
```

A PASS proves the backup is intact. A live digest that then differs proves the
live partition changed after 2026-12-22. Write-back is a separate, approved WRITE
operation; see
[RESTORE_STOCK_FIRMWARE.md](RESTORE_STOCK_FIRMWARE.md). Only `dtbo`, `vbmeta`,
`boot` and `misc` are enumerated in this checklist because they are the partitions
a boot-mode change could plausibly touch; add others to the before-capture if the
approval names them.

### 6.3 The data check

`userdata` is **not** in the backup (**CONFIRMED**,
[BACKUP_RECORD.md](BACKUP_RECORD.md#where-the-copy-is)). "The apps are gone" or
"the home screen is different" cannot therefore be checked against a recorded
copy; only against the operator's own observation. If `userdata` appears lost, the
honest verdict is:

- **Not recoverable from the project backup.** No copy exists.
- Recovery would depend on whatever the file system still holds on the device and
  on whether the userdata key is still accessible. Neither is recorded here.

Do not attempt a factory reset to "fix" a data problem; it converts an unknown
into a certain loss.

---

## 7. Symptom: will not return to Android after N power cycles

**This is the last resort branch. It is the one branch in this page that can
destroy the unit.** Everything below is written conservatively and marked as
unproven because none of it has been run on this hardware.

### 7.1 Before considering it

Confirm that the branch is real, not a misread:

1. The §4.3 power-cycle limit (two) is spent.
2. `adb devices` is empty.
3. `fastboot devices` is empty (if it lists anything, this is §5, not §7).
4. The PC still sees the board at all: `lsusb`.
5. The maintainer has been reached and has authorized the next step **for this
   unit, in writing**.

If any of these is not true, the branch does not apply.

### 7.2 What must be prepared in advance

These items cannot be prepared after the failure because the box may be the only
thing that can tell you what loader is correct.

| Item | What it must be | Status |
|---|---|---|
| A loader package that matches **this board's DRAM** | The unit's own loader is in the verified backup: an `RKNS` idblock at sector 64, 131,456 bytes, SHA-256 `b23b1e62…`, carrying DDR `V1.06 20210326`. Extract and verify it with `python3 scripts/recovery/extract_loader.py --backup <backup> --out <path>` | **recoverable, never used.** The blob is the one this unit runs, which is stronger than a type match: it carries a four-entry DRAM-type table (`LPDDR2`/`LPDDR3`/`LPDDR4`/`LPDDR4X`) and picks at runtime, so no type has to be named in advance (measured 2026-12-28, EVIDENCE_LOG). It has still not been exercised and a rkbin substitute is not warranted |
| `rkdeveloptool` on a host with the board on USB | Pinned `304f073752fd25c854e1bcf05d8e7f925b1f4e14`, GPL-2.0 ([SOURCES.md](../research/SOURCES.md)) | pinned; presence on the run host not recorded |
| The verified backup, present on the run host | `FILES.sha256` plus archives, validated with `validate_stock.py` | CONFIRMED as a verified copy; presence on the run host is checklist item 7 |
| The sector map for the partitions that would be written | [PARTITION_ANALYSIS.md](../hardware/PARTITION_ANALYSIS.md) | CONFIRMED |
| An approved write plan naming every `rkdeveloptool` write | Every `wl` is a WRITE needing per-operation approval | **NOT TESTED** |

The `head` image at sectors 0–16383 contains the GPT and the idblock
(**CONFIRMED**,
[BACKUP_RECORD.md § What the backup shows](BACKUP_RECORD.md#what-the-backup-shows-confirmed-from-the-images)).
Writing it re-establishes the boot start area only; it does not restore `boot`,
`super` or anything else.

### 7.3 The MaskROM path, as far as it is written

MaskROM is the BootROM USB download mode. It is in immutable silicon, so it is
the only entry point that does not depend on anything on the eMMC
(**CONFIRMED** as a property of the SoC,
[BOOT_CHAIN_ANALYSIS.md § Recovery path](../hardware/BOOT_CHAIN_ANALYSIS.md#recovery-path-why-maskrom-matters)).
Getting **into** it is the part that is not established for this unit: the entry
method (a button, a key held at power-on, or bypassing the eMMC) is
**NOT TESTED**
([BOOT_CHAIN_ANALYSIS.md § What we need](../hardware/BOOT_CHAIN_ANALYSIS.md#what-we-need-from-this-board)).
The candidates recorded so far are the reset button next to LAN and the normal
USB 2.0 port, both **INFERRED/REPORTED**.

Documented command shapes, copied unchanged from
[RESTORE_STOCK_FIRMWARE.md](RESTORE_STOCK_FIRMWARE.md), all **NOT TESTED**:

```bash
# Extract the unit's own loader from the verified backup first; the tool checks
# its structure and refuses to write anything if the digest does not match the
# recorded b23b1e62… value.
python3 scripts/recovery/extract_loader.py --backup <backup-dir> --out <loader>

# Loader download into RAM (RAM-ONLY class, maintainer approval). MaskROM only.
rkdeveloptool db <loader>

# Write a saved image at a sector offset (WRITE class, approval per operation).
rkdeveloptool wl <start-sector> <image>
```

Read-only checks that are permitted and useful **before** any write. `ld`
lists devices and `rl` reads (READ class, [Engineering policy §1](../project/ENGINEERING_POLICY.md#1-device-safety)):

```bash
rkdeveloptool ld
rkdeveloptool rl <start-sector> <sector-count> <host-file>
```

**NOT TESTED:** the whole sequence above, the enumeration of `2207:350a` in
MaskROM on this unit, whether `db` succeeds with any loader available today, and
whether a written image boots. Evidence needed: one recorded session on a
sacrificial or explicitly accepted unit, with the loader's SHA-256, the tool
version and the resulting boot result.

#### 7.3.1 Entering MaskROM on this unit, step by step

Nothing below has been executed on the reference unit. It is written so that the
observations from each attempt can be recorded and interpreted, because the entry
method is the last unknown standing between the stored firmware and a working
USB channel.

**What to have ready.** The box powered off and unplugged from USB, the PC with
`rkdeveloptool` or RKDevTool installed, one known data cable, and a way to read
the PC's USB device list. On Linux that is `lsusb`; on Windows, Device Manager
or `rkdeveloptool ld`.

**The serial to expect.** The live kernel was started with
an `androidboot.serialno` value (measured 2026-12-28 from the running
system). Read your unit's own value from `/proc/cmdline` or from the `serialno`
line of `fastboot getvar all` **before** starting, and write it down. Any tool
that reports a serial number must show that value; if it shows a different one,
the tool is talking to something else, and that must be established before any
further step. The reference unit's serial is deliberately not published here.

**The attempts, in order.** After each one, record what the PC reported and stop
if the row says so.

| # | Attempt | What it does |
|---|---|---|
| 1 | Hold the reset button, then apply USB power while it is held | Some boards sample the key during power-on reset. **Measured 2026-12-28: this yields a Loader device, not MaskROM.** See the note below |
| 2 | Apply power while holding the small recessed button near the USB/LAN ports | The common Rockchip "recovery/maskrom" key |
| 3 | Press and hold a pin in the socket behind the **AV jack** while powering on | Several boxes of this family hide the key inside the AV or a pinhole, [SOURCES.md](../research/SOURCES.md) **REPORTED**, not confirmed for this unit |
| 4 | `rkdeveloptool reboot-maskrom` or the tool's MaskROM button, if the board is already visible as a Loader device | A Loader that is reachable can usually re-enter MaskROM without the key |

**Measured result of attempt 1 (2026-12-28).** An operator at the unit held the
reset button, connected USB to the port next to the reset hole, and RKDevTool 3.37
reported a **Loader** device. Reads then succeeded: `Test Device`,
`Get FlashInfo`, `Get ChipInfo` and the live partition table, with capability
`DirectLBA: Enable`. So the method works, the port is confirmed, and what it
produces is Loader rather than MaskROM.

That distinction matters in both directions:

- **Loader is enough for recovery.** It has arbitrary-sector access, which is what
  a restore needs, and it needs no key on a later visit. MaskROM is not required
  for the restore path.
- **Loader cannot RAM-boot a kernel.** RockUSB stages a loader and reads or writes
  storage; it has no way to hand an arbitrary kernel to Linux. The diagnostic RAM
  boot still needs U-Boot fastboot.

Whether attempts 2–4 produce MaskROM proper is now less pressing, but still
**NOT TESTED**. If a later step needs the BootROM itself, try them then.

**Interpreting the result.** The vendor ID is `2207`. What the product ID means
is **INFERRED** for this board:

| PC reports | Meaning | Next |
|---|---|---|
| nothing appears | no enumeration: wrong port, wrong cable, or the key was not sampled | try the next attempt; if all four fail, stop |
| `2207:350a` | BootROM (MaskROM) reached | run a **read-only** check: `rkdeveloptool rfi` in Linux, or **Read Flash Info** in RKDevTool |
| `2207:<other>` | a Loader endpoint, not MaskROM | the board booted something from eMMC; do not proceed |
| `fastboot devices` shows your unit's serial | U-Boot fastboot is live | this is the in-RAM path, not MaskROM; see §7.3 |

**The one result that changes the plan.** If MaskROM is reached and a read-only
query returns flash information, then the OTG port demonstrably works as a USB
device under the BootROM, and the failure measured under Android
(`USB-HOST=1`, `failed to enable ep0out`) is confined to the Android-era driver.
That is the strongest possible signal that flashing is viable later. It still
does not authorise a write.

**If MaskROM is reached but the read-only query fails.** A BootROM on its own
often cannot answer storage questions: it has only the ROM's minimal USB stack
and needs a DDR-init loader in RAM before it can talk to the eMMC. RKDevTool
shows this as a device that appears and then refuses to read, and the command
line equivalent is `rkdeveloptool rfi` failing after `ld` succeeded. In that case
the next step is the unit's own loader, which is RAM-only and not a write:

```sh
# Extract and verify it from the backup first. The tool checks the structure and
# refuses to continue unless the digest matches the recorded b23b1e62… value.
python3 scripts/recovery/extract_loader.py --backup <backup-dir> --out <loader>

# Hand it to the BootROM. This stages the loader in DRAM; it does not write eMMC.
rkdeveloptool db <loader>
# then retry the read-only query
rkdeveloptool rfi
```

That loader is a defensible choice for this unit specifically: it is the blob the
unit already runs, and it selects the DRAM type at run time from a table
(`LPDDR2`/`LPDDR3`/`LPDDR4`/`LPDDR4X`) rather than being built for one
([EVIDENCE_LOG.md](EVIDENCE_LOG.md), 2026-12-28). No type has to be named in
advance.

**Still a STOP if it does not appear.** A `db` that silently does nothing, or a
device that disappears, means stop and report the exact text. Do not move on to
any `wl`, `gpt` or erase command: those are the write class.

**STOP conditions inside §7:**

- `rkdeveloptool ld` shows no device: MaskROM was not entered. Return to §7.3 and
  reconsider the entry method; do not write anything.
- The loader you hold does not have a recorded SHA-256 or was not matched to this
  board's DRAM: do not run `db`. An unproven DDR init blob is the failure mode
  that bricks boxes (RISKS R2).
- The backup archive fails `validate_stock.py`: stop; the copy you were going to
  write cannot be trusted.

### 7.4 Risks of the last-resort path

| Risk | Class |
|---|---|
| A wrong DDR init blob leaves the board unbootable with no further channel | reported risk ([RISKS.md](../../RISKS.md), R2), mechanism INFERRED |
| The loader's own code can access storage; whether it writes anything on entry is **not established** | **CONFIRMED** capability, **UNKNOWN** writes ([RAM_BOOT_READINESS.md § Transport](RAM_BOOT_READINESS.md#what-a-handoff-requires)) |
| The mask is never reached, or is reached only by a method that is not recorded | **NOT TESTED** |
| `userdata` cannot be restored from the project backup | **CONFIRMED** (excluded from the backup) |
| RPMB and TEE counters may change and are not observable | **CONFIRMED** limitation, values **UNKNOWN** |
| Any write can itself fail partway and leave a partially written partition | **INFERRED**; no partial-write test was performed |

### 7.5 The alternative to §7

If §7.2 has an open item that cannot be closed, the available answer is not a
procedure: it is to leave the unit in its failed state, preserve it, and treat it
as a **loss** pending a loader that can be justified. That outcome is recorded
against the run, not worked around.

---

## 8. What is not recoverable and must be accepted in advance

These cannot be read back, cannot be rolled back, and are therefore risks that
have to be accepted **before** a handoff is authorized, not resolved afterwards.

| Item | Why it is not recoverable | Class |
|---|---|---|
| **A persisted MAC address.** Board setup can generate and persist a LAN MAC on the eMMC or in a protected area, from a public-snapshot code path | It lives outside the partitions this page hashes, so §3.3 cannot see it. The path's reachability in this build is **INFERRED** from a near-dated public snapshot; the change itself is **UNMEASURED** | **INFERRED / UNMEASURED** |
| **RPMB counters.** RPMB is excluded from the backup; no counter is recorded before or after | RPMB is not part of any hashed partition; matching eMMC hashes cannot rule out changes | **CONFIRMED** exclusion, counter values **UNMEASURED** |
| **TEE / Trusty rollback state.** FIT rollback protection can write through Trusty; AVB read callbacks can initialise rollback or lock state on certain TEE errors | Not on the eMMC, not reachable by `dd`, not in the backup | **INFERRED / UNMEASURED** |
| **Any write the loader performs on entry or reset.** The loader class can access storage | The loader is not instrumented; the only before/after view is six partition hashes, which miss transient and out-of-band writes | **CAPABILITY CONFIRMED, occurrence UNMEASURED** |
| **`userdata` contents** | Excluded from the backup by decision | **CONFIRMED** |
| **What the SoC keeps across a power cycle that is not in RAM and not on the eMMC.** eFuse/OTP state, BootROM retry behaviour | No safe read exists; secure-boot fuse state is UNKNOWN and may not be determinable safely | **UNKNOWN** |

Acceptance meaning: the run proceeds with these recorded as accepted in the
approval. If any of them is unacceptable, the correct action is not to run.

---

## 9. What a branch is allowed to declare

Each run ends with exactly one verdict, recorded with the evidence that
supported it:

| Verdict | Requires | Never sufficient alone |
|---|---|---|
| **Nothing persisted** | §3.6 conditions all met, including §6 identity | matching hashes |
| **Unknown persistence** | Any §3.6 condition unmet **or** an unobservable item in §8 could have changed | a clean screen |
| **Partition changed** | A §3.3 digest differs from the §3.4 before-capture, with the before-capture recorded | a differing digest without a before-capture |
| **Diagnostic kernel ran** | `NEXUS_DIAG: IDLE` and both proof markers present in `console-ramoops-0` | the 6.1 banner alone |
| **Diagnostic kernel did not run** | Requires a positive observation (stock kernel shown live, or a stock-only recorded boot). An empty pstore is **not** evidence | an absent pstore file |
| **Box lost** | §7 concluded without success | a black screen |

---

## 10. Gaps — where the repository has no answer

Recorded here so that no later reader assumes these were covered.

1. **No serial console.** There is no verified reachable UART header, and the
   diagnostic tree's console route was never exercised on hardware
   (**CONFIRMED** absence,
   [RAM_BOOT_READINESS.md § Diagnostic console](RAM_BOOT_READINESS.md#diagnostic-console-offline-only)).
   Every branch here therefore identifies boot stages from the screen and USB
   identity only. Closing it needs a physical UART measurement.
2. **The loader package is recoverable but has not been exercised.** The unit's
   own loader sits in the verified backup's `head` region at sector 64 (offset
   `0x8000`): an `RKNS` idblock declaring one entry of 131,456 bytes
   (`0x20180`), spanning `0x8000-0x28180`, with no padding inside that span and
   nothing after it. It contains the `DDR Version V1.06 20210326` string and
   LPDDR4/4X support strings (but no `rk3568` OTP symbol, so the silicon target
   is not established from the strings alone), and its payload hashes to
   `b23b1e62263cd0cd39eb36fbfe2927a766af7277b61be689083263b09fca3234`. This is
   the blob a `rkdeveloptool db` step would need. **It has never been used**, the
   DRAM type it was built for is not independently confirmed, and writing it back
   would be a persistent operation outside this procedure's scope.
3. **No recorded MaskROM entry method** for this unit.
4. **No tested cold-power-cycle persistence.** If a handoff fails and the only
   reset is cold, the ramoops record of the run is lost by design and the run
   cannot be classified beyond "the box came back".
5. **Pre-run identity baseline.** `scripts/device/identity_baseline.py capture`
   records the §6.1 properties, the kernel identity, the six partition digests and
   the BCB sector; `compare` reports any difference after an attempt. A baseline
   was captured for the reference unit on 2026-12-26 and is kept with the private
   evidence. What remains is that no attempt has yet been run against it.
6. **No measured power-cycle tolerance** of the stock loader; the limit of two in
   §4.3 is a procedure choice.
7. **No reset-button semantics.** Warm, cold, or mode entry is not established.
8. **No partial-write recovery.** Nothing describes what to do if a restore write
   is interrupted.
9. **No instrumented view of loader writes.** Observed only through six partition
   hashes.
