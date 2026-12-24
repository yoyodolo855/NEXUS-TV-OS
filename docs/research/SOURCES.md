# Pinned external sources

Checked: **2026-12-18** with `git ls-remote` and official documentation. Commit = branch head on that date. Re-check before each build.

| Component | Repository | Branch / tag | Commit | Licence | Maintenance | Use in project |
|---|---|---|---|---|---|---|
| AOSP manifest | https://android.googlesource.com/platform/manifest | `android17-qpr2-release` | `ca5ae5d0d9caa5c93c6af2c1770b698ebe58b821` | Apache-2.0 + per-project | Active (Q2/Q4 source drops) | Target platform |
| AOSP latest pointer | same | `android-latest-release` | `4d72de2fe043005a7b716283d562c4211bd9f02c` | | Points to android17-qpr2-release (source.android.com site updates) | Cross-check |
| ACK 6.18 | https://android.googlesource.com/kernel/common | `android17-6.18` | `273c5686044d9b899eecc3ac294fbd88968b830a` | GPL-2.0 | Supported to 2030-07-01 | Kernel candidate |
| ACK 6.12 | same | `android16-6.12` | `6698a9cd8b763e925947991523c55c0a3404c1fe` | GPL-2.0 | Supported to 2029-07-01 | Kernel candidate |
| ACK 6.1 | same | `android14-6.1` | `b6f25c21bfd931123aee11d5405e60e4e256f9f3` | GPL-2.0 | Supported to 2029-07-01 | Kernel candidate |
| Rockchip BSP kernel 4.19 | https://github.com/rockchip-linux/kernel | `develop-4.19` | `f39b590ea11da2d897644e42119ba5099b2eefc8` (2026-12-20) | GPL-2.0 | Vendor | Reference DT `rk3566-box-demo-v10` (stock kernel family) |
| Rockchip BSP kernel 5.10 | https://github.com/rockchip-linux/kernel | `develop-5.10` | `95a3ad83f7f90e0e672b9c99b0858b4964318667` | GPL-2.0 | Vendor | Reference only (not supported by Android 17 QPR1+) |
| Rockchip BSP kernel 6.1 | same | `develop-6.1` | `77168c8d5ab82399f65a80e9f807b50ba37cf483` | GPL-2.0 | Vendor | Kernel candidate |
| Rockchip BSP kernel 6.6 | same | `develop-6.6` | `1ba51b059f25533c5529b7f68186190b47d6a7b3` | GPL-2.0 | Vendor | Kernel candidate |
| Rockchip U-Boot | https://github.com/rockchip-linux/u-boot | `next-dev` | `1c535d65b8509f388d09e49fb6961f49fda35a1d` | GPL-2.0+ | Vendor | Bootloader candidate |
| Upstream U-Boot | https://github.com/u-boot/u-boot | `v2026.10` (newest release tag seen) | `5508406582f6f7120dce0c4b3059819a41788db2` | GPL-2.0+ | Active | Bootloader candidate |
| rkbin | https://github.com/rockchip-linux/rkbin | `master` | `3e288fe814e059dd06833495f845cab04ac20a5c` | Proprietary binaries (check `LICENSE` in repo before redistribution) | Vendor | DDR init, BL31, BL32, loaders |
| Rockchip MPP | https://github.com/rockchip-linux/mpp | `develop` | `9b56348cc61393c84662e6d6dd78feae67773a36` | Verify in source headers | Vendor | Video decode userspace |
| rkdeveloptool | https://github.com/rockchip-linux/rkdeveloptool | `master` | `304f073752fd25c854e1bcf05d8e7f925b1f4e14` | GPL-2.0 | Low activity | MaskROM/loader backup and recovery |
| Mainline Linux | https://git.kernel.org/ (mirror github.com/torvalds/linux) | `v7.4-rc7` | `0c2bc7e77f8a46125d6da37a048612fe7dd4be24` (2026-12-24) | GPL-2.0 | Active | Reference for rtw88, VOP2, Panfrost and Bluetooth UART matching |
| TF-A | https://trustedfirmware-a.readthedocs.io/ | TBD | TBD | BSD-3-Clause | Active | BL31 candidate |
| OP-TEE | https://optee.readthedocs.io/ | TBD | TBD | BSD-2-Clause | Active | BL32 candidate |
| Mesa (Panfrost/PanVK) | https://docs.mesa3d.org/drivers/panfrost.html | TBD | TBD | MIT | Active | Evaluation only |
| GitHub Action checkout | https://github.com/actions/checkout | `v4.2.2` | `11bd71901bbe5b1630ceea73d27597364c9af683` | MIT | Active | CI |
| LineageOS Updater | https://github.com/LineageOS/android_packages_apps_Updater | `lineage-24.0` | `e04a26328ec54a848fbec7762f2f06d268667591` (2026-10-15) | Apache-2.0 | Active | OTA client candidate (ADR-002) |
| SD Maid SE | https://github.com/d4rken-org/sdmaid-se | `main` / tag `v2.3.0-rc0` | `066df15dada1600c843638c84874a078c049568e` (main, 2026-12-20) | GPL-3.0 | Active | Maintenance app base (ADR-003) |
| Cache Cleaner | https://github.com/bmx666/android-appcachecleaner | default | not pinned | AGPL-3.0 | Active | Rejected candidate (ADR-003) |
| metajemo x88pro-android16 | https://github.com/metajemo/x88pro-android16 | `master` | not pinned | check repo | Community | S2: sister-board data, REPORTED |

