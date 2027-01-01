# X88 Pro 20 (RK3566): Android TV 14 → 16 → 17

**Evidence date: 2026-12-24 UTC. Status: BLOCKED before platform sync.** Research included anonymous VM ref checks, shallow fetches of selected projects, static inspection of public files and reads of the existing kernel checkout. No full SDK sync, build, device operation or compatibility test was performed for this report. The [project status](../../PROJECT_STATUS.md) records a kernel and DT compile only. There is no known working NEXUS lunch target or firmware.

> **Status update (2027-01-01):** the platform tree has since built to completion on the
> upgraded VM, ADR-009 is accepted (continue Android on the VM), and the 6.1 kernel with
> our DTB has booted to PID 1 on hardware. The dated sections below record the earlier
> measurements and the bring-up research; the next step is a bootable device target, not
> another platform-sync feasibility attempt.

[ADR-001](../architecture/ADR-001-platform-strategy.md) sets the version sequence; [ADR-004](../architecture/ADR-004-clean-build-sourcing.md) selects LineageOS ATV, with AOSP as fallback. Treat the Rockchip Android 14 SDK as a vendor integration reference. Stock Android 11 supplies measurements only. The ROCK 3C, ODROID and HY300 are different products; none supplies this box's board configuration.

## 1. Select and freeze the platform

The links pin the advertised `LineageOS/android` manifest and `android_device_lineage_atv` commits. Each `default.xml` was read for its AOSP remote revision and default Lineage branch; each `snippets/lineage.xml` includes `device/lineage/atv`. ATV heads were resolved independently on the matching branch.

