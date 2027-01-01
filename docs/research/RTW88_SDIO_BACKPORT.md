# rtw88 SDIO backport into the pinned 6.1.172 tree

Prepared 2026-12-31 by attempting the backport on the build VM. No device was used.
All statements below come from a build log on that host or from a file read there.
Anything that was not built or executed is marked UNCONFIRMED.

## Result

The driver can be backported, but not from `master`. The SDIO implementation as it exists
in `torvalds/linux` master does not compile against the pinned tree's `rtw88` core. The
implementation as of the `v6.4` tag does compile, after 111 added lines in nine existing
files plus three imported files, and produces `rtw88_8821cs.ko` with the SDIO alias for
`024c:c821`. No `cfg80211`, `mac80211` or MMC core API change is needed. What is needed is
a small amount of 6.4-era `rtw88` core that the 6.1 tree does not have.

| Attempt | Source | Build result |
|---|---|---|
| 1 | master `f69035c81d74`, `sdio.c` 51,079 bytes | fails; 20 errors emitted, then `-ferror-limit` stops it |
| 2 | `v6.4`, `sdio.c` 33,324 bytes, unmodified | fails on nine missing in-driver identifiers |
| 3 | `v6.4` + the nine additions | builds: four modules, zero errors, zero compiler warnings |

## Environment

| Item | Value |
|---|---|
| Build host | `kamyar.ene.cx`, Ubuntu, kernel 6.8.0-155-generic, 4 cores, 62 GiB RAM, 182 GiB free |
| Toolchain | Ubuntu clang 18.1.3, LLD 18.1.3, GNU Make 4.3 |
| Kernel tree | `/home/nexusbuild/nexus/kernel-hk-a14`, Linux 6.1.172, HEAD `3d9a2eac47af7496d54715c33045d89e9a27213b` (2026-09-10) |
| Scratch copy | `/home/nexusbuild/nexus/work/rtw88-backport` (2.1 GB, `cp -a`, includes `.git` and `out/`) |
| Change set | `/home/nexusbuild/nexus/work/rtw88-backport-delta.diff` (238 lines) |

The pinned tree was **not** modified. It was already dirty before this work:
`git status --porcelain` reported ` M arch/arm64/kernel/head.S` at the first inspection, a
12-line NEXUS diagnostic LED marker that is not upstream. The copy inherited that change;
the pinned tree's status at the end of the work is identical to its status at the start.

Build directories used, all under the scratch tree: `out-rtw88` (arm64 `defconfig`),
`out-rk2` (Rockchip `rockchip_defconfig`), `out-min` (minimal config, full `vmlinux` +
`modules`).

## What was fetched

Fetched 2026-12-31 over HTTPS from GitHub. `master` and tag `v6.4` were resolved with
`git ls-remote` and materialised with a blobless sparse clone
(`git clone --depth 1 --filter=blob:none --sparse https://github.com/torvalds/linux.git`,
sparse paths `drivers/net/wireless/realtek/rtw88` and `include/linux/mmc`); the first
attempt used `raw.githubusercontent.com` and was partly rate-limited, so the clone is the
authoritative source for the hashes below.

| Ref | Commit | Date |
|---|---|---|
| `torvalds/linux` master | `f69035c81d74357401522b7e4275fa6d7f482a85` | 2026-12-29 |
| tag `v6.4` | `6995e2de6891c724bfeb2db33d7b87775f913ad1` | 2023-06-25 |
| SDIO support introduced by | `65371a3f14e73979958aea0db1e3bb456a296149`, "wifi: rtw88: sdio: Add HCI implementation for SDIO based chipsets" | 2023-04-05 |

Files taken from `v6.4` (the set actually built):

| File | Bytes | Lines | SHA-256 |
|---|---|---|---|
| `drivers/net/wireless/realtek/rtw88/sdio.c` | 33,324 | 1,386 | `0540e0ca9d263b6fb337eb890c7c2c3d2e46f26c4d4b76046c89fbb590239e18` |
| `drivers/net/wireless/realtek/rtw88/sdio.h` | 6,054 | 178 | `e405aa7e8a1f28784f3317a88154a843e4af07365f7eca66d9812e5298ffe77c` |
| `drivers/net/wireless/realtek/rtw88/rtw8821cs.c` | 981 | 36 | `f7a8f132c8719b9e165f14d4015ab64cf2d3f283c7ba9aefae8150ac05280ffc` |

