# ADR-001: Platform strategy (kernel + Android baseline)

- Status: **Accepted (kernel choice), 2026-12-20.** The decision is still a desk study: nothing is tested on the device, and it is re-checked against the Phase 1 inventory before any boot work.
- Date: 2026-12-20 (proposed), 2026-12-20 (accepted, revised: 6.6 step dropped)
- Deciders: NEXUS TV OS maintainers.
- Nothing in this ADR has been tested on the device. All option assessments are INFERRED from source trees and documentation.

## Context

Facts from this unit (ADB inventory, 2026-12-20; see `docs/hardware/HARDWARE_INVENTORY.md`):

- Android 11 (API 30), kernel 4.19.172 (REPORTED), Rockchip SDK build.
- Working vendor graphics: Mali-G52 Bifrost kbase + userspace `g2p0-01eac0`, GLES 3.2, Vulkan 1.1, Rockchip gralloc 4.0 and HWC2 1.1.149 (HIDL composer 2.1), AFBC.
- ION is in use. OP-TEE is present.

Facts from upstream (checked 2026-12-18/20, pinned in `docs/research/SOURCES.md`):

- Android 17 supports `android14-6.1`, `android14-5.15`, `android15-6.6`, `android16-6.12`, `android17-6.18`. The 5.10 kernels are not supported from Android 17 QPR1. 4.19 is not supported by any current Android release.
- Android 17 removed ION.
- Rockchip BSP `develop-6.1` (`77168c8d`) and `develop-6.6` (`1ba51b05`) contain `rk3566-box-demo-v10.dts`, DMA-BUF heaps (`rk_system_heap.c`, `rk_cma_heap.c`), the MPP service with `mpp_rkvdec2`, and a Bifrost kbase (`MALI_RELEASE_NAME` g29p1-12eac0 in 6.1, g25p0-00eac0 in 6.6).
- Mainline Linux (v7.4-rc7) has no RK3566/RK3568 `rkvdec` compatible. Only Hantro (`rockchip,rk3568-vpu`) decodes video there: H.264/VP8/MPEG-2, no HEVC/VP9 4K. Panfrost is GLES 3.1 conformant on Mali-G52 (Collabora); its Android integration (minigbm/drm_hwcomposer) is community-grade.

## Options

### A. Retain and modernise the vendor platform (stay on 4.19 + Android 11 vendor)

Keep the stock kernel and vendor partition, rebuild only system (GSI-style) and debloat.

### B. Port a newer Rockchip vendor kernel and Android platform

Rockchip BSP `develop-6.1` (KMI `android14-6.1`) with Rockchip's matching vendor userspace (Mali blob for the kbase version, MPP, Codec2, gralloc, AIDL HWC). Later move to `develop-6.6`.

### C. Mainline-based

Mainline/ACK kernel, Panfrost + Mesa, drm_hwcomposer, minigbm, Hantro, rtw88.

## Assessment

| Criterion | A: retain 4.19 vendor | B: Rockchip 6.1 → 6.6 | C: mainline |
|---|---|---|---|
| Feasibility | High for Android 11–12 GSI. **Not feasible for Android 17**: 4.19 is unsupported and its vendor code relies on ION | Medium–high. Rockchip ships Android 13/14 on 6.1 for RK356x; Android 17 accepts `android14-6.1` | Low–medium. Boots, but TV-grade video is missing |
| Effort | Low | High: new DT, kernel config, vendor HALs, new AOSP device tree | Very high: drivers missing upstream |
| Security | Poor. 2021 security base; kernel 4.19 is end-of-life upstream (Dec 2024); no fixes for vendor parts | Good. ACK-based kernel with LTS fixes until 2029-07 (`android14-6.1`), current platform patches | Best kernel hygiene, but immature Android userspace |
| Drivers | All stock drivers work | Rockchip drivers for VOP2, RGA, MPP, kbase exist in tree; Wi-Fi (rtw88 or Realtek vendor) to verify | Good for CPU/USB/eMMC/Ethernet/HDMI; IR and audio variations |
| Video | Stock MPP works (to be tested) | RKVDEC2 HEVC/VP9/H.264 4K via MPP (in tree) | **No HEVC/VP9 hardware decode** on RK3566. Blocking for a TV OS |
| GPU | Stock blob works | Vendor Bifrost blob must match kbase g-version. **Availability of a matching, redistributable Android blob is the main open risk** | Panfrost GLES 3.1 conformant; PanVK Vulkan immature on Bifrost; Android GLES 3.2 and AFBC paths unproven |
| Recovery risk | Lowest: only system changes | Medium: new boot/vendor images; bootloader may stay stock initially | Medium–high: may need a new U-Boot |
| Maintenance | Dead end | Moderate: follow Rockchip branch; 6.1 supported to 2029 | High: track mainline + Mesa yourself |

Recovery risk for B and C is limited by the existing gate: no boot work until Phase 2 backup and MaskROM recovery are proven.

## Kernel support lifetimes (source.android.com, fetched 2026-12-20)

| ACK branch | EOL | Android releases that accept it |
|---|---|---|
| `android14-6.1` | **2029-07-01** | 14, 15, 16, 17 |
| `android15-6.6` | 2028-07-01 | 15, 16, 17 |
| `android16-6.12` | 2029-07-01 | 16, 17 |
| `android17-6.18` | 2030-07-01 | 17 |

