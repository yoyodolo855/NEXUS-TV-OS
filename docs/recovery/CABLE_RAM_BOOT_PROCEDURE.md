# Cable RAM-boot procedure (nonpersistent kernel trial)

**Status: DRAFT · operator procedure · NOT TESTED · 2026-12-24.** This document exists because the agent's only channel is ADB over Wi-Fi (`192.168.1.173:5555`). Entering U-Boot fastboot or MaskROM drops that channel and there is no serial console or host USB bridge in this session. Every action below is therefore written for a **human operator with a PC, a USB cable and the board in hand**. The agent verified no step by running it; nothing on the device is rebooted or flashed from this procedure document.

Read first:
- [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md) — the T13 gate that keeps RAM boot BLOCKED until evidence closes.
- [LIVE_HARDWARE_STATE.md](LIVE_HARDWARE_STATE.md) — the on-device facts this procedure relies on.
- [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md) — how to pull logs back over ADB/pstore after a boot attempt (live-validated 2026-12-25 with a warm reboot).
- [../hardware/BOOT_CHAIN_ANALYSIS.md](../hardware/BOOT_CHAIN_ANALYSIS.md) and [../hardware/PARTITION_ANALYSIS.md](../hardware/PARTITION_ANALYSIS.md) — stored boot chain and layout.

This procedure classifies every command against [engineering policy](../project/ENGINEERING_POLICY.md). It authorizes **nothing**. Each RAM-only step needs its own maintainer approval immediately before that run.

---

## 0. The one-paragraph verdict

Two routes can put a diagnostic kernel in RAM without writing a partition: **Route A** asks the *stock U-Boot's* USB-fastboot handler to `boot` a transferred image from a PC over USB; **Route B** asks the *running Android kernel* to `kexec` into a new kernel from ADB without dropping the network. On the **stock** firmware only Route A is even theoretically reachable over a cable, and even it is gated by unknown overlap/placement risk (see [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md#arm64-placement-screen)). **Route B is impossible on the stock kernel** because `CONFIG_KEXEC is not set`; it only becomes an option after a NEXUS diagnostic kernel with kexec is itself booted by some other means. Given the current constraints, **Route A over a PC + USB cable is the only viable route**, and it requires a human operator and a maintainer approval per run.

---

## 1. Preconditions common to both routes

Satisfy all of these **before** choosing a route. If any one fails, stop.

| # | Gate | How to confirm | Class |
|---|---|---|---|
| P1 | Backup exists and re-verified | [BACKUP_RECORD.md](BACKUP_RECORD.md) is PASS; hashes match the live partitions | READ |
| P2 | **BCB command block is clean** (the real "misc must be clean" check — see §2) | `dd` of `misc` offset `0x4000`, first 32 bytes all `00` | READ |
| P3 | Transferred artifact hashes are pinned | The diagnostic `layout.img` / `Image` / `rk-kernel.dtb` SHA-256 values are recorded from the build host (`scripts/build/boot-layout-lab.sh` writes `SHA256SUMS`) | READ |
| P4 | Offline placement screen has been run for **this exact** artifact | `python3 -I -B scripts/build/check-boot-memory.py <layout.img>` exits 0 (not 1/2) | READ (offline) |
| P5 | A pre-approved rollback is written and in hand | Power/reset plan, cable, and the recovery path in [RESTORE_STOCK_FIRMWARE.md](RESTORE_STOCK_FIRMWARE.md) | READ |
| P6 | Maintainer approval is recorded for **this run** | Dated sign-off on the exact command and artifact hash | n/a |

> **Do not proceed to either route while `check-boot-memory.py` still reports BLOCKED (exit 1) or the placement overlaps in RAM_BOOT_READINESS.md remain unresolved.** A successful USB `OKAY` is not alignment proof.

---

## 2. The "misc must be clean" gate — corrected definition

The original task brief said "confirm dd of `misc` is all zeros." **That literal check fails and is the wrong check** (LIVE_HARDWARE_STATE.md now records the corrected gate). Measured from the saved images (2026-12-24):