The `master` `sdio.c` is 51,079 bytes and 2,019 lines; the difference against `v6.4` is
17,755 bytes of later development, not a cosmetic rewrite.

Reference material read from `v6.4` for the port: `Kconfig`, `Makefile`, `reg.h`,
`debug.h`, `tx.c`, `tx.h`, `main.h`, `rtw8821c.c`, `include/linux/mmc/sdio_ids.h`,
`include/linux/mmc/sdio_func.h`. Copies are in
`/home/nexusbuild/nexus/work/upstream/rtw88-v6.4/`.

## Attempt 1: master files do not build

Config: arm64 `defconfig` with `CONFIG_MMC=y`, `CFG80211=m`, `MAC80211=m`, `RTW88=m`,
`RTW88_CORE=m`, `RTW88_8821C=m`, `RTW88_SDIO=m`, `RTW88_8821CS=m`; then

```
make ARCH=arm64 LLVM=1 LLVM_IAS=1 O=out-rtw88 modules_prepare -j4
make ARCH=arm64 LLVM=1 LLVM_IAS=1 O=out-rtw88 M=drivers/net/wireless/realtek/rtw88 modules -j4
```

Exit status 2, in `build1.log`. The representative errors, verbatim:

```
rtw8821cs.c:26:3: error: field designator 'shutdown' does not refer to any field in type 'struct sdio_driver'
   26 |         .shutdown = rtw_sdio_shutdown,
sdio.c:683:6: error: call to undeclared function 'rtw_is_8723bs'; ISO C99 and later do not support implicit function declarations
sdio.c:699:13: error: call to undeclared function 'rtw_chip_wcpu_8051'; ISO C99 and later do not support implicit function declarations
sdio.c:769:19: error: use of undeclared identifier 'RTW_DBG_SDIO'
sdio.c:958:7: error: use of undeclared identifier 'RTW_CHIP_TYPE_8723B'; did you mean 'RTW_CHIP_TYPE_8723D'?
sdio.c:968:26: error: use of undeclared identifier 'REG_RXDMA_AGG_PG_TH'
sdio.c:977:47: error: use of undeclared identifier 'BIT_EN_PRE_CALC'
sdio.c:979:43: error: use of undeclared identifier 'BIT_RXDMA_AGG_EN'
sdio.c:982:18: error: use of undeclared identifier 'BIT_RXDMA_AGG_PG_TH'
fatal error: too many errors emitted, stopping now [-ferror-limit=]
```

The missing names are all inside `rtw88` or in the MMC/SDIO core, none in `cfg80211` or
`mac80211`:

- `struct sdio_driver.shutdown`. In 6.1 `struct sdio_driver` (`include/linux/mmc/sdio_func.h:75`)
  has no shutdown callback; the kernel only has `struct device_driver.shutdown`, which is
  where `v6.4` puts it. Master moves the callback onto `struct sdio_driver`.
- `rtw_is_8723bs()`, `rtw_chip_wcpu_8051()`, chip types `RTW_CHIP_TYPE_8723B`,
  `8703B`, `8821A`, `8812A`: later `rtw88` core, added with the 8723BS/8703B/8821AU
  variants that postdate `v6.4`.
- `RTW_DBG_SDIO` in `debug.h`, and the register/bit definitions
  `REG_RXDMA_AGG_PG_TH`, `BIT_RXDMA_AGG_PG_TH`, `BIT_DMA_AGG_TO_V1`, `BIT_EN_PRE_CALC`,
  `BIT_RXDMA_AGG_EN`, `REG_RXDMA_MODE`, `BIT_DMA_MODE` in `reg.h`.

Master is therefore not a usable backport source for 6.1: it would require porting the
later `rtw88` core (8723BS TX page accounting, split 8051/3081 interrupt paths, TX queue
purge/reset state, and the 2026 RX interrupt-storm work) as well as the SDIO transport.

## Attempt 2: v6.4 files, unmodified

The three files were copied over the master copies and rebuilt with the same command.
Exit status 2. Every distinct error is quoted below, with repeats marked; the compiler
stopped at its error limit.