Source: https://source.android.com/docs/core/architecture/kernel/android-common ("Beginning with kernel 6.6, the support lifetime for the stable kernels is 4 years").

6.6 is supported for one year **less** than 6.1, so moving from 6.1 to 6.6 gains no security lifetime. 6.12 and 6.18 have no Rockchip Android SDK for RK3566; using them means porting VOP2, HDMI, MPP/RKVDEC2, RGA and Mali kbase ourselves.

## Evidence that Rockchip ships Android on 6.1 for RK3566

- Radxa ships an official **Android 14 image for the ROCK 3C (RK3566)** (https://docs.radxa.com/en/rock3/rock3c/download, fetched 2026-12-20).
- Its public manifest branch `Android14-rkr6-rock3c` (https://github.com/radxa/manifests/tree/Android14-rkr6-rock3c, file `Android14_Radxa_u1_rk6.xml`) checks out `kernel-6.1` (`rk/kernel` at `b2d11ea3307ca36c86c8db3c8cd61a2a66d232b4`), `device/rockchip/rk356x`, `vendor/rockchip/hardware` and `u-boot`, all based on Rockchip tag `android-14.0-mid-rkr6`, on AOSP `android-14.0.0_r27`. Whether all named projects are publicly downloadable is NOT TESTED (T13).
- Radxa's support matrix lists RK3566 Android 14 only for ROCK 3C; other RK3566 boards stay on Android 11 (https://docs.radxa.com/en/software-support-matrix/rockchip). No public Rockchip Android 15/16 SDK for RK356x was found.
- The community project https://github.com/metajemo/x88pro-android16 (same board family, see `HARDWARE_INVENTORY.md`) targets Android 16 on BSP 5.10 and has **not** reported a working boot ("Phase 5 Flash & verify: In Progress"). 5.10 is not accepted by Android 17 QPR1+ (D4), so we do not follow that route.

## Decision

1. **Kernel: Rockchip BSP 6.1 (KMI `android14-6.1`), and stay on it.** It is the only kernel with a Rockchip Android SDK for RK3566, it is accepted by Android 14 through 17, and it has the longest support of the realistic options (2029-07-01). The earlier "then move to 6.6" step is **dropped**: 6.6 ends in 2028. A move to `android16-6.12` is reconsidered only if Rockchip publishes an RK356x Android SDK on it.
   - Starting point: the kernel-6.1 revision from Rockchip's `android-14.0-mid-rkr6` release (as pinned by Radxa), cross-checked with `develop-6.1` (`77168c8d`).
   - The kernel is updated with ACK `android14-6.1` LTS merges; the security patch level is tracked in `docs/security/SECURITY_ARCHITECTURE.md`.
2. **Option A is the fallback and study platform only.** Do not ship it as NEXUS. The stock system is used for baselines (performance, video, frame pacing).
3. **Option C is a research track,** evaluated only for GPU (Panfrost) if no matching Mali blob can be obtained legally. Never for video.
4. **Android versions, in order:**
   - **Step 1: Android 14** on the Rockchip `android-14.0-mid-rkr6` vendor userspace. It is the only version with a matching Mali, MPP, gralloc and HWC stack for RK3566. Goal: prove boot, display, video and Wi-Fi on this box.
   - **Step 2: Android 16, then Android 17** (`android17-qpr2-release`) on the same 6.1 kernel. The Android 14 vendor HALs must first pass the newer VINTF compatibility matrix (ION removed, AIDL composer). NEXUS ships the newest step that passes the release checks with no regressions in video, display or Wi-Fi. Step 1 stays the fallback.
   - **Shipping goal:** Android 17 on kernel 6.1. If the vendor HALs block it, NEXUS ships Android 16 or 14, and this ADR is updated with the reason.
5. Bootloader: keep stock U-Boot/DDR/TF-A for as long as it boots a 6.1 kernel. Replacement is a separate ADR after Phase 2.

## Consequences

- Vendor MPP/RKVDEC2 and Mali stack stay the default (D6 in `DECISIONS.md`).
- Phase 3 must answer: where a Mali userspace blob matching `develop-6.1` kbase comes from and under what licence (R4); whether Rockchip's Android 14 SDK is obtainable legally (public mirrors vs vendor NDA); whether the stock U-Boot can boot a 6.1 kernel (boot header version, DTB location).
- Option A remains available as rollback because the stock backup (Phase 2) is restored as-is.

## Open questions

| Question | Area | Task |
|---|---|---|
| Source and licence of Mali Bifrost Android userspace matching g29p1 (6.1) | GPU / media | T12 |
| Rockchip Android 14 SDK on 6.1 for RK356x: are all projects in Radxa's `Android14-rkr6-rock3c` manifest publicly downloadable? | Android platform | T13 |
| Do the Android 14 vendor HALs (Mali, HWC, gralloc, Codec2) work on Android 16/17 without ION? | GPU / media, Android platform | T20 |
| Does stock U-Boot load a boot image v3/v4 + vendor_boot? | Bootloader | T6, after inventory |
| Wi-Fi chip confirmation and driver choice (rtw88 vs Realtek vendor vs bcmdhd) | Wireless | T14 |
