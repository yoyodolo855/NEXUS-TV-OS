# Live Hardware State — X88 Pro 20 (RK3566)

Captured over root ADB at `192.168.100.8:5555` (Wi-Fi `wlan0`; `eth0` DOWN).
This document records verified on-device facts used to gate the RAM-only
diagnostic boot. No partition was written or flashed; one warm reboot was
performed on 2026-12-25 to validate the ramoops log-capture path (§ Live
ramoops validation).

## Device identity

| Item | Value |
|---|---|
| Model | `X88Pro20` (`rk356x_box`) |
| Android | 11 (SDK 30), `userdebug`, `buildvariant=userdebug` |
| Kernel | `4.19.172` (`#87 SMP PREEMPT Mon Aug 2 17:41:41 CST 2021`) |
| SELinux | `permissive` |
| Slot | single (no A/B; `ro.build.ab_update` empty, `slot_suffix` empty) |
| DTB index | `dtb_idx=0`, `dtbo_idx=0` |
| Serial | redacted (owner-private snapshot) |

## Partition layout (eMMC, `/dev/block/mmcblk2`)

| Name | Device | Size |
|---|---|---|
| uboot | mmcblk2p1 | 4 MiB |
| trust | mmcblk2p2 | — |
| misc | mmcblk2p3 | 4 MiB |
| dtbo | mmcblk2p4 | 4 MiB |
| vbmeta | mmcblk2p5 | 1 MiB |
| boot | mmcblk2p6 | 64 MiB |
| security | mmcblk2p7 | — |
| recovery | mmcblk2p8 | 96 MiB |
| backup | mmcblk2p9 | — |
| cache | mmcblk2p10 | — |
| metadata | mmcblk2p11 | — |
| baseparameter | mmcblk2p12 | — |
| logo | mmcblk2p13 | — |
| super | mmcblk2p14 | — |
| userdata | mmcblk2p15 | — |

## Backup integrity (verified against live device)

`sha256sum` of on-disk backups in `~/nexus-review/live/` matches the live
partitions byte-for-byte (re-dumped via `dd | sha256sum`):

| Partition | SHA-256 |
|---|---|
| boot | `23819e21961248597dfd3fe99c48d5b60687dd248ec9289a4fbf16044602c33a` |
| dtbo | `59b971b4300092de56164904d6a1747276eb569acfc31c09dda6569aa5c8e57d` |
| misc (post-wipe) | `709be7d58cdad9db99b7503a37e44f72de0a0a48983d5a97d81b91d4b43d36a1` |

`misc` first 64 bytes are all zeros, and the **BCB command block at
offset `0x4000` is 32 zero bytes** (no pending `boot-recovery`/wipe command).
Note: the partition is **not wholly zero** — 105 non-zero bytes exist in a
slot-metadata struct at offset `0x800` (`\x00AB0\x01…`), which is normal.
The correct safety gate is the BCB block, not a whole-partition zero check:

```sh
adb shell 'dd if=/dev/block/by-name/misc bs=1 skip=16384 count=32 2>/dev/null | od -A n -t x1'
# expect 32 x "00"
```

## Boot-log capture capability (serial-free)

The kernel is built with:

```
CONFIG_PSTORE=y
CONFIG_PSTORE_RAM=y
CONFIG_PSTORE_CONSOLE=y
CONFIG_PSTORE_DEFLATE_COMPRESS=y
# CONFIG_NETCONSOLE is not set
# CONFIG_KEXEC is not set
```

* **Netconsole: NOT available** (not built).
* **kexec: NOT available** (`CONFIG_KEXEC is not set`), so an ADB-only soft
  RAM boot is impossible with the *current* kernel. It must be enabled in a
  custom diagnostic kernel.
* **ramoops: available and bound.** DT node `ramoops@110000`, region
  `0x110000` size `0xF0000`. Observed `/sys/module/ramoops/parameters` values:
  `console_size=524288`, `pmsg_size=262144`, `record_size=131072`, `dump_oops=1`
  (driver default; not a DT property).
* The console output device is `ttyFIQ0` (serial) only; Android also mounts
  `/sys/fs/pstore` (`mount pstore ...`, init.rc §345). With
  `CONFIG_PSTORE_CONSOLE=y` (and the default oops capture), the console buffer
  is written into reserved RAM and surfaces after the next warm boot as
  `/sys/fs/pstore/console-ramoops-0` (pmsg as `pmsg-ramoops-0`,
  oops records as `dmesg-ramoops-N`). The ring is written on oops/panic and
  was verified to survive a clean warm reboot (below), not only a panic.
  Caveat: the region sits in low System RAM without `no-map`, so
  **cold-power-cycle persistence is unverified** (probable but not relied upon).