```
sdio.c:598:19: error: use of undeclared identifier 'RTW_DBG_SDIO'
sdio.c:668:26: error: use of undeclared identifier 'REG_RXDMA_AGG_PG_TH'
sdio.c:668:47: error: use of undeclared identifier 'BIT_EN_PRE_CALC'
sdio.c:670:43: error: use of undeclared identifier 'BIT_RXDMA_AGG_EN'
sdio.c:673:18: error: use of undeclared identifier 'BIT_RXDMA_AGG_PG_TH'   (repeated)
sdio.c:674:18: error: use of undeclared identifier 'BIT_DMA_AGG_TO_V1'     (repeated)
fatal error: too many errors emitted, stopping now [-ferror-limit=]
```

After adding those, the same build reached the remaining three:

```
sdio.c:676:25: error: use of undeclared identifier 'REG_RXDMA_MODE'
sdio.c:676:41: error: use of undeclared identifier 'BIT_DMA_MODE'
sdio.c:847:2: error: call to undeclared function 'rtw_tx_fill_txdesc_checksum'
sdio.c:895:33: error: call to undeclared function 'rtw_tx_queue_mapping'
```

No other error appeared. In particular the file compiled against 6.1's `struct
rtw_hci_ops` without complaint, which is a real check: `sdio.c` assigns
`rtw_sdio_hci_ops` to that struct, so any signature drift is a compile error. The struct
is character-for-character identical between the pinned 6.1.172 tree and `v6.4`
(`hci.h`), which is why the transport interface ports without changes.

## Changes attempted

Nine existing files, 111 added lines, plus the three imported files. Full patch in
`rtw88-backport-delta.diff`; summary:

| File | Change |
|---|---|
| `rtw88/sdio.c`, `sdio.h`, `rtw8821cs.c` | new, from `v6.4` (SHA-256 above) |
| `rtw88/Kconfig` | `config RTW88_SDIO` (`tristate`, no prompt); `config RTW88_8821CS` (`tristate "Realtek 8821CS SDIO..."`, `depends on MMC`, selects `RTW88_CORE`, `RTW88_SDIO`, `RTW88_8821C`) |
| `rtw88/Makefile` | `obj-$(CONFIG_RTW88_8821CS) += rtw88_8821cs.o` / `rtw88_8821cs-objs := rtw8821cs.o`; `obj-$(CONFIG_RTW88_SDIO) += rtw88_sdio.o` / `rtw88_sdio-objs := sdio.o` |
| `include/linux/mmc/sdio_ids.h` | Realtek vendor ID `0x024c` and the nine `SDIO_DEVICE_ID_REALTEK_*` values from `v6.4`; 6.1 has no Realtek block at all |
| `rtw88/debug.h` | `RTW_DBG_SDIO = 0x00040000` in `enum rtw_debug_mask` |
| `rtw88/reg.h` | seven register/bit definitions listed above |
| `rtw88/tx.h` | `SET_TX_DESC_TXDESC_CHECKSUM`, `fill_txdesc_checksum_common()`, `rtw_tx_fill_txdesc_checksum()`, declaration of `rtw_tx_queue_mapping()` |
| `rtw88/tx.c` | `ac_to_hwq[]`, `rtw_tx_queue_mapping()` copied from `v6.4` (6.1 has the same logic as a `static` function inside `pci.c`) |
| `rtw88/main.h` | `fill_txdesc_checksum` chip op in `struct rtw_chip_ops` |
| `rtw88/rtw8821c.c` | `rtw8821c_fill_txdesc_checksum()` (XOR over 16 words) and its ops entry |

The TX descriptor checksum is the only change that is not a literal definition import.
`v6.4` threads it through a refactored TX path; 6.1's `rtw_tx_fill_tx_desc()` signature is
compatible with the `v6.4` `sdio.c` call site, so the checksum is added as a chip op plus
an inline helper and called from the SDIO TX path, without touching the PCIe path. The
compiled result is what the task asked for; whether the descriptor is accepted by the chip
is a hardware question and is UNCONFIRMED.

## Build result

Three configurations, all exit 0, zero errors, zero compiler warnings in the four `rtw88`
objects.

1. arm64 `defconfig` + the module options, module-directory build:

```
make ARCH=arm64 LLVM=1 LLVM_IAS=1 O=out-rtw88 M=drivers/net/wireless/realtek/rtw88 modules -j4
```

| Module | Bytes (unstripped) |
|---|---|
| `out-rtw88/drivers/net/wireless/realtek/rtw88/rtw88_core.ko` | 5,367,504 |
| `rtw88_8821c.ko` | 872,408 |
| `rtw88_sdio.ko` | 593,456 |
| `rtw88_8821cs.ko` | 376,736 |

2. `rockchip_defconfig` (the pinned tree's board config) in `out-rk2`, after
`CONFIG_WLAN_VENDOR_REALTEK=y` and the four `RTW88*` symbols set to `m`, then
`modules_prepare` and the same `M=` build:

| Module | Bytes (unstripped) |
|---|---|
| `rtw88_core.ko` | 6,196,488 |
| `rtw88_8821c.ko` | 974,400 |
| `rtw88_sdio.ko` | 665,376 |
| `rtw88_8821cs.ko` | 395,952 |

`modinfo` on that `rtw88_8821cs.ko`:

```
vermagic:  6.1.172 SMP preempt mod_unload modversions aarch64
depends:   rtw88_8821c,rtw88_sdio
alias:     sdio:c*v024CdC821*
```

`rockchip_defconfig` sets `# CONFIG_WLAN_VENDOR_REALTEK is not set`; the vendor menu has
to be enabled before any `RTW88*` symbol survives `olddefconfig`. This was confirmed by a
first run in which `CONFIG_RTW88=m` was silently dropped.

