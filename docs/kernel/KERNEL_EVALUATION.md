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