* **Implication:** to see a failed diagnostic boot without a cable, the
  diagnostic kernel must enable `CONFIG_PSTORE_CONSOLE` and the device must be
  **warm rebooted** — then read `console-ramoops-0` via ADB after Android
  returns. A truly headless bringup that never returns to Android needs serial,
  or a diagnostic kernel with `CONFIG_NETCONSOLE` and `eth0` up. The host-only
  6.1 diagnostic profile enables `CONFIG_NETCONSOLE` and `CONFIG_KEXEC` (plus
  PSTORE/ramoops), but has only run under QEMU, never on this unit.

## Live ramoops validation (2026-12-25)

The capture path was exercised on the real unit with a reversible warm
reboot (no partition written):

1. Wrote a unique marker to the pmsg channel: `printf 'NEXUS-PMSG-PROBE-20261225-A1' > /dev/pmsg0` (rc 0).
2. Ran `adb reboot` with the BCB verified clean.
3. The box returned in about 18 s with a new boot ID and `sys.boot_completed=1`.
4. `/sys/fs/pstore/` then held:

| File | Size | Result |
|---|---|---|
| `console-ramoops-0` | 390,400 B | full 3,672-line log of the previous boot, `[0.000000] Booting Linux…` through `reboot: Restarting system with command 'shell'` |
| `pmsg-ramoops-0` | 262,132 B | contains `NEXUS-PMSG-PROBE-20261225-A1` |

Key lines from the captured console log:

```
[    0.000000] Machine model: Rockchip RK3566 BOX DEMO V10 ANDROID Board
[    0.000000] Memory: 5785448K/6010880K available (15230K kernel code, ...)
[    0.067317] console [pstore-1] enabled
[    0.067903] pstore: Registered ramoops as persistent store backend
[    0.068487] ramoops: attached 0xf0000@0x110000, ecc: 0/0
[    0.103238] bootconsole [uart8250] disabled
```

5. Post-reboot integrity re-check: `boot`, `misc`, `uboot` and `recovery`
   SHA-256 all equal the recorded backups, and BCB at `misc+0x4000` is still
   32 zero bytes — the warm reboot persisted nothing.

Copies of the two pstore files are kept outside the repo in the owner-private
snapshot (`~/nexus-review/live/pstore-test/`), SHA-256:
`6790f6d0c3dab8ea33a3ddbbffec4cf864eb056c0f23f97a3d1b8fdb8a665305`
(console) and
`ced1b989107865b0948f707c90629d450c3a90ce189de34c1eb6012854fe3d52`
(pmsg).

Side effects noted: after reboot adbd returns as `uid=2000(shell)`;
`adb root` restores `uid=0` (`ro.debuggable=1`). Pstore files are readable
as shell (group `log`), but block-device reads need root.

## USB / OTG

* UDC `fcc00000.dwc3` present, current state `not attached`.
* USB gadget is OTG-capable; maskrom/loader mode reachable only by
  physical cable + PC, not from this ADB session.

## Network

* `wlan0` UP `192.168.100.8/24` — this is the only reachable channel.
* `eth0` DOWN; GMAC controller `ethernet@fe010000` present in `/proc/iomem`
  but no link. Netconsole over Ethernet would require bringing `eth0` up
  and a static IP on the cable.

## Stock boot image layout (`boot` = mmcblk2p6)

Unpacked with `unpack_bootimg` (`bootimg v2`, page size 2048):

| Component | Size | Load address |
|---|---|---|
| kernel | 31,318,024 B | `0x10008000` |
| ramdisk | 822,484 B | `0x11000000` |
| second | 5,641,728 B | `0x10f00000` |
| dtb | 108,583 B | `0x11f00000` |
| kernel tags | — | `0x10000100` |

Kernel cmdline: `console=ttyFIQ0 ... androidboot.hardware=rk30board
androidboot.console=ttyFIQ0 androidboot.selinux=permissive
buildvariant=userdebug`.

A RAM-only / fastboot boot must reuse these load addresses for an Android
userspace handoff, or supply `fastboot -c`/`recovery` address overrides for
a pure diagnostic kernel.

## Gating summary

| Gate | Status |
|---|---|
| Backups intact & verified | ✅ |
| misc clean (no pending command) | ✅ |
| Serial-free log channel | ✅ pstore/ramoops — validated live on a clean warm reboot |
| ADB soft RAM boot | ❌ needs `CONFIG_KEXEC` in custom kernel |
| Fastboot RAM boot | operator + PC USB required (drops ADB) |

See `CABLE_RAM_BOOT_PROCEDURE.md` and `BOOT_LOG_CAPTURE.md` for the
operator procedures derived from these facts.

## Reconnect note (2026-12-25)

The box's LAN address changed; the current ADB target is
`192.168.100.8:5555` (this host is `192.168.100.23/24`). Docs here use that
address. If DHCP moves it again, `adb connect <ip>:5555` and update these
references. The configured Wi-Fi ADB port stays 5555.