3. Full build in `out-min` (allnoconfig plus `NET`, `WIRELESS`, `MODULES`, `MMC`,
`CFG80211=m`, `MAC80211=m`, `RTW88=m`, `RTW88_8821CS=m`) with
`make ... vmlinux modules -j4`, then rebuilt with `CONFIG_MODVERSIONS=y`:

- `vmlinux` and every module link; modpost reports no undefined symbol for any of the four
  `rtw88` objects (with `modules_prepare` alone, modpost prints the usual
  "Module.symvers is missing" warnings for the whole kernel, which is an artefact of not
  building `vmlinux`, not a driver problem).
- With `MODVERSIONS` on, `rtw88_sdio.ko` carries 53 versioned imports resolved against the
  real tables, for example `rtw_core_init`, `ieee80211_alloc_hw_nm`, `sdio_claim_host`,
  `sdio_enable_func`.

## What is missing from 6.1, precisely

| Layer | Missing | Work |
|---|---|---|
| MMC/SDIO core | top-level `struct sdio_driver.shutdown` (master only) | none, if `v6.4`'s `.drv.shutdown` form is used |
| `rtw88` core | 7 `reg.h` defines, `RTW_DBG_SDIO`, `rtw_tx_queue_mapping()`, TX-desc checksum chip op | 111 lines, done above |
| `cfg80211` | nothing | none |
| `mac80211` | nothing | none |

The four `rtw88` modules build against the pinned core with its `struct rtw_chip_ops`,
`struct rtw_hci_ops`, firmware loader, power-save and regulatory code unchanged.

## Runtime requirements, none of them exercised

- Firmware: `rtw88_8821c.ko` declares `firmware: rtw88/rtw8821c_fw.bin`. With the stock
  command line `firmware_class.path=/vendor/etc/firmware`, the file must exist as
  `/vendor/etc/firmware/rtw88/rtw8821c_fw.bin`. Whether the blob shipped with the stock
  4.19 vendor driver matches the firmware interface of this driver, or is present at that
  path at all, is UNCONFIRMED.
- Kconfig shape: `RTW88_8821CS` is standalone as a menu entry and pulls in `RTW88_SDIO`
  through `select`. Verified by setting `RTW88_SDIO` unset and `RTW88_8821CS=m`: after
  `olddefconfig`, `CONFIG_RTW88_SDIO=m` reappears. Two modules exist at runtime
  (`rtw88_sdio.ko` plus `rtw88_8821cs.ko`), and `depmod` resolves the chain from the
  `depends` line.