| Stage | Manifest | AOSP remote tag | ATV tree | Device FCM 8 comparison |
|---|---|---|---|---|
| 14 baseline | [lineage-21.0](https://github.com/LineageOS/android/blob/da08fa4a730b6665ed30ea8e31c204fbb067835a/default.xml) | `android-14.0.0_r67` | [21.0](https://github.com/LineageOS/android_device_lineage_atv/tree/a85571a4aa9135577912444a4274310466a111ad) | [14 matrix](https://github.com/LineageOS/android_hardware_interfaces/blob/3ba9400807f759bb405b2292766bb3aff0c8d27c/compatibility_matrices/compatibility_matrix.8.xml) |
| 16 upgrade | [lineage-23.2](https://github.com/LineageOS/android/blob/34807ee765957d43e81407d7f8cf03fdf77f7009/default.xml) | `android-16.0.0_r4` | [23.2](https://github.com/LineageOS/android_device_lineage_atv/tree/32c40894271f41483075e9e1215c2734c3dc9abe) | [16 matrix](https://github.com/LineageOS/android_hardware_interfaces/blob/82c9b52a80f1a7bd9cd6797d52d586334bfa6a0d/compatibility_matrices/compatibility_matrix.8.xml) |
| 17 candidate | [lineage-24.0](https://github.com/LineageOS/android/blob/8f999e214b9134cad51f34ff78ac62cb9c1db8a1/default.xml) | `android-17.0.0_r1` | [24.0](https://github.com/LineageOS/android_device_lineage_atv/tree/2384b0a24b682987af3890726a34871c1424f383) | [17 matrix](https://github.com/LineageOS/android_hardware_interfaces/blob/a0221f11248a924532444fc7de85d41998b9fe1e/compatibility_matrices/compatibility_matrix.8.xml) |

**QPR2 is a separate check.** `lineage-24.2` advertised the same manifest SHA as 24.0, still defaulting to `lineage-24.0`; no matching 24.2 ATV head was advertised. The [AOSP android17-qpr2-release manifest](https://android.googlesource.com/platform/manifest/+/ca5ae5d0d9caa5c93c6af2c1770b698ebe58b821/default.xml) uses a moving branch. [Android 17 r2](https://android.googlesource.com/platform/manifest/+/8946a827cad2f74782fc4aa96ce9196e56a40d15/default.xml) is separately tagged. Require a resolved source comparison before claiming ADR-001's QPR2 milestone. AOSP alone also needs the TV product integration.

Recheck with `git ls-remote https://github.com/LineageOS/android.git refs/heads/lineage-21.0` and repeat for each branch and ATV repository. A manifest commit still references moving projects. On an approved builder, initialize the selected manifest revision, verify `.repo/manifests` HEAD against the link, add reviewed local project pins, then sync and export `repo manifest -r -o resolved.xml`. Compare the checked-out ATV and `hardware/interfaces` SHAs with the table. Review differences, licences and patches in the [source register](../research/SOURCES.md) before adopting a lock. Keep separate output directories per stage.

## 2. Rockchip Android 14 SDK access (T13)

Radxa `Android14-rkr6-rock3c` resolved to `424341c143fc3482fd494c64d0e49524aaff2f21`. The entry file for the GitLab remotes is **[rockchip-u1-release.xml](https://github.com/radxa/manifests/blob/424341c143fc3482fd494c64d0e49524aaff2f21/rockchip-u1-release.xml)**. It includes the [Radxa overrides](https://github.com/radxa/manifests/blob/424341c143fc3482fd494c64d0e49524aaff2f21/Android14_Radxa_u1_rk6.xml), which include the [base project list](https://github.com/radxa/manifests/blob/424341c143fc3482fd494c64d0e49524aaff2f21/commit/manifest_rk_radxa_rkr6.xml). Apply removals and replacements before resolving names. Even remote `aosp` points to GitLab. This SDK uses `android-14.0.0_r27` plus `android-14.0-mid-rkr6` changes; review framework/build differences against Lineage r67 before porting HALs.

An earlier network returned HTTP 403 for all six projects. On the build VM, anonymous `git ls-remote` with prompts disabled advertised four. Append `.git` to the **project name** under `https://gitlab.com/rockchip_android14_radxa_rkr6/`; the checkout path is local. Both `rk` and `rk29` use this URL. “Fetched” means a depth-one fetch by exact SHA and inspection of tracked files. Authentication prompts leave existence and access rights unresolved.

| XML project → checkout path | Required revision | VM evidence |
|---|---|---|
| `rk/device/rockchip/rk3566` → `device/rockchip/rk356x` | `092ee6ba013df2de6c73a93ddb3686accf6687b7` | Fetched; branch now `b67c514557db…` |
| `rk/kernel` → `kernel-6.1` | `b2d11ea3307ca36c86c8db3c8cd61a2a66d232b4` | [Commit page](https://gitlab.com/rockchip_android14_radxa_rkr6/rk/kernel/-/commit/b2d11ea3307ca36c86c8db3c8cd61a2a66d232b4) served; branch now `aaf1830c6647…`; no kernel fetch |
| `rk/platform/vendor/rockchip/hardware/hardware` → `vendor/rockchip/hardware` | `90dfdbc85a4a2e787f1541ce1f3fc1bbb8b6b49d` | Authentication requested |
| `rk/hardware/libgralloc/bifrost` → `hardware/rockchip/libgralloc/bifrost` | `74d6d8b21829386c7d9dd2e59b9a0e9fd8bf924e` | Peeled tag matches; fetched |
| `rk/hardware/rk35/hwcomposer3` → `hardware/rockchip/hwcomposer/hwc3_aidl` | `c2ce1c4346ac15c6b2bc7df1a2f868874cf3b75d` | Peeled tag matches; fetched |
| `rk/platform/vendor/rockchip/hardware/codec2` → `vendor/rockchip/hardware/interfaces/codec2` | `607f89a1c6786e87e4276e16b94e28fe0bfb797b` | Authentication requested |

The first two upstreams are `radxa_andorid14_rkr6_u1` (XML spelling); the others use `android-14.0-mid-rkr6`. Two further projects under `rk/platform/vendor/rockchip/` also requested authentication: `common/common` → `vendor/rockchip/common` (`9e19401c7cc902e2575b61a8a61f58a260e334d2`) and `common/vpu` → `vendor/rockchip/common/vpu` (`a6aa2b1e68c42f52076dc4204d44b27ca70c22ef`). Require authorized access and object checks or reviewed replacements before relying on these pins.

### Android 14 package selection and dependencies

**VM baseline check, 2026-12-24:** the `6.1.172-nexus` review build has `CONFIG_MALI_MIDGARD=y`, `CONFIG_MALI400=y`, Bifrost off, 72 objects each under `midgard` and `mali400`, and `r18p0-01rel0 (UK version 10.6)` in vmlinux. The NEXUS DTB requests `arm,mali-bifrost`. Do not infer G52 compatibility from that baseline. The separate `g52.config` resolved with Bifrost Job Manager. On 2026-12-24, its full kernel linked at Hardkernel `3d9a2eac` and `vmlinux` contained `g29p1-12eac0`; Image SHA-256 `08f2d85bd1227369e881cc0fe1c63e9c9092c8439b45ec584f8a50f742c16e84`, config SHA-256 `0e44acd877e5aa07cb9d5d07e650cb206f93675df4abec83411fc9864c7e8b0c`. Matching RTL8821CS rtw88 modules passed 235 versioned imports, dependency checks and pinned firmware verification. This is compile/ABI evidence only: no matching licensed Android EGL/GLES, allocator, mapper or HWC stack, DT-bound runtime, rendering or performance is established.

Fetched `rk/device/rockchip/rksdk` → `device/rockchip/common` at `d69a9034ac6339f483f1827cee01841e64e77ff3`. Its `BoardConfig.mk` enables `TARGET_USES_HWC3_AIDL` for launch API ≥34. The RK356x `BoardConfig.mk` selects `mali-G52`, `TARGET_RK_GRALLOC_AIDL := true` and gralloc 4. These are SDK inputs; verify the effective NEXUS product configuration separately.

- **Allocator:** [modules/graphics.mk](https://gitlab.com/rockchip_android14_radxa_rkr6/rk/device/rockchip/rksdk/-/blob/d69a9034ac6339f483f1827cee01841e64e77ff3/modules/graphics.mk) maps G52 to Bifrost. Package `android.hardware.graphics.allocator-V1-service`, `android.hardware.graphics.allocator-V1-bifrost`, `android.hardware.graphics.allocator-V1-arm` and `android.hardware.graphics.mapper@4.0-impl-bifrost`. The [service build](https://gitlab.com/rockchip_android14_radxa_rkr6/rk/hardware/libgralloc/bifrost/-/blob/74d6d8b21829386c7d9dd2e59b9a0e9fd8bf924e/service/aidl/1.x/Android.bp) links `libbinder_ndk`, `libdmabufheap`, allocator V1 NDK and the Arm implementation, installs rc and `IAllocator/default`; graphics.mk adds the mapper manifest. The V2 service BP is disabled.
- **Display:** [HWC3 Android.mk](https://gitlab.com/rockchip_android14_radxa_rkr6/rk/hardware/rk35/hwcomposer3/-/blob/c2ce1c4346ac15c6b2bc7df1a2f868874cf3b75d/Android.mk) builds `android.hardware.graphics.composer3-service.rockchip` with composer3 V2 NDK, HIDL composer resources, FMQ, Binder, sync and gralloc headers, `hwc3-rk.rc` and `hwc3-default.xml` (`IComposer/default`). Check its `hwc3/include` path against XML's `hwc3_aidl`. `impl/HalImpl.cpp` calls `hw_get_module(HWC_HARDWARE_MODULE_ID, …)`: also package `hwcomposer.$(TARGET_BOARD_HARDWARE)` from fetched [drmhwc2](https://gitlab.com/rockchip_android14_radxa_rkr6/rk/hardware/rk35/hwcomposer2/-/blob/60393e9765bc7c2d5426f010666a662e4db84a61/Android.mk) (`60393e9765bc7c2d5426f010666a662e4db84a61`). Its RK356x path needs `libdrm`, `libdrmhwcutils`, `libsync_vendor`, `libtinyxml2`, `libbaseparameter`, `librga` and Rockchip headers. `rk/hardware/rk35/libhardware_rockchip` fetched at `ac66dee8f07a028c390b642783cad1f684fca513`; `rk/hardware/rk29/libbaseparameter` (`dbbb985f7b80fc0aca1258fd31ccea3ddaee4f92`) and `linux/linux-rga` (`a5444901f6c0164ea1738af16b4991774db95be1`) advertised matching HEADs only.
- **Media:** [modules/mediacodec.mk](https://gitlab.com/rockchip_android14_radxa_rkr6/rk/device/rockchip/rksdk/-/blob/d69a9034ac6339f483f1827cee01841e64e77ff3/modules/mediacodec.mk) requests `android.hardware.media.c2@1.1-service` and `libcodec2_rk_component`, plus Rockit service/client and `libgralloc_priv_omx`. Fetched `rk/hardware/rk29/librkvpu` at `d509ab51770c544ed59962e5cd7c6671d27b688d`: `omx_get_gralloc_private/Android.mk` defines that OMX helper and its BP defines `libgralloc_priv`. The Android 14 Codec2 service implementation and its full link dependencies remain unverified.

### Hardkernel alternatives and licence boundary

GitHub API checks of [Hardkernel repositories](https://api.github.com/users/hardkernel/repos?per_page=100) (both populated pages) and [android branches](https://api.github.com/repos/hardkernel/android/branches?per_page=100) found an RK35 Android 14 **kernel**, but no matching RK35 Android 14 manifest. `s905x5m_14.0.0_master` targets another SoC. The [RK35 Android 13 manifest](https://github.com/hardkernel/android/blob/27979398b7ab7c2ce79c0c21abcbfcaad0aac2d4/Android13.xml) maps `rk` and `origin` to [codewalkerster](https://github.com/hardkernel/android/blob/27979398b7ab7c2ce79c0c21abcbfcaad0aac2d4/remote.xml). Branch lists for its hardware, common, Bifrost allocator and Codec2 repositories showed no RK35 Android 14 branch.

- **Porting reference:** [Android 13 Codec2](https://github.com/codewalkerster/android_vendor_rockchip_hardware_interfaces_codec2/tree/be301c7b798b5b7850f908c002152b8ef4e04b2a) includes `component/mpi/C2RKMpiDec.cpp` and `services/C2RKComponentStore.cpp`, which names `libcodec2_rk_component.so`. [Component rules](https://github.com/codewalkerster/android_vendor_rockchip_hardware_interfaces_codec2/blob/be301c7b798b5b7850f908c002152b8ef4e04b2a/component/Android.bp) use RK base/MPI/OSAL, `libmpp`, `librga`, `libui`, `libgralloc_priv`, `libhardware` and framework Codec2 defaults. Audit private Stagefright headers, `libsfplugin_ccodec_utils` and the `.git/HEAD` version genrule on Lineage. The [HIDL 1.1 service](https://github.com/codewalkerster/android_vendor_rockchip_hardware_interfaces_codec2/blob/be301c7b798b5b7850f908c002152b8ef4e04b2a/services/Android.bp) uses `libcodec2-hidl-defaults`, `libcodec2_internal`, minijail, `libdmabufheap`, MPP, rc, VINTF and example seccomp policy. It forces **32-bit**: require compatible ARM libraries throughout or port the service and policy before an arm64-only build.
- **GPU mismatch:** static strings in [Android 13 MaliG52](https://github.com/codewalkerster/android_vendor_rockchip_common/tree/eab255326a3659c823c66ede0f34a8258507f369/gpu/MaliG52/lib) identify `arm64/libGLES_mali.so` as `g7p1-01bet0` (SHA-256 `f3bea17fd5287cad6caebf31f559192e5b83b13cae422443d2d85343f9dd4eb4`) and `modules/bifrost_kbase.ko` as `g18p0-01eac0`, UK 11.38, vermagic 5.10.157 (`1dea9faa4fd8d2c3123ccd805e9dc9f682349a0dfe70159777fb1f2d74ffbf98`). Exclude that module from 6.1. No compatible, redistributable Android 14 EGL/GLES pair was established.
- **Distribution:** HWC3 declares Apache-2.0 and NOTICE; the inspected allocator service BP and Android 13 decoder/store sources carry Apache-2.0 headers. [MPP licences](https://github.com/rockchip-linux/mpp/tree/9b56348cc61393c84662e6d6dd78feae67773a36/LICENSES) include Apache-2.0 and MIT. Check file-level terms, notices and applicable kernel GPL source obligations. Public access and Android vendor installation flags establish no redistribution grant for Mali, MPP prebuilts, HWC2's optional Vivid HDR parser or other binary dependencies. Require separate provenance, permissions and applicable codec patent review before shipping.

## 3. Before allocating a full build

- **Capacity:** [AOSP requirements](https://source.android.com/docs/setup/start/requirements) as recorded in [host measurements](../setup/HOST_REQUIREMENTS.md) set the planning floor at x86-64 Linux, 64 GB RAM and 400 GB free (250 source + 150 output). The 2026-12-21 measurement was 4 vCPU, 7.7 GiB RAM, 32 GiB swap and 397 GB free on a shared host; **as of 2026-12-29 the host is 4 vCPU, 31.3 GiB RAM, 32 GiB swap and 301 GB free**, and swap is not usable in practice (owner instruction). Plan against the later figures, not these. Recheck `uname -m`, `nproc`, `free -b`, cgroup `memory.max`, `df -B1` and `df -i` for source and output. Reserve extra space for target files, caches and parallel trees. Use a larger builder under [ADR-005](../architecture/ADR-005-build-infrastructure-and-variants.md); swap and lower job counts do not satisfy this gate. Keep release keys offline.
- **Product:** [device directory](../../device/nexus/rk3566_x88pro/) has a DTS and notes. Supply `AndroidProducts.mk`, a registered product makefile, `BoardConfig.mk`, device packages, init, first-stage fstab, SELinux policy, VINTF fragments and vendor sources. On 21.0 inherit [common_tv.mk](https://github.com/LineageOS/android_vendor_lineage/blob/85fbbf9a6601ca7af759aa0aa06d32f7a9800b36/config/common_tv.mk), which inherits [lineage_atv.mk](https://github.com/LineageOS/android_device_lineage_atv/blob/a85571a4aa9135577912444a4274310466a111ad/lineage_atv.mk). Verify Leanback, remote input, HDMI audio and a TV home activity without GMS. Recheck inheritance on upgrades.
- **Image limits:** [non-A/B GPT](../hardware/PARTITION_ANALYSIS.md): boot 64 MiB, recovery 96 MiB, super 3112 MiB, no dedicated vendor_boot or init_boot. Verify expanded logical image sizes, group limits, metadata, alignment and AVB overhead with `lpdump` and build size checks. [Offline boot evidence](../hardware/BOOT_CHAIN_ANALYSIS.md) shows v2, 2048-byte pages and matching DTBs in `second` resources and the header DTB area. Inspect candidate packaging with `unpack_bootimg`; loader selection remains unknown. Stop on overflow or a required layout change. No repartition or boot authorization follows from a build.

### 3.1 A smaller build target does not reduce the tree

`lunch aosp_arm64` followed by `m` is not cheaper than `m droid`: Soong loads
the whole build graph to resolve any module, so building a single component
still needs the full checkout (roughly 250 GB). Below the 16 GB real floor in
AOSP's own build logic, highmem parallelism collapses to one job and the build
is liable to fail with misleading compiler errors rather than a clear
out-of-memory message. Consequently there is no "build just enough Android to
test" path on a small host; the only meaningful offline Android work is
host-side tooling and component builds that do not need the full tree.

Measured 2026-12-25 on the shared builder: 7.75 GiB physical RAM, 312 GiB free **— superseded: the host is now 31.3 GiB with 4 cores, see the 2026-12-29 measurements below**
disk, 4 vCPU, 32 GiB swap. Against the 64 GB / 400 GB planning floor that is
short by about 56 GiB of RAM and 88 GiB of disk, and a full clone alone would
consume most of what remains. A platform build therefore needs a different
machine class; it is not a tuning problem.

## 4. Kernel and VINTF acceptance (T20)

**Stock baseline, 2026-12-24 UTC:** `ro.product.first_api_level` and
`ro.vendor.build.version.sdk` both report 30. The stock vendor manifest reports
target level 5. `lshal` showed HIDL graphics allocator and mapper 4.0,
composer 2.1, Bluetooth HCI 1.0, OMX 1.0 and Codec2 `software` 1.0/1.1.
The sampled list supplied no hardware Codec2 `default` instance. Vendor files
included `hwcomposer.rk30board.so` and `android.hardware.graphics.mapper@4.0-impl-bifrost.so`.
These stock interfaces cannot establish the proposed AIDL composer3 and
allocator services. No binaries imported. Keep API 30/FCM 5 evidence separate
from the proposed Android 14 vendor baseline and Android 17 launch rules.

Static comparison with the pinned Android 17 matrix 8 above (XML SHA-256
`9c9058e7ed1b88454fbbbd7016921bdbb27879ea95f9ad3b17ab61e83c646a1a`):
the SDK's AIDL allocator V1 falls within V1–2, composer3 V2 matches V2,
and HIDL mapper 4.0 is listed. Check each `default` instance. Codec2 HIDL
1.1 falls within the `IComponentStore` 1.0–1.2 range; check the `software`
and `default[0-9]*` entries separately. Bluetooth HCI has HIDL and AIDL rows;
Bluetooth audio lists AIDL V3 `IBluetoothAudioProviderFactory/default`.
These are framework declarations only. No service presence, licence grant,
device manifest match or Android 17 launch-level eligibility follows from them.

### Reproduce the HAL comparison offline

From the repository root with Python 3.9+ (standard library only):

```sh
python3 -B scripts/product/compare_hal.py
python3 -B scripts/product/compare_hal.py --require-sdk 8
python3 -B scripts/product/compare_hal.py --require-sdk 202604
python3 -B -m unittest discover -s tests/product -p 'test_compare_hal.py'
```

The first command prints deterministic JSON from embedded facts. The second
exits 0 for all four proposed tuples. The third **intentionally exits 1**:
only the allocator is listed at that version and instance. Input errors exit 2.
The SDK `default` instances are design probes, including the proposed hardware
store. The private E6 `services_hal` capture confirmed `default` for the stock
allocator, composer, mapper, Bluetooth HCI and both OMX interfaces.

| Probe | Framework 8 | Framework 202604 |
|---|---|---|
| Stock HIDL allocator 4.0 and composer 2.1 | Neither row | Neither row |
| Stock HIDL mapper 4.0 and Bluetooth HCI 1.0 `default` | Both listed | Neither HIDL row |
| Stock OMX 1.0 `IOmx/default` and `IOmxStore/default` | Both listed | Neither HIDL row |
| Stock HIDL Codec2 1.0/1.1 `software` | Both listed | No HIDL store row |
| Proposed AIDL allocator V1 and composer3 V2 | Both listed | Allocator V1–3; composer3 V4–5 excludes V2 |
| Proposed HIDL mapper 4.0 and Codec2 1.1 `default` | Both listed | Native mapper 5.0 and AIDL store V1–2 are distinct interfaces |

On 2026-12-24, extraction matched all four level 8 pins linked in §§1 and 5
(same digest above) and both level 202604 pins:
[Lineage 24.0](https://github.com/LineageOS/android_hardware_interfaces/blob/a0221f11248a924532444fc7de85d41998b9fe1e/compatibility_matrices/compatibility_matrix.202604.xml)
and [AOSP QPR2](https://android.googlesource.com/platform/hardware/interfaces/+/ad6c3f901a7d9bcd7129c59c6b2bd59348c8e356/compatibility_matrices/compatibility_matrix.202604.xml),
both SHA-256 `7520169c1cba424847daa97f3301a8b7bb25aba9556437f37d5eb36a9196ccc2`.
To check local copies, run from the repository root with `M` pointing to
`hardware/interfaces/compatibility_matrices` in either pinned Android 17 checkout:

```sh
python3 -B scripts/product/compare_hal.py --verify "$M/compatibility_matrix.8.xml" --verify "$M/compatibility_matrix.202604.xml"
```

Each `--verify` checks the raw XML digest and re-extracts selected rows. Only
supplied files appear in `verified_levels`; identical bytes cannot prove checkout
identity. The comparison uses literal version ranges and full instance matching.
It does not resolve merged matrices, inheritance, backward compatibility,
mandatory services, kernel rules or runtime registration. A missing row is a
review finding. The build and runtime gates below remain open.

`launch17_probe` separately checks allocator V2, composer3 V4, native mapper
5.0 and AIDL Codec2 V1 with example `default` instances. These four rows are
listed at 202604. The [pinned interface tree](https://github.com/LineageOS/android_hardware_interfaces/tree/a0221f11248a924532444fc7de85d41998b9fe1e)
provides AIDL definitions and `graphics/mapper/stable-c` provider utilities.
This identifies interfaces to evaluate if new providers are needed. No RK3566
implementation or 6.1 launch compatibility is implied. `--require-sdk` always
evaluates the original Android 14 proposal, independently of this probe.

Use the [Hardkernel 6.1.172 pin](https://github.com/hardkernel/linux/tree/3d9a2eac47af7496d54715c33045d89e9a27213b), `rockchip_defconfig` + `android-14.config` + [NEXUS fragment](../../kernel/configs/nexus_x88pro.config), and the matching DT and modules. This differs from Radxa's kernel above. Preserve the resolved `.config`, kernel release, compiler and module vermagic. Verify Binder, SELinux, DMA-BUF heaps, VOP2/HDMI, chosen GPU driver, MPP/RKVDEC2, IOMMU and SDIO modules against the actual build. [Compile evidence](../kernel/KERNEL_EVALUATION.md) establishes neither ACK/KMI compliance nor runtime operation.

For a genuine Android 14 vendor baseline evaluate **target FCM 8** and its kernel requirements. [Lineage 17 build rules](https://github.com/LineageOS/android_hardware_interfaces/blob/a0221f11248a924532444fc7de85d41998b9fe1e/compatibility_matrices/Android.bp) and [AOSP QPR2 rules](https://android.googlesource.com/platform/hardware/interfaces/+/ad6c3f901a7d9bcd7129c59c6b2bd59348c8e356/compatibility_matrices/Android.bp) associate matrix 8 with `kernel_config_u_6.1` or 5.15; matrix 202604 lists `kernel_config_c_6.18`. The 6.1 proposal depends on the upgrade path. Document real first API, vendor target and kernel FCM separately; never lower levels to silence failures. Check the generated matrices and actual kernel version/config at each stage.

The [offline ARM64 config check](KERNEL_BASE.md) found a SysRq requirement
in the Android 14 base. A separate configuration experiment matches all 282
applicable values and links successfully. Keep this build separate pending runtime review.

1. After product registration, source `build/envsetup.sh`, select the branch's registered `userdebug` lunch combination, run `m nothing`, then build the selected HAL packages and images. Record errors before changing dependencies.
2. On 14 run `m check-vintf-all target-files-package` ([build rules](https://android.googlesource.com/platform/build/+/refs/tags/android-14.0.0_r67/core/Makefile)); confirm equivalent targets on later branches. Inspect logs for both framework and device checks, kernel inputs and skipped checks. Run the branch's `check_target_files_vintf.py` against the resulting target-files ZIP. Require checks over system, system_ext, product, vendor and odm, including actual service instances and kernel data. Missing inputs or disabled enforcement leave this gate open.
3. Preserve the verified 14 vendor/ODM and kernel artifacts. Test 16 against those first, then repeat for 17 with the last passing set. Record each failing HAL/version/instance, rebuild the affected provider and rerun the entire check. Require runtime VTS Treble/VINTF and functional regression results before promotion.

## 5. Graphics and media proof required

The three FCM 8 files above and [QPR2 FCM 8](https://android.googlesource.com/platform/hardware/interfaces/+/ad6c3f901a7d9bcd7129c59c6b2bd59348c8e356/compatibility_matrices/compatibility_matrix.8.xml) list AIDL allocator 1–2, AIDL composer3 version 2, HIDL mapper options including 4.0 and HIDL `media.c2` component store 1.0–1.2. These entries guide interface selection; they do not prove every interface is mandatory or any service is present.

| Candidate | Blocking check |
|---|---|
| Mali-G52 Bifrost (T12) | Hardkernel [Bifrost Kbuild](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/drivers/gpu/arm/bifrost/Kbuild#L85) defaults to **`g29p1-12eac0`**, [JM UK interface 11.46](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/include/uapi/gpu/arm/bifrost/jm/mali_kbase_jm_ioctl.h#L171-L172). `rockchip_defconfig` selects Midgard; Bifrost defaults off and neither listed fragment explicitly enables it. Verify `CONFIG_MALI_BIFROST`, JM rather than CSF, final module/build flags and binding to `arm,mali-bifrost` before assuming this driver is present. Require matching Android EGL/GLES, gralloc/mapper and HWC3 with hashes and redistribution terms. Validate negotiated ABI, ELF dependencies and linker namespaces; the stock `g2p0` pair remains unproven. |
| Panfrost (T29) | Select Panfrost instead of kbase for the GPU, Mesa Gallium Panfrost, Rockchip DRM and minigbm. Android 14 [minigbm allocator](https://android.googlesource.com/platform/external/minigbm/+/refs/tags/android-14.0.0_r67/cros_gralloc/aidl/Android.bp) builds `android.hardware.graphics.allocator-service.minigbm`. Verify mapper and cross-device buffer import. The [14 DRM build](https://android.googlesource.com/platform/external/drm_hwcomposer/+/refs/tags/android-14.0.0_r67/Android.bp) lists `hwcomposer.drm_minigbm`; identify or port a compatible composer3 service, init rc and VINTF declaration before claiming HWC3. [16](https://android.googlesource.com/platform/external/drm_hwcomposer/+/refs/tags/android-16.0.0_r4/Android.bp) and [17](https://android.googlesource.com/platform/external/drm_hwcomposer/+/refs/tags/android-17.0.0_r1/Android.bp) expose `android.hardware.composer.hwc3-service.drm`; 17 links composer3 V5. Check branch ABI and declared service version before any backport. |
| Codec2 → MPP → RKVDEC2 | [Rockchip MPP](https://github.com/rockchip-linux/mpp/blob/9b56348cc61393c84662e6d6dd78feae67773a36/Android.bp) defines `libmpp` and `mpi_dec_test`. Separately source and pin RK Codec2 components, store service, XML capabilities, init and policy. Verify `/dev/mpp_service`, heap access, DMA-BUF imports, strides, YUV formats and fences through decoder → gralloc → display. Reject mandatory `/dev/ion` dependencies. A successful standalone MPP decode would still leave Android integration untested. |

**Later hardware gate only:** require the [recovery checks](../recovery/RESTORE_STOCK_FIRMWARE.md) and explicit approval first. Capture SurfaceFlinger renderer, composer registration, plane use, HDMI modes/hotplug and frame timings; start with linear buffers before AFBC. Compare H.264, HEVC and VP9 playback at 1080p and supported 4K profiles using the same clips per stage. Record selected `c2.rk.*` component, decoder activity, dropped frames, A/V sync, CPU and thermal behavior; exclude software fallback. Recheck Wi-Fi, Bluetooth, remote, suspend and enforcing SELinux. Keep the last passing stage if a regression remains. **No stage has passed these gates on this unit.**

## Source pin, checked against the live refs (2026-12-29)

`ADR-001` names `android17-qpr2-release`. That is **not a current branch**: a refs
listing of `platform/manifest` today returns only two Android 17 heads,
`android-17.0.0_r1` and `android-17.0.0_r2`. This confirms the note above rather
than contradicting it — QPR2 was described as a moving branch, and it has since
been replaced by the release tags.

**What was actually initialised.** `repo init` against
`https://android.googlesource.com/platform/manifest`, branch `android-17.0.0_r2`,
with `--depth=1 --no-tags`. The resolved manifest is **1089 projects**. That pin
is a tagged release, so it does not move under us, which is what a reproducible
build needs.

**Tooling, installed without touching system packages.** `repo` 2.75 was fetched
into `~/bin`. `apt` on this host is already broken by a pre-existing
systemd dependency conflict and was not repaired, because `--fix-broken` would
change system packages on a shared machine. `ninja` and a host JDK are still
missing; modern AOSP builds take the JDK from the in-tree `prebuilts/jdk`, and
`ninja` will come from the tree or a user-space install rather than `apt`.

**Resource position, measured not assumed.** 31.3 GiB RAM, 32 GiB swap, 4 CPUs,
301 GB free. The preflight's 64 GB and 400 GB figures are the official floor, so
this build is an attempt below the floor, and it is recorded as such until it
either completes or fails.

### Disk is the binding constraint, measured

The sync trajectory on 2026-12-29, `android-17.0.0_r2`, `--depth=1`:

| Moment | `$HOME/aosp` | Free on `/` |
|---|---|---|
| after `repo init` | 22 MB | 301 GB |
| 1 min into sync | 6.5 GB | 295 GB |
| ~7 min | 60 GB | 242 GB |
| ~15 min | 132 GB | 170 GB |
| partial, after a retry | — | 159 GB |
| after a `--force-sync` retry | — | 144 GB |

Two things are worth stating plainly:

1. **The source alone is already about 130 GB**, dominated by `prebuilts` (51 GB)
   and `external` (28 GB). The published 250 GB figure for source assumes a full
   history checkout; a shallow one is smaller but nowhere near small.
2. **A build output directory is a second large allocation.** On a host with 144 GB
   free, finishing the source and then producing a full `aosp_arm64` output is not
   obviously possible.

**The rule this project will follow**, because the machine is shared with unrelated
workloads that must not be starved:

> Stop any AOSP operation the moment free space on `/` falls below **60 GB**, and
> record where it stopped. Do not delete another user's data to make room.

**Two interruptions, both recorded rather than glossed over.** The first sync was
launched with `nohup … &` inside an SSH session and died when that session closed,
leaving an incomplete checkout. The retry then met a stale `index.lock` from the
killed process. Both are ordinary operational failures; what they cost is time and
some redundant transfer, not correctness, because `repo sync` is resumable.

### Measured: the build does not fit in 32 GB (2026-12-29)

The source now checks out and the build system bootstraps, but the full build does
not run on this host. Measured, not estimated:

| Moment | RAM used | Swap used | Memory stall (`full avg10`) |
|---|---|---|---|
| idle host | 2 GB | 0 | ~0% |
| `soong_build` analysing the tree | **29.4 of 32 GB** | **14.8 of 32 GB** | **25.7%** |

`soong_build` peaked at **26 GB RSS** after 26 minutes of CPU, the machine went to
**2.6 GB available**, and a quarter of all time was lost to memory stalls. The run
was stopped deliberately rather than letting the OOM killer choose a victim on a
machine that also runs unrelated services. The host recovered to 30 GB available
and 0.02% stall within a minute.

**Why a smaller target does not help.** `soong_build` parses and analyses the
**whole tree** before any target is selected, so building one module costs the same
memory as building everything. There is no `-j` to lower and no module to pick that
avoids it. That is the difference between this and a kernel build, which scales with
`-j` and fits comfortably.

**What did work, and is worth keeping:**

| Step | Result |
|---|---|
| `repo sync -c -j4 --depth=1 --no-tags --partial-clone --clone-filter=blob:limit=10M` | **success**, 164 GB tree, 138 GB free |
| `source build/envsetup.sh` | ok |
| `lunch aosp_arm64-trunk_staging-userdebug` | ok — note `release_config_map.mk` is an empty file in this branch, so a release name must be given explicitly |
| `m nothing` → Soong compiled itself | reached 742/743 targets |
| `soong_build` graph generation | **not viable at 32 GB** |

**Conclusion.** Phase 5 cannot proceed on this host as configured. The blocker is
memory during a single-threaded analysis step, not disk, not CPU count, and not
anything a build flag can change. The honest options are a host with more RAM, or
building elsewhere — both outside what this project has.

**And the margin is worse than the RSS figure suggests.** The same run held
14.8 GB in swap, so its working set was about 40 GB on a 32 GiB machine. The
owner's instruction is that swap must not be used because it slows the host, and
under that rule the run does not merely strain the machine — it does not fit at
all. Swap is not a legitimate escape hatch here and has not been counted as one.

### Attempt to cap `soong_build` memory with the Go runtime limit (2026-12-29)

Soong is written in Go, and Go has a documented soft memory limit, so this looked
like the one lever that could make Phase 5 viable on 32 GB.

**Research first.** The Go GC guide states that `GOMEMLIMIT` sets a maximum on the
memory the Go runtime uses, defined as `Sys - HeapReleased`, and that setting
`GOGC=off` together with a limit "represents a maximization of resource economy"
because the collector then runs only as often as needed to stay under the limit.

**Test 1 — limit ineffective.** `GOMEMLIMIT=12GiB GOGC=off m nothing` reached
**28 GB RSS** with 9.8 GB of swap and ~26% memory stall. The cap did nothing.

**Why, measured rather than guessed.** Reading the running process's
`/proc/<pid>/environ` showed `GOMEMLIMIT` and `GOGC` **absent**. Soong does not
inherit the caller's environment: `build/soong/ui/build/soong.go` builds
`invocationEnv := make(map[string]string)` — an empty map — and passes only that
to the primary builder. The variables never reached the process that needs them.

**Test 2 — patched the map, still ineffective.** `invocationEnv` was extended to
forward `GOMEMLIMIT` and `GOGC`, soong was rebuilt, and the run repeated. The
variables were **still absent** from the running `soong_build`, and RSS still
passed 12 GB before the run was stopped. So that map is not the path through which
the final `soong_build` is launched, and the actual launcher was not located in the
time available.

The patch was **reverted** (`0` occurrences of the marker, file restored from the
backup taken before the edit) so the tree stays faithful to upstream.

**Conclusion.** The memory cap remains unavailable and unproven. Phase 5 stays
blocked on memory, now with a precise reason: it is not that Go cannot be capped,
it is that AOSP launches `soong_build` with a curated environment and finding the
right seam needs more work than a single edit.

### The build runs above 64 GB (2026-12-30)

The host was enlarged again at the provider: **`MemTotal: 65841464 kB` (61.3 GiB),
4 CPUs, 678 GB disk**. With that, the step that failed at 32 GB completed:

| Stage | 31.3 GiB host (2026-12-29) | 61.3 GiB host (2026-12-30) |
|---|---|---|
| `repo sync`, `lunch` | ok | ok |
| **`soong_build` analysis** | **26 GB RSS, 14.8 GB swap, 25.7% stall — stopped** | **completed**, ~14 GB in use, no swap pressure |
| ninja compile phase | never reached | **running**, 15,882 of 240,300 targets at the first check |

That is the measured difference the extra memory makes: the blocker was a
single-threaded analysis step, not parallelism or disk, and it is now crossed.

**Disk is the constraint to watch, not memory.** Free space fell 324 → 300 GB in
about 15 minutes of compiling. A 60 GB floor is enforced by a watchdog in the
build's own process tree (`scripts/build/aosp-build-guard.sh`), for the same reason
the sync guard exists: the rule was already written down on 2026-12-29 and was not
enforced, because it depended on someone watching a terminal.

**This is not yet a Phase 5 pass.** A build that completes is the gate; a build that
completes *and boots* is what the phase asks for. Nothing here claims either yet.

### Resuming an interrupted build (measured 2026-12-30)

The build runs in a `tmux` session, which survives an SSH disconnect but **not a VM
reboot**. `m` is incremental, so a resumed build re-uses everything already compiled
in `out/` and continues rather than restarting.

```sh
cd ~/aosp
tmux new-session -d -s aospbuild "bash -lc '
  cd \$HOME/aosp
  source build/envsetup.sh >/dev/null 2>&1
  lunch aosp_arm64-trunk_staging-userdebug
  m -j4
' > \$HOME/aosp-build.log 2>&1"
```

Progress is visible without re-running anything:

```sh
grep -oE '\[ *[0-9]+% [0-9]+/[0-9]+' ~/aosp-build.log | tail -1
grep -cE '^FAILED:' ~/aosp-build.log      # must stay 0
df -h /                                    # watch this, not memory
```

The product directory is `out/target/product/generic_arm64`. Verify the result with
`scripts/build/check-aosp-artifacts.py` rather than the exit status — a build can exit
0 without producing images, and this project has already been caught trusting a
tool's success over the bytes.