## Facts taken from official documentation

- `android-latest-release` references `android17-qpr2-release`; AOSP source is published in Q2 and Q4 (https://source.android.com/docs/whatsnew/site-updates).
- Android 17 supported kernels: `android17-6.18`, `android16-6.12`, `android15-6.6`, `android14-6.1`, `android14-5.15`, `android13-5.15`; `android13-5.10` and `android12-5.10` not supported in Android 17 QPR1 or higher (https://source.android.com/docs/core/architecture/kernel/android-common).
- ION removed; vendor code using ION must be removed (https://source.android.com/docs/whatsnew/android-17-release).
- Build host: 64-bit x86, ≥400 GB disk, ≥64 GB RAM, Ubuntu 18.04+ (https://source.android.com/docs/setup/start/requirements).
- RTL8821CS SDIO ID `0x024c:0xc821` (`include/linux/mmc/sdio_ids.h`, mainline); `rtw88_8821cs` driver since Linux 6.4.
- RK3566 rockusb ID `2207:350a` (rkdeveloptool `99-rk-rockusb.rules`).
- Mainline `rkvdec` (v7.4-rc7) supports rk3288/rk3328/rk3399/rk3576/rk3588 compatibles, not rk3568/rk3566. RK3566 mainline video decode is the Hantro `rockchip,rk3568-vpu` only.
- Checked 2026-12-20: `rk3566-box-demo-v10.dts` exists in Rockchip `develop-4.19`, `-5.10`, `-6.1`, `-6.6`; model string "Rockchip RK3566 BOX DEMO V10 ANDROID Board"; reference Wi-Fi `wifi_chip_type = "ap6398s"`.
- Checked 2026-12-20: Rockchip `develop-6.1` and `develop-6.6` contain `drivers/dma-buf/heaps/rk_system_heap.c`, `rk_cma_heap.c` and `drivers/video/rockchip/mpp/mpp_rkvdec2.c`. Bifrost kbase `MALI_RELEASE_NAME`: 4.19 g7p1-01bet0, 5.10 g25p0-00eac0, 6.1 g29p1-12eac0, 6.6 g25p0-00eac0. The stock userspace on our unit is `g2p0-01eac0` (ADB inventory, 2026-12-20).
- Panfrost is OpenGL ES 3.1 conformant on Mali-G52 (https://www.collabora.com/news-and-blog/news-and-events/panfrost-achieves-opengl-es-3.1-conformance-on-mali-g52.html; https://docs.mesa3d.org/drivers/panfrost.html).

## Added 2026-12-21 (ADR-004 candidates, HEAD at check time)

| Source | Commit | Use | Licence |
|---|---|---|---|
| https://github.com/mateusseiboth/android_device_hy300_rk3566 (`lineage-24.0`) | `3c557ac538de9cacd7da2f0cf78e624145e36af9` | Method reference only | Not checked; do not copy |
| https://github.com/rockchip-linux/rkbin | `3e288fe814e059dd06833495f845cab04ac20a5c` | DDR init blob, release notes | Rockchip binary licence (to record) |
| https://github.com/TrustedFirmware-A/trusted-firmware-a | `87cc230066271910096e025cf07376dba6c361d8` | Open BL31 `PLAT=rk3568` | BSD-3-Clause |
| https://github.com/LineageOS/android_device_lineage_atv | `1f347f955dfbfeedae8b2d4ea1f61703a1a5d525` | ATV product base | Apache-2.0 |
| https://github.com/LineageOS/android_packages_apps_Updater | `c5f34c1ff81f4bcce6aa535cf4f2c627ecd02c45` | OTA client (ADR-002) | Apache-2.0 |
| https://github.com/lwfinger/rtw88 | `f1dd7c3a5b87478ab23c3dbb1f8f0d6b82f3f71c` | 8821CS driver backport | GPL-2.0 |

## Added 2026-12-21 (Android 6.1 kernel search, T30)

| Source | Branch | Commit | Use | Licence |
|---|---|---|---|---|
| https://github.com/hardkernel/linux | `rk35_14.0.0_master` | `3d9a2eac47af7496d54715c33045d89e9a27213b` (6.1.172, 2026-09-10) | **Preferred public Android 14 kernel base.** Rockchip Android 14 SDK kernel as published by Hardkernel (ODROID-M1/M1S/M2). Contains `rockchip_defconfig`, `kernel/configs/android-14.config`, GKI ABI files, Mali bifrost/valhall, MPP, `rk3566-box-demo-v10.dts` | GPL-2.0 (`COPYING`); GitHub shows NOASSERTION because of the multi-licence kernel tree |
| https://github.com/mateusseiboth/kernel-hy300-rk3566 | `hy300-ack-6.1` | `9987b4d3654c3511393b331e3a6f5eb8fc25bb94` | Method reference. Fork of the Hardkernel tree above plus about 40 HY300 commits (aic8800 Wi-Fi, dw_wdt pre-timeout, Panfrost fixes, fragment `rk3566_hy300.config`) | GPL-2.0 (kernel derivative); repo has no licence file, read for method only |
| https://github.com/armbian/linux-rockchip | `rk-6.1-rkr5.1` | `372ce582b94a3360a29727c3c49c88bb7509da22` | Linux (not Android) build of the Rockchip 6.1 SDK; no `android-14.config` | GPL-2.0 |
| Radxa manifest `Android14_Radxa_u1_rk6.xml` (branch `Android14-rkr6-rock3c`) | tag `android-14.0-mid-rkr6` | kernel `b2d11ea3307ca36c86c8db3c8cd61a2a66d232b4`, u-boot `e357c16b381abb69a834ae9db32156de0b023c2d` | Not fetchable: remotes use `fetch="."` (internal server) | n/a |

- Checked 2026-12-21: the hy300 branch's history contains Hardkernel authors (Dongjin Kim, Luke Go, codewalkerster, ckkim) and `git compare develop-6.1...hy300-ack-6.1` shows 8,082 commits ahead and 0 behind. So the Android tree is Rockchip `develop-6.1` plus the Android 14 SDK changes, and Hardkernel is the upstream to pin.
- Neither 6.1 Android tree has `drivers/net/wireless/realtek/rtw88/sdio.c` (rtw88 SDIO arrived in mainline 6.4). Only `rtw8821ce` (PCIe) is present. See `docs/kernel/KERNEL_EVALUATION.md`.

## Added 2026-12-22

| Source | Branch / path | Commit | Use | Licence |
|---|---|---|---|---|
| https://github.com/lwfinger/rtw88 | default | `f1dd7c3a5b87478ab23c3dbb1f8f0d6b82f3f71c` | RTL8821CS SDIO Wi-Fi driver, out-of-tree (only rtw_core, rtw_sdio, rtw_8821c, rtw_8821cs built) | GPL-2.0 OR BSD-3-Clause |
| https://android.googlesource.com/platform/external/avb | `avbtool.py` | `761178607206f4cb2af79ed9eec52d8cbd814adb` (file SHA-256 `e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b`) | Signing test (`tests/signing/`); `--signing_helper_with_files` interface | Apache-2.0 / MIT |
| https://android.googlesource.com/platform/build | `tools/releasetools/payload_signer.py` | main, read 2026-12-22 | `--payload_signer` interface: signer gets `-in <digest> -out <sig>` | Apache-2.0 |