- Module delivery: the resolved `rockchip_defconfig` configuration has
  `CONFIG_MODVERSIONS=y`. A module-directory build alone therefore produces a `__versions`
  section containing only the five inter-module entries and no kernel CRCs; that artefact
  would be rejected on load. The
  driver must be built inside the product kernel build (`make modules`) so the CRCs come
  from the final `Module.symvers`. The `out-min` run demonstrates this resolves cleanly.
  The product profile also forces module signatures
  (`docs/kernel/BUILD_LEDGER.md`), so the `.ko` must be signed by the product build. The
  resolved `rockchip_defconfig` has `# CONFIG_MODULE_SIG is not set`; the final profile's
  setting is UNCONFIRMED until the product build is measured.
- Device tree and MMC: `mmc1`/`dw_mmc` must expose the SDIO function with the board's
  power sequencing, non-removable card, suspend behaviour and (for this part) a usable
  32 kHz clock source. The stock 4.19 log line `mmc1: new ultra high speed SDR50 SDIO
  card` shows the controller and card work under the vendor kernel; nothing in this
  experiment tests the 6.1 node. UNCONFIRMED.
- Behaviour: probe, firmware download, association, suspend/resume, throughput, and
  coexistence with the on-die Bluetooth are untested. No hardware was used. UNCONFIRMED.
- Coexistence with the existing out-of-tree module set: `kernel/wifi/rtw88` builds
  `lwfinger/rtw88` modules (`rtw_core`, `rtw_sdio`, `rtw_8821c`, `rtw_8821cs`) that claim
  the same SDIO alias `sdio:c*v024CdC821*`. The in-tree driver and that set are
  alternatives; both installed at once would contend for the same SDIO function.

## Effort estimate

Mechanical: half a day. Importing three files, the Kconfig/Makefile/ID definitions and the
111-line core delta is deterministic work; this experiment reached a clean build in about
one hour of iteration, including the failed master attempt. Enabling the symbols in
`rockchip_defconfig` (vendor menu on, four `RTW88*` symbols) and rebuilding is another
hour.

Risky: two to five days, and most of it needs the box.

- The TX descriptor checksum implementation is the one place where a silent failure is
  possible: if the 16-word XOR over the descriptor does not match what the 8821C expects,
  transmit frames are discarded without an obvious error. It can only be settled by
  transmitting on the hardware.
- The chosen source is `v6.4`, which predates roughly 17 KB of later `sdio.c`. Most of that
  is 8723BS/8703B support and the split 8051/3081 interrupt paths, none of which apply to
  the 8821C, but later fixes such as the RX interrupt-storm mitigation do. Deciding item by
  item which later fixes must be pulled forward is review work on top of the mechanical
  port.
- Firmware identity and path, module signing under the product profile, and the board's
  SDIO power/clock description are each a small unknown that can block bring-up without
  being a build problem.

A defensible total is one week to a production-credible driver, plus hardware access, with
the build itself accounting for less than a day of that.

## Where the evidence is

- Scratch tree: `/home/nexusbuild/nexus/work/rtw88-backport` (`out-rtw88`, `out-rk2`,
  `out-min`).
- Patch: `/home/nexusbuild/nexus/work/rtw88-backport-delta.diff`.
- Logs, in the scratch tree: `build1.log` (master), `build2.log` (v6.4 verbatim),
  `build3.log` (definitions only), `build4.log` (final module build), `rk24.log`
  (`rockchip_defconfig`), `min-build.log` and `mv2.log` (full build, before and after
  `MODVERSIONS`).
- Upstream copies: `/home/nexusbuild/nexus/work/upstream/rtw88-v6.4/` and the sparse clone
  at `/home/nexusbuild/nexus/work/upstream/linux-master/`.

## Not established

- That the driver loads, probes `024c:c821`, downloads firmware or associates on the box.
- That the firmware blob for this unit is present and compatible.
- That the board's 6.1 device tree gives `mmc1` the power, clock and card properties the
  driver needs.
- That module signing and `MODVERSIONS` CRCs will match the final product kernel before
  that kernel is built.
- That the checksum and queue-mapping code added to the 6.1 core behaves as the 6.4 core
  does at runtime.

## Hardware status (2027-01-01)

The 6.1 diagnostic boot log shows `mmc1: new ultra high speed SDR50 SDIO card at address
0001` after `rfkill_set_wifi_bt_power: 1`, so the SDIO host, power sequence and card
enumeration work under 6.1 with our DTB. The rtw88 modules have not yet been loaded on
the unit; probe, firmware and association remain untested.
