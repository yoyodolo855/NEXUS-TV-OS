# Boot-log capture on the X88 Pro 20 (RK3566)

**Host-only analysis plus one live capture test (2026-12-25): a single warm reboot validated ramoops end to end. No partition was written or flashed.** This page records the log channels available on the unit and the kernel configuration needed to make a *diagnostic* boot observable without a cable. The hardware gate for RAM-booting stays blocked; see [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md).

## Why there is a problem to solve

The unit runs stock Linux 4.19.172 (build #87) and is reachable over Wi-Fi ADB
at `$DEVICE_ADB`, and since 2026-12-28 also over Termux SSH on port 8022
(a `u0_aNN` app UID, so `dmesg` is readable but pstore is not — pstore is
`550 system:log` and ADB's `shell` user is in group `log`); `eth0` is DOWN and
there is no verified reachable
UART header. Stock already captures post-panic output, but it cannot *start* a
diagnostic kernel and cannot stream logs while one runs:

| Capability | Stock 4.19 config | Needed for |
|---|---|---|
| `CONFIG_PSTORE*` / ramoops | present and bound | reading the console tail after the next warm boot |
| `CONFIG_NETCONSOLE` | *not set* | streaming printk over UDP |
| `CONFIG_KEXEC` | *not set* | ADB-only soft RAM boot of a diagnostic Image |

Facts and evidence for each row are in
[LIVE_HARDWARE_STATE.md](LIVE_HARDWARE_STATE.md) and, with dates and hashes, in
[EVIDENCE_LOG.md](EVIDENCE_LOG.md). Gate status is in
[RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md).

## Live validation (2026-12-25) — PASS

A marker was written to `/dev/pmsg0`, the unit was warm rebooted with the BCB
clean, and `/sys/fs/pstore/` then held:

| File | Size | Observed |
|---|---|---|
| `console-ramoops-0` | 390,400 B | complete 3,672-line log of the *previous* boot, from `[0.000000] Booting Linux…` to `reboot: Restarting system with command 'shell'` |
| `pmsg-ramoops-0` | 262,132 B | `grep -a NEXUS-PMSG-PROBE /sys/fs/pstore/pmsg-ramoops-0` matches the marker |

Captured log highlights: `Memory: 5785448K/6010880K available`,
`console [pstore-1] enabled`, `pstore: Registered ramoops as persistent
store backend`, `ramoops: attached 0xf0000@0x110000, ecc: 0/0`.

Post-reboot hashes of `boot`, `misc`, `uboot`, `recovery` all matched the
backups and BCB at `misc+0x4000` was still 32 zero bytes, so the test wrote
nothing persistent. Copies of the pstore files stay in the owner-private
snapshot (`$WORKDIR/live/pstore-test/`), not in the repo (they contain
the serial). The dated record — exact marker, return time, boot ID, hashes and
file digests — is in
[EVIDENCE_LOG.md](EVIDENCE_LOG.md#2026-12-25--live-ramoops-warm-reboot-test-pass);
raw device facts are in [LIVE_HARDWARE_STATE.md](LIVE_HARDWARE_STATE.md).

Practical notes:
- After a reboot adbd comes back as `uid=2000(shell)`; run `adb root` before
  block-device reads. Pstore files are readable as shell via group `log`.
- A clean warm reboot therefore captures the full console log of the run
  that just ended — enough to see a diagnostic boot's output *if the board
  returns to Android*. Cold power-cycle persistence is still unverified.

After an approved warm return, check for the diagnostic kernel banner:

```bash
adb -s "$DEVICE_ADB" shell 'ls -la /sys/fs/pstore/'
adb -s "$DEVICE_ADB" shell 'grep -aF "Linux version 6.1.172-nexus-diagnostic" /sys/fs/pstore/console-ramoops-0'
adb -s "$DEVICE_ADB" pull /sys/fs/pstore/console-ramoops-0 ./
```

The banner identifies the release only. Both profiles share that release.

`/init` (2026-12-25 revision) writes each line twice: once to fd 1
(`/dev/console`) and once to `/dev/kmsg` with a `<6>` prefix. A `/dev/kmsg`
write becomes a real printk record (`devkmsg_write` → `devkmsg_emit` →
`vprintk_emit`), so it reaches the ramoops pstore console when
`CONFIG_PSTORE_CONSOLE=y`. That means a diagnostic boot **can** leave
retrievable evidence even if it never returns to Android, provided the box is
warm-rebooted and pstore is read afterwards.

Records to grep for in `console-ramoops-0`:

| Marker | Meaning |
|---|---|
| `NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC` | diagnostic init started |
| `NEXUS_DIAG: PID=1 machine=... release=6.1.172-nexus-diagnostic` | diagnostic kernel and init |
| `NEXUS_DIAG: IDLE` | init reached its idle loop |
| `NEXUS_DIAG_PROOF_BEGIN` | effective-DTB proof block begins |
| `NEXUS_DIAG_PROOF_END` | proof block complete; both ends must be present |
| `NEXUS_DIAG_FDT .../fdt size=` | size of the kernel's effective FDT |
| `NEXUS_DIAG_DT .../compatible str=` | the **effective tree's** compatible strings |
| `NEXUS_DIAG_DT .../name first8=` | root node name |
| `NEXUS_DIAG_TREE present=<tag>` | which embedded DTB copy the loader passed (see below) |
| `NEXUS_DIAG_RELEASE uname-r=... uname-v=` | exact kernel build |
| `NEXUS_DIAG_PMSG node-created dev=M:m` | the pmsg device node was created from sysfs |
| `NEXUS_DIAG_PMSG marker-written` | the pmsg marker was written; it should survive a warm reboot |
| `NEXUS_DIAG_PMSG marker-skipped` | the node exists but the open failed |
| `NEXUS_DIAG_PMSG no-sysfs-device` | ramoops registered no pmsg0, or sysfs is not mounted |
| `NEXUS_DIAG_PMSG empty-sysfs-device` | the sysfs dev file was empty |
| `NEXUS_DIAG_PMSG unparsable-dev` | the sysfs dev string was not major:minor |
| `NEXUS_DIAG_PMSG mknod-failed` | the node could not be created |
| `NEXUS_DIAG_PANIC_AFTER_IDLE` | bounded idle started; a reset follows |
| `NEXUS_DIAG_TRIGGERING_PANIC` | the panic is being raised now |

The pmsg channel carries one extra line, `NEXUS_DIAG_PMSG_MARKER_6_1`, which
survives a warm reboot as `/sys/fs/pstore/pmsg-ramoops-0`.

### Which embedded DTB did the loader pass? (`NEXUS_DIAG_TREE`)

The packed image carries the same DTB twice: the header DTB and the one inside
the Rockchip `second`/resource image. Their `compatible` and `bootargs` are
identical, so the log could not say which tree the loader actually handed to
the kernel. The lab now tags each copy with one inert string and reports it.

Build the two-copy lab with the opt-in marker (default builds are unchanged):

```bash
NEXUS_LAB_TREE_MARKER=1 bash scripts/build/boot-layout-lab.sh \
  "$KERNEL" "${IMAGE}" "${RAM}" "$LAB"
```

This runs `scripts/build/lab-tree-marker.sh apply` twice: the header copy gets
`nexus,present = "head"`, the DTB inside the resource entry gets `"second"`. The
two trees differ only in that string (`tests/build/test_tree_marker.py` proves
it), and `verify-boot-layout.py` prints `DTB marker: header=head second=second`.

The marker is a node `/reserved-memory/nexus-ramboot-marker` with a plain string
property and `status = "disabled"`, no `reg` and no `size`. The kernel therefore
ignores it: `drivers/of/fdt.c` skips a `reg`-less reserved-memory child in
`fdt_scan_reserved_mem()` and a `size`-less one in `fdt_init_reserved_mem()`, and
no device references it. Being a normal FDT string under a node the kernel keeps,
it survives to `/proc/device-tree/reserved-memory/nexus-ramboot-marker/nexus,present`.
Tags are kept to lowercase letters, digits and hyphens so they are greppable and
safe on a console line.

`/init` reads that file during the proof block and writes one line to fd 1 and
`/dev/kmsg`:

| Line | Meaning |
|---|---|
| `NEXUS_DIAG_TREE present=head` | the loader passed the header DTB |
| `NEXUS_DIAG_TREE present=second` | the loader passed the DTB from the resource entry |
| `NEXUS_DIAG_TREE present=absent` | the tree has no marker: stock DTB, or a tree that is not ours |
| `NEXUS_DIAG_TREE present=unreadable` | the marker exists but `/proc` is not available |

`absent` is not the same as "the second copy": it means the effective tree was
not one of the two tagged lab copies. In the pstore console log the line appears
as `<6>NEXUS_DIAG_TREE present=<tag>` (fd 1 and the kmsg mirror may both appear).

**Reading the marker needs a mounted `/proc`.** The tag lives in the kernel's
live device tree, which is only readable at `/proc/device-tree`. This init
therefore makes exactly one mount over the empty `/proc` the ramdisk creates:

```c
mount("proc", "/proc", "proc",
      MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL);
```

It is read-only, touches no block device, writes nothing to any filesystem, and
is best-effort: if the environment already mounted `/proc` the call fails and
the existing tree is used. With that mount `/init` reads the tag and writes the
line, which pstore keeps across a warm reboot.

Under the QEMU smoke there is no device tree marker (QEMU supplies its own
`virt` tree), so the line reads `present=absent` there; the smoke only checks
that `/init` reaches PID 1 and idle.

**Isolation note.** The diagnostic init mounts **procfs and sysfs, both
read-only** (`MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC`). Both are required: the
kernel creates `/proc/device-tree` as a symlink to
`/sys/firmware/devicetree/base` (`drivers/of/base.c`), so mounting procfs alone
left a dangling link and every device-tree line read as absent even when the
property was present. With both mounted, `present=absent` genuinely means the
tree carries no marker. QEMU confirms it: the log now shows
`NEXUS_DIAG_FDT /sys/firmware/fdt size=1048576` and
`NEXUS_DIAG_DT /proc/device-tree/compatible str=linux,dummy-virt`.
No block device is reachable (`CONFIG_MMC_BLOCK` off), nothing is written, and
`-DNEXUS_DIAG_NO_MOUNT` skips both if a stricter profile requires it.

**`/dev/pmsg0`.** It carries a dynamic major, and the kernel does not automount
devtmpfs for an initramfs boot (`drivers/base/Kconfig`: "does not affect
initramfs based booting"), so no static node can exist. The init now reads the
major from `/sys/class/pmsg/pmsg0/dev`, creates the node and logs the outcome;
before this change the pmsg marker could never be written on hardware. QEMU with
a ramoops backend shows `NEXUS_DIAG_PMSG node-created dev=253:0` then
`NEXUS_DIAG_PMSG marker-written`. None of this proves the loader honoured any
address.

### What the QEMU smoke cannot verify

`smoke-packed.sh` extracts the payloads and boots them, but QEMU is given its own
`-append` command line and its own `virt` device tree. Two consequences:

- **The packed command line is not exercised.** The guest registers
  `console [ttyAMA0]`, `console [pl11]` and `console [netcon0]`, not
  `console=ttyFIQ0`, because QEMU supplies the arguments. That the artifact's
  `console=` token matches its own tree is checked statically by
  `verify-boot-layout.py`, and nothing more.
- **`NEXUS_DIAG_TREE` can only read `present=absent`.** The `virt` tree carries no
  lab marker, so the positive cases (`present=head`, `present=second`) have never
  been observed at runtime. They are verified statically only, by
  `verify-boot-layout.py --second-dtb` proving the two embedded copies differ.

Both are first-boot evidence questions. Do not read a QEMU pass as proof of either.

### Wired logging limits (6.1)

The resolved diagnostic config includes STMMAC_ETH, STMMAC_PLATFORM,
DWMAC_ROCKCHIP, PHYLIB, NETPOLL and NET_POLL_CONTROLLER built in. REALTEK_PHY
is modular and the ramdisk loads no modules. Generic PHY fallback remains
untested on this board. Both packed lab trees disable `/ethernet@fe010000`;
a `netconsole=` argument cannot enable that controller. Keep isolation intact.
The isolated kernel also disables networking and pstore. QEMU uses `-nic none`;
its network logging startup message proves no UDP delivery.

## Diagnostic kernel config additions

The 4.19 change is a single host-side Kconfig fragment plus a dry-merge
validator, applied to the **stock 4.19 `.config`**. The separate 6.1
Hardkernel diagnostic profile (`kernel/configs/diagnostic.config`) now pins
the same capabilities plus the live `ttyFIQ0` FIQ console and is enforced on
the resolved `.config` by `scripts/build/check-x88-config.py --diagnostic`
from `build-diagnostic-kernel.sh`. The fresh VM build on 2026-12-25 passed
that checker before and after compilation: resolved config SHA-256
`afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`,
Image 35,823,624 bytes SHA-256
`f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee`.
`6.1.172-nexus-diagnostic` reached PID 1 and IDLE under QEMU virt
(emulation only). Hardware boot and on-device pstore capture of this kernel
remain untested.

| Item | Path |
|---|---|
| 4.19 fragment | `kernel/configs/diagnostic-boot-4.19.config` |
| 4.19 dry merge / validator | `scripts/build/diagnostic-boot-config.sh` |
| 4.19 symbol checker | `scripts/build/check-diagnostic-boot-config.py` |
| 4.19 regression tests | `tests/build/test_diagnostic_boot_config.py` |
| 6.1 diagnostic profile | `kernel/configs/diagnostic.config` (checked by `check-x88-config.py --diagnostic`) |

### Enabled symbols and why

| Symbol | Value | Why |
|---|---|---|
| `CONFIG_KEXEC` | `y` | The only change that reaches userspace: `kexec_load` becomes a `CAP_SYS_BOOT` syscall so ADB can load a diagnostic Image into RAM without flashing. |
| `CONFIG_NETCONSOLE` | `y` | Sends printk to a UDP collector, the only way to see a diagnostic boot that never returns to Android. |
| `CONFIG_PSTORE` | `y` | ramoops backing store, already present in stock; pinned so it cannot drift. |
| `CONFIG_PSTORE_RAM` | `y` | Reserved-RAM backend (`ramoops@110000`, `0x110000`+`0xF0000`). |
| `CONFIG_PSTORE_CONSOLE` | `y` | Copies the console tail into ramoops on oops/panic, surfacing as `console-ramoops-0`. |
| `CONFIG_PSTORE_PMSG` | `y` | Keeps the userspace pmsg channel available after reboot. |
| `CONFIG_PSTORE_DEFLATE_COMPRESS` | `y` | Already in use; retains compressed records. |
| `CONFIG_SECURITY_DMESG_RESTRICT` | `y` | Stock leaves it off; the validator requires it so the diagnostic kernel does not expose the ring buffer to unprivileged apps. |

The observed `/sys/module/ramoops/parameters/dump_oops` value of `1` on the
stock 4.19 kernel is the driver's module default, not a DT property: the live
`ramoops@110000` node sets only `reg`, `record-size`, `console-size`,
`ftrace-size` and `pmsg-size`. No boot argument is required. The 6.1
Hardkernel tree uses `max-reason` and likewise defaults to `KMSG_DUMP_OOPS`
when the node sets neither `max-reason` nor `dump_oops`.

### Symbols that cannot be set on this hybrid 4.19 arm64 kernel

These are deliberately **not** in the fragment. Listing them makes
`merge_config.sh` warn and the resolved config omits them.

| Symbol | Status on 4.19.172 arm64 | Consequence |
|---|---|---|
| `CONFIG_KEXEC_FILE` | no arm64 prompt on this tree | Only the legacy `kexec_load` ABI is available; the `kexec_file_load` + signed-Image path is unavailable. |
| `CONFIG_KEXEC_VERIFY_SIG` | x86-only Kconfig | The kernel cannot signature-check a diagnostic Image; the packer and operator are the only gate. |
| `CONFIG_CRASH_DUMP` | x86 kdump path | Pinned **off**: a `crashkernel=` reserve would collide with ramoops, CMA and the DRM logo carveout. arm64 selects `KEXEC_EVENTS`/`CRASH_CORE` itself. |
| `CONFIG_NETCONSOLE_DYNAMIC` | available | Pinned **off**: configfs/netconsole would let Android root redirect kernel logs to any LAN host at runtime. The static `netconsole=` boot argument is enough for one run. |

## Running the dry merge

No kernel build is required for `verify`; `configure` needs the 4.19 source tree
for `scripts/kconfig` but still runs `olddefconfig` only, never a compile.

```bash
# Validate an already merged .config (no kernel tree needed).
bash scripts/build/diagnostic-boot-config.sh verify /path/to/merged/.config

# Dry merge against a resolved stock config in a temporary output directory.
bash scripts/build/diagnostic-boot-config.sh configure \
  "$HOME/nexus/kernel-rk-4.19" /path/to/stock-4.19.config

# Regression tests.
python3 -B tests/build/test_diagnostic_boot_config.py
```

Expect `DIAGNOSTIC_BOOT_CONFIG_OK` and a list ending in
`CONFIG_PSTORE_CONSOLE=y`. A missing symbol exits non-zero with
`CONFIG_X: expected y, got …`. `configure` never writes the kernel source tree.
Do not commit a merged `.config`, and do not treat a passing merge as
authorization to boot anything.

### Warm reset after a failed diagnostic boot

The diagnostic init panics after a bounded idle so a failed run returns to the
normal boot path on its own. On arm64 the reset type matters: `psci_sys_reset`
issues `SYSTEM_RESET2(SYSTEM_WARM_RESET)` only when `reboot_mode` is `warm` or
`soft`, and otherwise falls back to the cold `SYSTEM_RESET`. `panic_reboot_mode`
starts as `REBOOT_UNDEFINED`, so a plain `panic=` produces a **cold** reset and
the ramoops record is not guaranteed to survive.

Add `reboot=panic_warm` to the diagnostic command line so the panic path
requests a warm reset. That parameter sets `panic_reboot_mode`, which
`panic()` copies into `reboot_mode` before `emergency_restart()`
(`kernel/reboot.c` `reboot_setup`, `kernel/panic.c`).

Status: the sequence is verified in QEMU (`NEXUS_DIAG_TREE`, panic at ~63 s,
`Rebooting in 5 seconds..`). Whether this SoC implements
`SYSTEM_RESET2(SYSTEM_WARM_RESET)` is **NOT TESTED**; if it does not, the reset is
cold and cold persistence of ramoops remains the unverified assumption it
already was.