- `misc.bin.orig` SHA-256 `c2ab9340…e1ee` and `misc.after` SHA-256 `709be7d58cda…a1` are **not** all-zero images.
- The **current live** `misc` (`709be7d5…a1`) has **105 non-zero bytes**, all in a metadata struct near offset `0x800` (starts `00 41 42 30 01` = `\x00AB0\x01`, i.e. bootloader/AVB slot metadata). These bytes are **not** a boot command and do not redirect the next boot.
- The Android **BCB command block is at offset `0x4000`**, `struct bootloader_message.command[32]`. In the current live image those 32 bytes are **all `00`**. In the older `misc.bin.orig` they held the factory string `boot-recovery` + `--wipe_all`; that string was cleared (the only 32 differing bytes between `orig` and `after`).

So the correct gate is:

```bash
# On any Linux PC (or the build server) with the live synth dump, OR over ADB:
# Expected: 32 zero bytes at offset 0x4000.
adb -s 192.168.1.173:5555 shell 'dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null' \
  | xxd | head -2
```

`skip=32` is `32 × 512 = 0x4000`. Expected first line begins `00000000: 0000 0000 0000 0000 0000 0000 0000 0000`. If you see `boot-recovery`, `boot-fastboot`, a `--wipe_all` flag, or any non-zero command string **stop**. A pending BCB command would change what the next reboot does and disqualifies the run. Do **not** "clear it" yourself — that is a WRITE and out of scope here (see RAM_BOOT_READINESS.md, "Persistent effects to exclude").

Cross-check against the saved image instead of guessing, on the host:

```bash
python3 - <<'EOF'
d=open('misc.bin','rb').read()          # current live dump
cmd=d[0x4000:0x4020]
print('BCB command clean:', cmd==b'\x00'*32)
print('metadata@0x800:', d[0x800:0x810].hex())   # informational only
EOF
```

---

## 3. Facts both routes depend on (from LIVE_HARDWARE_STATE.md)

| Fact | Value | Confidence |
|---|---|---|
| Bootloader state | `verifiedbootstate=orange`, `flash.locked=0` (not locked) | CONFIRMED |
| Running kernel | `4.19.172` | CONFIRMED |
| kexec in **stock** kernel | `# CONFIG_KEXEC is not set` | CONFIRMED |
| pstore / ramoops | `CONFIG_PSTORE=y`, `CONFIG_PSTORE_RAM=y`, `CONFIG_PSTORE_CONSOLE=y`; DT `ramoops@110000`, size `0xF0000`, `console_size=0x80000`, `pmsg_size=0x50000`, `record_size=0x20000` | CONFIRMED |
| pstore durability | clean **warm** reboot captured the full previous-boot console log (390,400 B) + pmsg (live, 2026-12-25); cold power-cycle persistence unverified | CONFIRMED (warm reboot) |
| RAM destinations (stored U-Boot strings) | `kernel_addr_r=0x00a80000`, `fdt_addr_r=0x0a100000`, `ramdisk_addr_r=0x0a200000` | INFERRED (strings, not measured) |
| Live `/chosen/linux,initrd-start` | `0x0a200000` — agrees with `ramdisk_addr_r` | CONFIRMED |
| USB gadget | `fcc00000.dwc3` present, `not attached` | CONFIRMED |
| Network / only channel | `wlan0` `192.168.1.173/24`; `eth0` down | CONFIRMED |

---

## Route A — Fastboot RAM boot from a PC over USB

**What it does:** boot the board into its *U-Boot fastboot* mode, transfer a kernel + ramdisk + DTB over USB, and ask U-Boot's fastboot `boot` handler to hand the RAM buffer to Linux. Nothing is written to a partition if the handler succeeds *and* the handler does not touch the BCB. This is the class-RAM-ONLY `fastboot boot` from [BOOT_CHAIN_ANALYSIS.md](../hardware/BOOT_CHAIN_ANALYSIS.md) and [BACKUP_PLAN.md](BACKUP_PLAN.md).

**Why it may fail before Linux even runs (read this):**
- The stock U-Boot's fastboot `boot` handler identity is INFERRED from a near-dated public Rockchip snapshot, not from this board's build. Whether `boot` exists, and whether the android-image/v2 handler is compiled in, is **unproven** for `2017.09-gda9cccb-210610`.
- The download staging address in the reference is `0x00c00800` with a `0x04000000` cap, but the stored `kernel_addr_r=0x00a80000` and the baseline kernel span `[…0x02cca808)` **intersect** the staging range. The Android v2 handler can `memcpy` over a live image. The offline `check-boot-memory.py` reports both hypotheses as BLOCKED until resolved.
- The DTB the loader actually passes (embedded in `second` vs header-DTB vs a storage tree) is **unknown**, so "which tree ran" needs a runtime marker, not an assumption.

