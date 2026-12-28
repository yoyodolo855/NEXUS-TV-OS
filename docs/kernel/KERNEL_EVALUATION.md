# Kernel evaluation (Phase 3 input; no decision yet)

All rows are **NOT TESTED** on the device.

| Candidate | Android 17 QPR2 support | RK3566 hardware coverage | Mali kbase | rkvdec2/MPP | RTL8821CS | Risk |
|---|---|---|---|---|---|---|
| Stock 4.19.172 | **No** | Full (vendor) | Yes | Yes | Vendor driver | Not usable for Android 17; reference only |
| Rockchip `develop-5.10` | **No** (android12/13-5.10 dropped in 17 QPR1+) | Full (vendor Android 12/13 SDK) | Yes | Yes | Vendor driver | Usable only for an Android 12-14 intermediate baseline |
| Rockchip `develop-6.1` | Yes if aligned with `android14-6.1` KMI | Expected good (Rockchip Android 14 SDK uses 6.1, REPORTED) | Expected | Expected | Vendor or rtw88 backport | **Leading candidate**, needs verification |
| Rockchip `develop-6.6` | Yes if aligned with `android15-6.6` | Unknown completeness for RK3566 | Unknown | Unknown | rtw88 in tree (6.4+) | Candidate |
| ACK `android16-6.12` + ported Rockchip modules | Yes | Requires porting VOP2/HDMI/MPP/kbase/RGA as vendor modules | Port needed | Port needed | rtw88 | High effort |
| ACK `android17-6.18` + ported modules | Yes (newest) | Same as above, more drift | Port needed | Port needed | rtw88 | Highest effort |
| Mainline | Not an Android kernel | VOP2/HDMI yes; **no rkvdec for RK3566**; Panfrost GPU | n/a (Panfrost) | Hantro only | rtw88 | Fails "no CPU fallback" media requirement |

## Evaluation steps (Phase 3)

1. Obtain stock `/proc/config.gz` and module list (inventory).
2. For each candidate: build defconfig for an RK3566 reference board, list which stock modules have equivalents.
3. Check kbase driver version vs the proprietary Mali userspace version we can legally obtain.
4. Check MPP kernel driver (`mpp_service`) availability and DMA-BUF heap use (no ION).
5. Boot test only after Phase 2 backup and maintainer approval, using `fastboot boot` / RAM boot where possible (no flashing).

## Findings 2026-12-21 (T30, desk study and build-server build)

### Android 14 kernel source for RK3566 (public)

- **Hardkernel `rk35_14.0.0_master`** (`3d9a2eac`, Linux 6.1.172) is the Rockchip Android 14 SDK kernel in public form. It is the preferred base for the "Rockchip 6.1" candidate (D11). Pinned in `docs/research/SOURCES.md`.
- The Android build config is `rockchip_defconfig` + `kernel/configs/android-14.config`, with an optional board fragment (example: HY300 `rk3566_hy300.config`). The tree also has `android-base.config`, `android-recommended.config` and GKI ABI files (`android/abi_gki_aarch64*`).
- Rockchip `develop-6.1` (the Linux tree) has **no** `android-14.config`. It is the base the Android tree was built from (8,082 Android SDK commits on top, 0 behind).
- The official Rockchip/Radxa Android 14 manifests point to an internal server, so they can't be fetched.

### Wi-Fi: RTL8821CS on 6.1

- Neither 6.1 tree has the rtw88 SDIO driver (`rtw88/sdio.c`, `rtw8821cs.c`). rtw88 SDIO entered mainline in 6.4. The 6.1 trees have only `rtw8821ce` (PCIe), plus Rockchip `rkwifi/bcmdhd` (Broadcom/AP6xxx).
- `net/rfkill/rfkill-wlan.c` (Rockchip power glue) treats any `wifi_chip_type` starting with `rtl` as Realtek.
- Options, none tested:

| Option | Effort | Risk |
|---|---|---|
| Backport rtw88 SDIO from mainline (lwfinger/rtw88 pinned, GPL-2.0) as an out-of-tree module | Medium | Known SDIO stability reports (lwfinger/rtw88 #288) |
| Realtek vendor driver `rtl8821cs` (the stock 4.19 kernel uses a vendor driver; exact source NOT CHECKED) | Low | Large vendor code base; quality concerns under D15/D17 |
| Move to a 6.12 kernel (rtw88 SDIO in tree) | High (Rockchip drivers must be ported) | See candidates table |

- Proposed order: try the rtw88 backport first (clean upstream code). Keep the vendor driver as the fallback. Decide on measurements (T30).

### Build test on the build server (Android config)

- Command: `make rockchip_defconfig android-14.config`, then `Image modules rockchip/rk3566-box-demo-v10.dtb`, `ARCH=arm64 LLVM=1 LLVM_IAS=1`, clang 18.1.3, `-j4`. Build script and log are kept on the build server.
- The config resolves `CONFIG_DRM_ROCKCHIP=y`, `CONFIG_ROCKCHIP_VOP2=y`, `CONFIG_ROCKCHIP_MPP_SERVICE=y` and `CONFIG_ANDROID_BINDER_IPC=y`.
- **Result (2026-12-21): PASS (compile only).** Exit 0. Wall time 39:46 at `-j4` on a shared build server. Peak RSS 2.36 GB. 6 compiler warnings. Kernel release `6.1.172`.
  - `Image` 36,827,144 bytes (sha256 `21f917a2…7172ac`); gzip -9 15,226,151 bytes, lz4 -12 17,674,900 bytes. Both fit the stock 64 MiB boot partition with room for a ramdisk.
  - Modules built: 4 (`kheaders`, `realtek` PHY, `r8168`, `bcmdhd`). Almost everything else is built in (`=y`), as in the Rockchip defconfig. Under a GKI layout the vendor drivers would move to modules; that is a later decision.
  - `CONFIG_ROCKCHIP_RKNPU=y` is on in the defconfig. NEXUS turns it off in a board fragment (the NPU is not used, see `NEXUS_DT_NOTES.md`).
  - Boot on the box: NOT TESTED.

### NEXUS device tree

- A first NEXUS DT draft compiles against this tree (PASS, compile only). See `docs/hardware/NEXUS_DT_NOTES.md`.

## NEXUS kernel build (2026-12-22)

Config: `rockchip_defconfig` + `android-14.config` + [`kernel/configs/nexus_x88pro.config`](../../kernel/configs/nexus_x88pro.config) (NPU off, camera CIF/ISP/ISPP off, release suffix `-nexus`). Script: [`scripts/build/build-kernel-nexus.sh`](../../scripts/build/build-kernel-nexus.sh).

| Item | Result |
|---|---|
| Kernel `make Image modules` | **PASS (compile only)**, exit 0, peak RSS 2.29 GB |
| Release | `6.1.172-nexus` |
| `Image` | 35,956,744 bytes (871 KB smaller than the plain Android config), SHA-256 `54f6688cdaa4c094374a49adcbef79ad52e76b87dcea40c2ab91240747c6f736` |
| Boot on the box | NOT TESTED |

### RTL8821CS Wi-Fi: rtw88 SDIO out-of-tree modules

Source: `lwfinger/rtw88` at `f1dd7c3a5b87478ab23c3dbb1f8f0d6b82f3f71c` (licence `GPL-2.0 OR BSD-3-Clause`). The full upstream Makefile fails on this 6.1 kernel in drivers this board does not need (`rtw8723b`: `FIELD_PREP_CONST` missing; `rtw8723bs`: SDIO IDs missing). [`kernel/wifi/rtw88/Kbuild.nexus`](../../kernel/wifi/rtw88/Kbuild.nexus) builds only the four modules the RTL8821CS needs, with no source changes. Script: [`scripts/build/build-wifi-rtw88.sh`](../../scripts/build/build-wifi-rtw88.sh).

| Module | Size | SHA-256 |
|---|---|---|
| `rtw_core.ko` | 6,747,392 | `adf4c04b89e77b7e25b8fa981a1d4fd512bcfff7caad09c3aceccdec8bf0f5ec` |
| `rtw_sdio.ko` | 726,056 | `d20a6a05d6c98095c36cd1edcc5df029ac286005b77d136ea96c7c767c696ce5` |
| `rtw_8821c.ko` | 1,004,648 | `ad8b799219834b6f9ba115aeb94a8faa6706ef1c68a682315e7f0a2a2959ea55` |
| `rtw_8821cs.ko` | 404,616 | `deb8619ae61799a1bf36be2408c9fcbd1cd2d16a070b1dc6d0a21d50913722ce` |

- Result: **compile PASS**, 0 errors, 0 warnings. `vermagic 6.1.172-nexus`, alias `sdio:c*v024CdC821*`, which matches the SDIO ID of this unit (`024c:c821`, CONFIRMED). Loading on the box: NOT TESTED.
- Unstripped sizes (debug info on). Firmware `rtw88/rtw8821c_fw.bin` comes from linux-firmware (redistributable); it is not stored in this repository.
- Debug defines of the upstream Makefile (`CONFIG_RTW88_DEBUG`, `DEBUGFS`) are left out for release builds.

### RTL8821CS Bluetooth

**2026-12-24: Bluetooth on the box NOT TESTED.** [E4](../hardware/HARDWARE_INVENTORY.md) confirms Realtek H5 on `/dev/ttyS1`. [E5](../hardware/DEVICE_TREE_ANALYSIS.md) identifies UART1 and its control pins. The stock firmware filenames alone do not establish a controller revision or licence to redistribute the files.

Source inspection at Hardkernel `3d9a2eac` found three separate requirements for the in-kernel path:

1. **Transport.** The resolved NEXUS configuration has `BT_HCIUART`, `BT_HCIUART_H4` and `RFKILL_RK` enabled but `SERIAL_DEV_BUS` disabled. `drivers/bluetooth/Kconfig:112–115,179–182,218–225` requires serdev for `BT_HCIUART_3WIRE` (H5). H4 alone cannot provide H5. A userspace tool that attaches the kernel H5 line discipline also needs that protocol built.
2. **Controller recognition.** `drivers/bluetooth/btrtl.c:1093–1094` declares the 8821CS firmware names. The actual `ic_id_table` entries for `0x8821` at lines 157–170 match USB only. `btrtl_match_ic` checks the bus before firmware selection. [Linux v7.4-rc7 has the UART entry](https://github.com/torvalds/linux/blob/0c2bc7e77f8a46125d6da37a048612fe7dd4be24/drivers/bluetooth/btrtl.c#L200-L207) with HCI revision `0x000c`, version `0x08` and required configuration. These are reference values; confirm the unit's identity before a backport. The 6.1 loader expects the `.bin` suffix in `fw_name`.
3. **Binding and power.** Both the pinned `hci_h5.c:1098–1112` and [v7.4-rc7](https://github.com/torvalds/linux/blob/0c2bc7e77f8a46125d6da37a048612fe7dd4be24/drivers/bluetooth/hci_h5.c#L1143-L1150) lack a `realtek,rtl8821cs-bt` device-tree match. The board DTS assigns RTS, reset and wake lines to `bluetooth-platdata` (`net/rfkill/rfkill-bt.c`). A serdev design must account for those lines and avoid two drivers controlling the same pins.

**`bt-h5-objects-1`: PASS (object compilation only).** In a separate output directory, applied the normal three configs and used `scripts/config` to enable `SERIAL_DEV_BUS`, `SERIAL_DEV_CTRL_TTYPORT` and `BT_HCIUART_RTL`, then ran `olddefconfig`. Verified `BT_HCIUART_SERDEV`, `BT_HCIUART_3WIRE`, `BT_RTL` and `RFKILL_RK` resolved to `y`. With Clang 18.1.3, `ARCH=arm64 LLVM=1 LLVM_IAS=1`, built `drivers/bluetooth/{hci_h5,btrtl,hci_ldisc}.o` and `net/rfkill/rfkill-bt.o`. Config SHA-256: `329c40243c5dd444255c0efd752cbc7c20225e4018a412610a0b0822531ef086`. No kernel link, firmware download or controller test in this experiment. Product fragment unchanged.

**Offline inventory review, 2026-12-24.** The E4 `bluetooth` section contains `BtDeviceNode=?/dev/ttyS1:H5`. The non-root kernel log contains no complete [Realtek version record](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/drivers/bluetooth/btrtl.c#L720-L727). The `xhci-hcd` version lines describe USB host controllers. Root logs and logcat were skipped. The E4 stock Bluetooth firmware and config digests match the E5 inventory. Both differ from the [upstream candidates](../../vendor/firmware-inventory/README.md#rtl8821cs-upstream-candidates).

**Decision pending.** The [stock and upstream UART records](../../kernel/bluetooth/README.md#offline-uart-config-comparison-2026-12-24) agree on 1,500,000 baud with flow control. Compare a userspace H5 implementation using the existing Rockchip power controls with a kernel serdev implementation. First obtain evidence of the chip revision, initial baud rate, negotiated flow control and firmware actually selected. Require pairing, audio, suspend/resume and simultaneous Wi-Fi traffic tests before selecting a path.