Unless P4 has been closed with an artifact that clears every placement screen, treat Route A as a **transfer/identity experiment with a large chance of a non-boot or reboot**, not as a confirmed boot.

### A.1 Physical and mode preconditions (operator)

1. PC running Linux with `fastboot` (android-tools) and `adb` installed. Verify: `fastboot --version`.
2. A **USB-A male→male data cable** (or a data cable plus USB-OTG adapter that fits the board's OTG port). Confirm the board's OTG port is the same port used for MaskROM, from [BACKUP_PLAN.md](BACKUP_PLAN.md) facts — the exact port is still candidate/INFERRED.
3. Board reachable over ADB now, so you can capture logs *after* it returns.
4. Confirm P2 (BCB clean) and P6 (approval) immediately before starting.

### A.2 Enter U-Boot fastboot mode (RAM-ONLY, approval required)

From the **PC** (ADB drops the moment the board leaves Android):

```bash
# Confirm the board is currently in Android first, from anywhere:
adb -s 192.168.1.173:5555 shell getprop ro.bootmode    # expect: normal

# Reboot into bootloader (U-Boot fastboot). THIS DROPS THE ADB CHANNEL.
# Ask the operator to confirm the USB cable is connected before this runs.
adb -s 192.168.1.173:5555 reboot bootloader
```

Expected: the board screen goes black / shows a bootloader image; the PC enumerates a USB fastboot device. On the PC:

```bash
fastboot devices                           # expect a serial, e.g. <device-serial>  fastboot
fastboot getvar all 2>&1 | tee fastboot-getvar-all.txt
```

**Record `fastboot-getvar-all.txt` — it is the primary evidence that this board's U-Boot exposes a `boot` command at all.** Look for `product`, `serialno`, `version`, `partition-size:*`, and any `slot-count`/`unlocked`. `getvar all` is READ-only and approved. If `fastboot devices` shows nothing, the board may be showing only a RockUSB/Loader endpoint, not U-Boot fastboot — **stop here** and capture the previous screen; do not enter MaskROM.

### A.3 Transfer and boot the RAM image (RAM-ONLY, approval required)

Recommended single-shot form — transfer the packed Android image and boot it, passing DTB and cmdline explicitly so the source tree is named in the log markers:

```bash
# Replace with the exact artifact from the build host. From scripts/build/boot-layout-lab.sh:
#   lab/layout.img, lab/rk-kernel.dtb (SHA-256 in lab/SHA256SUMS)
IMG=layout.img          # or Image-only, see note
DTB=rk-kernel.dtb
RAM=diagnostic-ramdisk.img

fastboot boot "$IMG"
```

If this U-Boot's `boot` takes separate components rather than a packed image, use the `-c`/`--cmdline` form (verify against `fastboot boot --help` on the PC; the exact flags are U-Boot-version-dependent):

```bash
fastboot -c "console=ttyFIQ0,1500000n8 rdinit=/init nexus-diag=1" \
         boot "$IMG"
```

**Expected output:** `fastboot` prints `Sending 'boot.img' …` then `OKAY`. **Beware:** per [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md), the reference U-Boot sends `OKAY` **before** invoking `do_bootm` and resets on return. Therefore `OKAY` proves the bytes arrived, **not** that Linux ran, the right DTB was used, or placement was safe.

**This is why the log markers matter:** the diagnostic kernel/ramdisk must emit a unique, greppable string (e.g. `nexus-diag-boot`) early in console output, and the DTB it received should be dumped to pstore. Only seeing that marker after the next Android boot confirms execution.

### A.4 Verification after the attempt

Do **not** trust the USB `OKAY`. Return to Android (either the diagnostic kernel panics/halts and the board resets, or you power-cycle once the operator decides the run is over), then follow [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md) to pull:

```bash
# After Android is back on 192.168.1.173:5555
adb -s 192.168.1.173:5555 shell 'ls -la /sys/fs/pstore/'
adb -s 192.168.1.173:5555 pull /sys/fs/pstore/console-ramoops-0 ./
adb -s 192.168.1.173:5555 shell 'grep -a nexus-diag-boot /sys/fs/pstore/console-ramoops-0'
```

Also re-read the BCB (P2) and the partition hashes to prove nothing persistent changed:

```bash
adb -s 192.168.1.173:5555 shell 'sha256sum /dev/block/by-name/boot /dev/block/by-name/uboot /dev/block/by-name/vbmeta'
# compare with BACKUP_RECORD.md
adb -s 192.168.1.173:5555 shell 'dd if=/dev/block/by-name/misc bs=512 skip=32 count=1 2>/dev/null' | xxd | head -1
```

### A.5 Rollback (Route A)

Route A is **nonpersistent by construction**: it writes no partition. Roll back by:

1. Power-cycle / let the board reset — it boots normal Android from `boot` (unchanged; hashes in A.4 match the backup).
2. If U-Boot itself put a pending BCB command (it can write `boot-fastboot`/`boot-recovery` on certain paths per RAM_BOOT_READINESS.md): the reference U-Boot **consumes and clears** `bootonce-bootloader` on `misc` at mode entry, so a single normal boot should clear it. Confirm with the P2 check. If the BCB still holds a command after two normal boots, **stop and escalate** — do not hand-clear it without a WRITE approval and a documented reason.
3. No `misc` restore, no `dd`, no `fastboot flash` should ever be part of Route A rollback. Persisted-state changes (MAC, RPMB counter) cannot be rolled back and are listed as unknowns in RAM_BOOT_READINESS.md.

---

## Route B — kexec / soft RAM boot from root ADB (only after a kexec-enabled kernel exists)

**What it does:** from the running Android kernel, load a new kernel image and initrd into RAM and `kexec -e` into it, **keeping the network stack and ADB session** (in principle) so the same `192.168.1.173:5555` channel can capture the diagnostic run and then `kexec` back to stock.

**Blocking fact, do not skip:** the **current stock kernel cannot do this.**

```bash
zcat /proc/config.gz | grep KEXEC
#  # CONFIG_KEXEC is not set
```

There is no kexec syscall exposed, no `/system/bin/kexec*` binary, and no way to install one onto a locked-down system partition without a WRITE. Note also that `CONFIG_KEXEC_FILE` has no arm64 prompt on this 4.19 tree, so only the legacy `kexec_load` ABI can be enabled (see `kernel/configs/diagnostic-boot-4.19.config`). So Route B requires **booting a NEXUS diagnostic kernel that has `CONFIG_KEXEC=y`** by some other mechanism (i.e. a real first boot, not a RAM boot). That is a chicken-and-egg: you cannot RAM-boot a kexec kernel via kexec from the stock kernel.

Route B is therefore **contingent on a future `CONFIG_KEXEC=y` NEXUS kernel already running on the board**, produced and installed via the normal build/deploy path, with approval. Until then, this route is **NOT SUPPORTED** on this unit.

### B.1 What would be required for Route B to be viable

1. A NEXUS kernel build with `CONFIG_KEXEC=y`. Verify in a candidate config on the build host:
   ```bash
   python3 -B scripts/product/check_kernel_base.py --config <out>/.config   # plus:
   grep -E '^CONFIG_KEXEC(_FILE)?=y' <out>/.config
   ```
2. The matching `kexec-tools` (or a static `kexec` binary) reachable as root on the board.
3. A second kernel/initrd pair and the DT passed to it (the ramoops and USB stack need to survive the `kexec` handoff; verify `CONFIG_KEXEC` interacts with `CONFIG_RANDOMIZE_BASE=y` — currently y).
4. Only legacy `kexec_load` is available on this 4.19 arm64 tree (`CONFIG_KEXEC_FILE` has no arm64 prompt). It requires an explicit physical-address layout and is more error-prone on arm64 than the unavailable `kexec_file_load` path.

### B.2 What the operator would run (once B.1 is met) — RAM-ONLY, approval required

```bash
adb -s 192.168.1.173:5555 root                             # approval; restarts adbd
adb -s 192.168.1.173:5555 push ./Image ./initrd.img ./rk-kernel.dtb /data/local/tmp/
adb -s 192.168.1.173:5555 shell '
  /data/local/tmp/kexec -l --kernel=/data/local/tmp/Image \
        --initrd=/data/local/tmp/initrd.img \
        --dtb=/data/local/tmp/rk-kernel.dtb \
        --command-line="console=ttyFIQ0,1500000n8 rdinit=/init nexus-diag=1"
'
# Confirm load succeeded (kexec -l returns 0 and no error), then execute:
adb -s 192.168.1.173:5555 shell 'kexec -e'
```

**Expected:** after `kexec -e` the ADB-over-Wi-Fi session typically **drops** for the duration of the new kernel's init (the new kernel must re-bring-up `wlan0` from its own initrd if the session is to survive; otherwise you lose the channel until Android returns). That is the core fragility of Route B over Wi-Fi: if the new kernel does not reinitialise Wi-Fi, you are offline until it panics and resets.

### B.3 Post-boot capture (Route B)

Because Route B can drop the network even when it works, the `BOOT_LOG_CAPTURE.md` method is the fallback: any panic/oops tail is written to `ramoops@110000` and surfaces after the next boot as `/sys/fs/pstore/console-ramoops-0`. After Android returns:

```bash
adb -s 192.168.1.173:5555 shell 'ls -la /sys/fs/pstore/'
adb -s 192.168.1.173:5555 pull /sys/fs/pstore/console-ramoops-0 ./
adb -s 192.168.1.173:5555 pull /sys/fs/pstore/pmsg-ramoops-0 ./
```

### B.4 Rollback (Route B)

`kexec` does not write partitions. A failed diagnostic kernel panics; set a panic→reboot policy (`panic=10` on the diagnostic cmdline) with `CONFIG_PSTORE_CONSOLE=y` (oops capture is the stock default) so the board resets to **normal** Android boot from the unchanged `boot` partition. Then read pstore. If the board comes back in a non-normal mode or the BCB is dirty, treat as Route A.5 step 2 (escalate, don't hand-clear).

---

## 4. Cross-reference: log capture

Both routes rely on [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md) for the post-boot retrieval step. That document covers, in summary (it is the authority; if it changes, this document defers to it):

- `adb shell` availability after the board returns to Android.
- The pstore layout from `LIVE_HARDWARE_STATE.md`: mount `/sys/fs/pstore`, read `console-ramoops-0` (console tail, `console_size=0x80000`) and `pmsg-ramoops-0` (`pmsg_size=0x50000`).
- **Warm-reboot** durability of ramoops is now live-verified (2026-12-25: clean warm reboot produced `console-ramoops-0` and `pmsg-ramoops-0`); cold power-cycle persistence is unverified and should not be relied on. Serial or netconsole is needed for a truly headless bring-up. Stock 4.19 has netconsole unset (`# CONFIG_NETCONSOLE is not set`, live check); the host-only 6.1 diagnostic profile now enables `NETCONSOLE` and `KEXEC` in its resolved config, but that Image has only run under QEMU and has never been booted on the box. The diagnostic init brings up no interface, so a headless trial needs an explicit static `netconsole=` boot argument (with source/target IPs and interface) or the pstore/warm-reboot fallback.
- Exact `adb pull` commands and the `nexus-diag-boot` marker grep.

---

## 5. DO NOT DO list

These are explicitly out of scope for every attempt under this procedure. Doing any of them can brick the board with no in-session recovery channel.

| ❌ DO NOT | Why |
|---|---|
| `fastboot flash boot` / `fastboot flash recovery` (or any `fastboot flash`) | Persistent WRITE; overwrites the only boot path; approval + restore not established (RESTORE_STOCK_FIRMWARE.md is DRAFT/NOT TESTED) |
| `fastboot erase` (any partition, especially `boot`, `misc`, `uboot`) | Persistent and destructive; erases the loader or command area; not a rollback strategy |
| `fastboot oem …` / `fastboot flashing unlock` / `unlock` / `locking` | May alter lock/AVB state or fuses; FORBIDDEN per engineering policy §1 |
| `fastboot flashing lock` or any bootloader-bit change | Can make the board unbootable and unrecoverable over ADB |
| `saveenv` in a U-Boot prompt (if you reach one) | Persists environment changes (addresses, bootcmd); RAM_BOOT_READINESS.md says explicitly "do not change the bootloader environment" |
| `rkdeveloptool db` (MaskROM loader download) or `wl`/`ul`/`ef`/`gpt`/`prm` | Loader can access storage; writes are WRITE; loader identity unproven; MaskROM recovery path NOT TESTED |
| `adb reboot loader`, `adb reboot fastboot`, `adb reboot recovery`, or `adb reboot` beyond the one approved entry in A.2 | Reboots drop the channel; `recovery` consumes a dirty BCB; each is a mode change needing approval |
| `adb disable-verity` / `adb remount` / `setprop` / `settings put` / `pm` changes | Persistent WRITE; out of scope |
| `dd` **into** any block device (writing `misc`, `boot`, etc.) | WRITE; not a valid RAM-boot rollback; can change the next boot |
| Editing `misc` / "clearing the BCB" by hand | WRITE; if the BCB looks dirty, stop and escalate, do not clear |
| Trusting `fastboot` `OKAY` / `Sending … OKAY` as proof Linux ran | Reference U-Boot acks before `do_bootm`; use the `nexus-diag-boot` pstore marker instead |
| Cold power-cycling before reading pstore after a failed diagnostic boot | Loses the ramoops record (warm-reboot capture is what was verified) |
| Powering host-to-host / USB-A-A with VBUS back-powering the board | LIVE_HARDWARE_STATE.md: both USB2 PHYs report `USB=0/HOST=1`; avoid powered host-to-host cables |

---

## 6. Recommended route, given the constraints

**Recommended: Route A (PC + USB cable, stock U-Boot fastboot RAM boot), executed by a human operator, per-run approved — and only after `check-boot-memory.py` clears placement for the exact artifact.**

Rationale:
- Route B is **blocked on stock**: `CONFIG_KEXEC is not set` (confirmed from `/proc/config.gz`). It cannot start from the current system at all.
- Route A is the only route that can be started from the current stock firmware without already running a custom kernel. Its main risk (RAM overlap / which DTB) is a *boom* risk, not a *brick* risk, because **nothing is flashed** — a failed handoff reboots to normal Android from the untouched `boot` partition.
- ADB-over-Wi-Fi cannot participate in Route A past the reboot, so the whole route requires the operator at the PC plus the pstore capture afterwards.

Test the route on the *most benign* possible experiment first: a fastboot `getvar all` session only (no `boot`), which proves whether U-Boot fastboot is reachable at all and what it exposes, with zero RAM/boot risk. Only then consider a `fastboot boot`.

---

## 7. Gaps and unknowns needing owner input

1. **Is the fastboot `boot` handler compiled into `2017.09-gda9cccb-210610`?** Current evidence is "strings contain `fastboot`, `bootm`, `getvar:`, `download:`" — that is INFERRED, not proof. Owner: provide a U-Boot `.config` or a UART log from mode entry, or approve a `getvar all`-only run.
2. **Which DTB does the loader pass to Linux?** Embedded `second` copy, header-DTB, or a storage tree? Needs a runtime marker + pstore dump; owner to define the marker string and confirm the diagnostic ramdisk emits it.
3. **Exact USB/OTG port and cable type.** `BOOT_CHAIN_ANALYSIS.md` leaves it candidate/INFERRED; RAM_BOOT_READINESS.md notes both USB2 PHYs report host mode. Owner: board photo / physical identification.
4. **Placement sign-off.** `check-boot-memory.py` currently exits 1 (BLOCKED) for the existing layouts. Owner: confirm which artifact (with hash) is approved, or accept the documented overlap risk in writing.
5. **BCB after a U-Boot entry.** The reference U-Boot can write `boot-fastboot` to `misc`; the live `misc` currently has a clean BCB but a non-zero metadata struct at `0x800`. Owner: approve reading `misc` offset `0x4000` after any attempt (READ) and the exact definition of "clean" for sign-off (this doc's §2).
6. **Cold vs warm reset plan.** Warm-reboot capture is verified (2026-12-25); cold-power-cycle persistence of the ramoops record is unverified. Owner: confirm the board will be reset (warm reboot, not power-cycled) after a failed diagnostic run so pstore capture is possible.
7. **kexec path to become viable (Route B):** needs a NEXUS kernel with `CONFIG_KEXEC=y` already running; owner to schedule that as a later phase with its own deployment approval. Stock 4.19 still has `KEXEC` and `NETCONSOLE` unset. The 6.1 diagnostic Image now enables both in its resolved config (`afe3d2f0…`) and passed QEMU only, so getting it running first still needs an approved Route A/cable or other non-persistent transfer; headless capture then depends on a static `netconsole=` argument or pstore/warm-reboot.
