# Build ledger

Chronological record of every build, measurement and host experiment in the
project, newest first. Entries are preserved as written; each one states its own
result and evidence class.

- Narrative summary, current build state and the artifact tables:
  [BUILD_HISTORY.md](../../BUILD_HISTORY.md)
- Dated recovery measurements: [docs/recovery/EVIDENCE_LOG.md](../recovery/EVIDENCE_LOG.md)
- RAM-boot conclusions: [docs/recovery/RAM_BOOT_READINESS.md](../recovery/RAM_BOOT_READINESS.md)

## Entry inventory

Counted before this page was created, so later additions can be checked against
it. A "bullet" is one top-level `- ` item; the table below is a row.

| Section | Bullets | Table rows |
|---|---|---|
| 2026-12-25 live capture and DTB reconciliation | 9 | 0 |
| 2026-12-24 host checks | 28 | 0 |
| 2026-12-25 live address capture (read-only) | 10 | 0 |
| Build ledger (table) | 0 | 8 |
| kernel-nexus-2 (artifact table) | 0 | 6 |
| **Total** | **47** | **14** |

The root [BUILD_HISTORY.md](../../BUILD_HISTORY.md) keeps the six-row
`kernel-nexus-2` artifact table, so the ledger holds 8 table rows and the two
files together hold 14. Append new entries under the right date heading and
update this inventory.

Split check: the source was one 316-line `BUILD_HISTORY.md` holding 47 bullets and
14 table rows. After the split the ledger holds all 47 bullets and 8 rows and the
root page holds the 6 `kernel-nexus-2` rows; no bullet, row, hash or date was
dropped.

## 2026-12-25 live capture and DTB reconciliation

- **Wired logging config review:** after explicitly pinning the inherited GMAC,
  PHYLIB and IP_PNP settings, fresh VM `olddefconfig` output matched the
  compiled diagnostic config byte-for-byte (`afe3d2f0…`). The derived isolated
  config retained `8c0afd7c…`. No recompile. `fdtget` confirmed Ethernet disabled
  in both lab DTBs (`71ebb9b3…`, `54d71ae3…`). No wired log delivery tested.

- **Live hardware reconciliation (read-only):** the unit reports 6 GiB physical
  DRAM as three banks (130 MiB + 3.605 GiB + 2 GiB above 4 GiB; top
  `0x180000000`). Stock `/proc/meminfo` `MemTotal` 7,887,496 kB exceeds managed
  RAM by exactly 2,097,152 kB because the vendor accounting double-counts the
  >4 GiB bank; the boot log states `Memory: 5785448K/6010880K available`.
  Live state is recorded in [LIVE_HARDWARE_STATE.md](../../docs/recovery/LIVE_HARDWARE_STATE.md).
- **Live ramoops warm-reboot test PASS:** wrote marker
  `NEXUS-PMSG-PROBE-20261225-A1` to `/dev/pmsg0`, issued `adb reboot`; the unit
  returned in about 18 s with a new boot ID and `sys.boot_completed=1`.
  `/sys/fs/pstore/` held `console-ramoops-0` (390,400 B, full 3,672-line prior
  boot log) and `pmsg-ramoops-0` (262,132 B, marker present). Post-reboot
  hashes of `boot`, `misc`, `uboot` and `recovery` matched the backups and the
  BCB at `misc+0x4000` was still 32 zero bytes. Captures contain the unit
  serial and stay outside the repo. Cold power-cycle persistence is unverified.
  See [BOOT_LOG_CAPTURE.md](../../docs/recovery/BOOT_LOG_CAPTURE.md).
- **4.19 diagnostic config fragment/checker:** added the missing
  `CONFIG_SECURITY_DMESG_RESTRICT=y` (stock leaves it unset), removed the
  incorrect `dump_oops=1` cmdline requirement (it is the ramoops parameter
  default, not a DT property), and validated the fragment against the real
  stock `/proc/config.gz` merged config. Regression tests pass. The hardware
  boot gate is unchanged: stock 4.19 has no `CONFIG_KEXEC`, and the work so far
  has no USB fastboot host bridge or serial console.
- **6.1 diagnostic profile policy/checker (host-only):** explicitly pinned
  the FIQ debugger (`ttyFIQ0`), PSTORE/ramoops, legacy KEXEC and NETCONSOLE
  in `kernel/configs/diagnostic.config`, with KEXEC_FILE, CRASH_DUMP,
  NETCONSOLE_DYNAMIC, block access and SysRq forbidden.
  `check-x88-config.py --diagnostic` now runs in `build-diagnostic-kernel.sh`
  before and after compilation; unit tests pass. The follow-up VM rebuild
  below is the first post-policy artifact.
- **6.1 diagnostic kernel rebuild PASS (host-only/QEMU):**
  `build-diagnostic-kernel.sh` at pinned `3d9a2eac47af7496d54715c33045d89e9a27213b`
  passed the `--diagnostic` checker before and after compilation. Resolved
  config 210,685 bytes SHA-256
  `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`;
  `6.1.172-nexus-diagnostic` Image 35,823,624 bytes SHA-256
  `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee`.
  Raw `smoke-qemu.sh` reached the exact PID 1 and IDLE markers under QEMU
  8.2.2 (the VM's pre-extracted toolchain, added to PATH/LD_LIBRARY_PATH for
  the run, since it is not on the non-login PATH) with no
  panic/oops/BUG/internal-error line (serial log 23,083 bytes,
  SHA-256 `83f85d9a16d2e67703dd6a275e627044b9192679a72ca56c1d0f832d69c828e7`).
  The log shows `Registered FIQ tty driver`, `console [netcon0] enabled` /
  `netconsole: network logging started`, Mali loaded and netconsole boot.
  Emulator-only warnings remain SiP DRAM-map shared-memory errors, CPU0 DVFS
  init failure, RGA IOMMU bind failure and missing `regulatory.db`. Packing
  the Image with the pinned 262,243-byte ramdisk under the original FIQ lab
  profile produced 36,411,392-byte `layout.img` SHA-256
  `afa3e24dd850e40c49674e6d41be20b83cb7fb971acef9bb937fefcfac5aa0c4`,
  `resource.img` `9221e572d389e0b02d17ecbe2e03fd7fba42069c19c26f92a20d258ac3f3f9c0`
  and lab DTB `71ebb9b3621a9517ef98ff73dff4889879c14d8c41be0ad207cecaca30b40ef0`.
  `check-boot-memory.py` returned 1 (BLOCKED): `text_offset=0` fails 2 MiB
  alignment, literal ranges overlap `second`/ramdisk/DTB/stock CMA, and the
  reference copy/reservation overlaps are 34,246,664 / 35,256,320 bytes.
  `smoke-packed.sh` verified all four extracted payloads and reached PID 1
  and IDLE (serial log SHA-256
  `a9c63606edf379dcaa434873467cde5c7794df40b3cf2b5212e7895134abe6d6`).
  Host/emulator only; no partition transfer or hardware boot.
- **Post-policy `uart2` fallback pack (host-only/QEMU):** packing the same
  Image and ramdisk with `boot-layout-lab.sh` profile `uart2` produced a
  36,411,392-byte `layout.img` SHA-256
  `162166d7657095bbc4591b9687fb90a5457f4e2d2c6fa3d179c0b908627c5582`,
  `resource.img` `1bd273f026cc118717cd0b357cb7365cefb93988e6f89d069879225782915794`
  and lab DTB `54d71ae31db9cc2129cde45350e4a176a7e96a94a32caa5e07eaf4f31514ec1d`.
  `check-boot-memory.py` again returned 1 (BLOCKED) with the same copy and
  reservation overlaps and literal second/ramdisk/CMA overlaps; DTB overlap is
  158,571 bytes. `smoke-packed.sh` verified all four extracted payloads and
  reached PID 1/IDLE (serial log SHA-256
  `e00bb14d0090eac6ddb48d016cc79eab8457a0b9c3e990c5bf2594629472a5bc`).
  QEMU virt supplies its own DT, so this exercises packing only, not UART2.
- **Isolated profile after the policy update:** dry `olddefconfig` from the
  fresh diagnostic config with the updated `isolated-off.txt`
  (`KEXEC`/`KEXEC_FILE`/`CRASH_DUMP` excluded) produced resolved config SHA-256
  `8c0afd7c726753160e81062e01de998f1d2a3e8daf079f22b5ef37f20cd47734`,
  identical to the linked earlier isolated candidate, and
  `check-x88-config.py --isolated` passes. `build-isolated-diagnostic.sh` now
  pins `afe3d2f0…`; its wrapper guard test rejects a mismatched base before
  any compile or Image creation.
- **Pinned Hardkernel 6.1 DTB build PASS (compile only):** compiled the board
  DTS at commit `3d9a2eac47af7496d54715c33045d89e9a27213b` with
  `scripts/build/build-nexus-dtb.sh`. Added the live three-bank `/memory`
  node, set `drm_logo`/`drm_cubic_lut` reserved-memory ranges from live, and
  added `supports-emmc`. The previously reported unresolved labels
  `mipi_csi2_hw` and `dmc_fsp` exist in 6.1 `rk356x.dtsi`; `/chosen`,
  `fiq-debugger`, aliases and `linux,cma`/`ramoops` come from
  `rk3568-android.dtsi`. Compiled DTB 158,427 bytes, SHA-256
  `96838dc9f11fa99d1511eea7db5f912b7bb97282ae60dc2471e8761283a00568`
  (board DTS SHA-256
  `a80e9e85667514f97326b90138be7cba498c9c5ed8761b68a9fc4f52910dddf3`).
  Build script and guard tests now enforce memory/reserved-memory, console,
  eMMC and supported OTG quirk values. `snps,xhci-trb-ent-quirk` is a vendor
  4.19-only property with no parser in the pinned 6.1 tree and is documented
  as omitted. The DTB was not booted or transferred; see
  [LIVE_DT_RECONCILIATION.md](../../docs/recovery/LIVE_DT_RECONCILIATION.md).

## 2026-12-24 host checks

- [Restricted SysRq FCM 8 experiment](../../docs/android/KERNEL_BASE.md): two
  incremental links, 282/282 applicable Android 14 requirements matched.
  Images differ only at the GNU build ID. New Wi-Fi modules passed 235
  versioned import checks and disposable signing tests. No loading tested.
  VM preflight still blocked: 8,319,787,008 bytes physical RAM, 344,662,925,312
  bytes free on the shared volume, `repo` absent. No platform sync attempted.
- A separate FCM 8 copy enabled only `SERIAL_AMBA_PL011` and its console for
  QEMU virt. Config `7060abf59741a438f03b162215f321304c249d435fba77d28b07141e6b385a48`
  still matched 282/282; Image `ddfeafc5b57abf27770885e5722a2d0436526e857a4820a252a00c46f0a67e27`.
  With the pinned diagnostic initramfs, `smoke-qemu.sh` profile `fcm8-pl011`
  observed `6.1.172-nexus-x88-test`, PID 1 and IDLE. Serial SHA-256
  `e1fd6fd694f6cbf5d8cac1dac36a3cb33f7982ac22671e5c07e8c6e523de41ab`.
  Debug directory, SiP memory, DVFS, RGA IOMMU, clock and regulatory database
  errors remain. No Android userspace or X88 hardware was exercised by QEMU.
- Follow-up section hashing of the two FCM 8 hardened `vmlinux` files found
  section-content differences only in `.notes` (the 20-byte Build ID) and
  three debug sections; all other sections matched. The
  `.debug_str` difference is one `DW_AT_comp_dir` path token (3 bytes longer)
  at different merged positions; the other 293,309 strings match in order.
  Clang/LLD mini-builds changed Build ID with debug paths and matched after
  `--strip-debug` or `-fdebug-prefix-map`. Full-kernel prefix-map rebuild
  remains untested; both original artifacts and digests were preserved.
- Diagnostic lab isolation helper: synthetic malformed/tampered-tree tests
  passed locally and on the VM. The check passed for both VM-built lab DTBs.
  Re-running `uart2` packing with the reduced kernel and pinned ramdisk
  reproduced the exact 18,401,280-byte layout SHA-256 `d27d0cfa…`, resource
  and DTB hashes; no board transfer or boot. Hardware readiness stays blocked.

- Reduced diagnostic `6.1.172-nexus-diagnostic` linked after incremental rebuild
  with RKX110/X120, RK630 and legacy USB PHY removed. Config SHA-256
  `8c0afd7c726753160e81062e01de998f1d2a3e8daf079f22b5ef37f20cd47734`;
  Image 17,813,512 bytes, effective 18,677,760, SHA-256
  `6c33ff01af17dc3633e1b1f2495eb160ff0f9adc4ea069ffe135857c5991b32b`.
  Two UART2 packs using independently built identical ramdisks matched at
  18,401,280 bytes, SHA-256 `d27d0cfa4a1b9285b62b2b24cd2667b0670fb588fd1fc139473f4578a9f056d9`.
  Lab DTB SHA-256 `3b02f0a4e7acc2a3c0481ed6a19f5d5112e8b919187fd08585a5ebfe9fae05a6`.
  Unpacked payloads matched before and after QEMU virt PID 1 and IDLE;
  log SHA-256 `9c2707a79e5951862dd242b752c74c7f09f8e7f401210e8eb86771b36d682507`.
  The log reports a SiP DRAM map shared-memory error and CPU0 DVFS init
  failure. The emulator exercised PL011 only; board firmware, clocks, UART2
  and loader behavior remain unverified. No board transfer or boot.

- Isolated Ubuntu amd64 Rust `1.75.0+dfsg0ubuntu1-0ubuntu7.4`: the missing driver came from `libstd-rust-1.75`. Formatting, three unit tests, strict Clippy, frozen release build and four CLI tests passed. Local binary SHA-256 `e5e57a75428a9620666ca08abd9c1e01332e6bdf1206651d39185f86d059d739`. Verified copies of the fresh baseline, G52 and hardened Images against their recorded hashes in one invocation (0.789 s wall time, single VM sample). No signing integration or system installation.
- Rechecked hardened configuration and all three corresponding Wi-Fi ABI sets. Pinned Bluetooth matcher retained USB 8821C and selected the UART 8821CS row only after the experimental patch. Normalized 36,409,344-byte layout passed extraction and QEMU PID 1/IDLE with all four payloads unchanged. Nominal load overlap warning remains open.

- Revised exact-unit hardened build with `ROCKCHIP_MMC_VENDOR_STORAGE` excluded **PASS**: kernel release `6.1.172-nexus-x88-test`, config SHA-256 `cc71e27d5bd1629da97c87b0fe0c16c2ad1dffb8385341821940396a18636690`, Image SHA-256 `fb06710b059267e06ac121214e755dd5b4aa7eda78f33cd54108223942078d32`. The resolved config retained forced module signatures, FORTIFY, hardened usercopy and the selected hardening settings; the disposable public certificate was embedded and no reusable private key was retained. Matching rtw88 modules passed firmware, dependency and ABI validation for `6.1.172-nexus-x88-test`. This is compile and offline ABI evidence only; vendor-storage identity/calibration, module loading and hardware behavior remain untested.

- Experimental Bifrost G52 kernel linked in `gpu1`: Image 35,774,472 bytes, SHA-256 `08f2d85bd1227369e881cc0fe1c63e9c9092c8439b45ec584f8a50f742c16e84`; config SHA-256 `0e44acd877e5aa07cb9d5d07e650cb206f93675df4abec83411fc9864c7e8b0c`. Linked `vmlinux` contains `g29p1-12eac0`. Matching rtw88 export passed current ABI/dependency/firmware validation: 235 versioned imports. No X88 DT binding or Android EGL/GLES/mapper pairing tested; no runtime rendering.

- Two normalized diagnostic packs compared identical (36,409,344 bytes, SHA-256 `4ace0e76643e7f770cb6503c7c0a9137be71ccb20048211a7825d03e5287dae7`). All four extracted components matched. QEMU virt again reached PID 1 and IDLE with the extracted kernel and ramdisk (serial SHA-256 `89fd7b16b28f0acce96d1cf4e1a9bf92d9d01da4869a4d10f80843355fe2b1f1`). No loader or physical DTB test.

- The original diagnostic fixture passed `smoke-packed.sh`: the pinned unpacker recovered kernel, ramdisk, RSCE and DTB byte-for-byte. The extracted kernel and ramdisk reached PID 1 and IDLE on QEMU virt; all four hashes still matched after exit. Serial SHA-256 `3cc80a456dfcdc1b8e727d274501eb449d2a2fec4fe9c58594f43b4d657d15b7`.
- After `fdtput` edits, 13 status properties had nonzero padding. Rewriting the lab DTB with `dtc` on two hosts produced SHA-256 `f7ce5a18e78763c32ce305cfd231c6be64d9f5050615f9c6215fff2c07284f84`. Decoded DTS stayed identical on the local host. The baseline DTB remains unchanged.

- Initial hardened full build (profile before MMC vendor backend exclusion) **failed** compiling `drivers/soc/rockchip/sdmmc_vendor_storage.o`: Clang reported `__bad_copy_from` at `include/linux/thread_info.h:228`. No image passed. The revised experiment excludes `ROCKCHIP_MMC_VENDOR_STORAGE` while requiring normal `MMC_BLOCK`, `FORTIFY_SOURCE` and `HARDENED_USERCOPY`. A fresh compile is required. Check device identity, radio calibration and other vendor consumers before considering this profile for hardware.

- Diagnostic kernel `6.1.172-nexus-diagnostic` compiled: Image 35,821,576 bytes SHA-256 `2fef73bf285c7645d27a7d0a618a55c431204ce579c946ec923d533740edaf83`, config `7e2a16c51c20af82391f063fe7330ebb598058b6949c6484f6ba9d165e4fdbcc`. Diagnostic v2 layout passed (36,409,344 bytes, `305e0818e0bdb24ec08bf9c76479cea883ff57788c82ec1cc41c214f197c5d45`). Reference screen: alignment failure and 35,256,320 bytes of staging overlap. Host only.
- First QEMU 8.2.2 `virt,gic-version=3` run **failed** before userspace. The DT advertised HVC; `rockchip_drm_init` called `rockchip_gem_get_ddr_info` → `sip_smc_get_dram_map` → `__arm_smccc_smc`, raising an undefined instruction. The kernel panicked at 2.44 guest seconds. No physical hardware conclusion follows.
- QEMU 8.2.2 `virt,gic-version=3,virtualization=on` **PASS for PID 1 startup** with the same kernel and ramdisk. Virtual DT advertises SMC. Two Cortex-A55 CPUs, 1 GiB RAM, PL011 serial, no drives or NIC. Exact `NEXUS_DIAG: PID=1 machine=aarch64 release=6.1.172-nexus-diagnostic` then `NEXUS_DIAG: IDLE`, no fatal markers before the 75-second host timeout. CPU DVFS initialization, RGA IOMMU binding and regulatory.db loading failed in this environment. QEMU passed raw Image and initramfs directly with its own DTB; the X88 DTB, packed boot image, bootloader, Android and peripherals were not exercised.
- Both baseline rtw88 exports passed the enhanced firmware and dependency checks: only `rtw_8821c` requests `rtw88/rtw8821c_fw.bin`; the driver archive copy matches the pinned linux-firmware digest. Both builds still pass 235 versioned import checks.
- QEMU serial evidence SHA-256 `5eaba23c0fd7063afb767c4c4a9b53d707c74357f2d7728fe20666b4369ee005`: two processors started at EL2. Rockchip DRAM map requests returned errors twice without a fatal exception. `/init` started at 3.154 guest seconds. This timing is not a box performance measurement.

- Fresh baseline, pinned Hardkernel `3d9a2eac`, fixed build timestamp/user/host: Image 35,956,744 bytes `0d5f75bdbb262755e6d1410def5fb3943752ff96ce8b637ce06681cc55db222b`, config `333f8e98d3492168805d64cf5a900fb8e5b1b2b3358db2a12a75ef0a64457a9e`. All seven manifest entries passed. Three cyttsp5 configuration warnings remain. Wi-Fi ABI: 179 kernel and 56 peer imports passed. This baseline still uses Midgard.
- Two independent layout runs with that same kernel and matching diagnostic ramdisks produced identical 36,544,512-byte host fixtures, SHA-256 `ce9ba35ffe088301d01c91e016c340329b7864723c6648ac1d4ed9854571be3c`. Eight changed-byte trials rejected, including both DTB slots. No device transfer. Kernel reproducibility is separate and unresolved.
- Verified both saved GPTs and all 15 partition extents. [Bluetooth UART matcher and four objects](../../kernel/bluetooth/README.md) passed in an isolated source export. No live transport or firmware load tested.

- `configure-x88.sh` PASS on Hardkernel `3d9a2eac`: exact-unit Bifrost + hardening `.config` SHA-256 `65270243db6fce05599b5edbf35822b370a18d0848591ae4c97d423f99a81f8c`. Unhardened G52 configuration correctly rejected on 19 settings. Configuration only; no linked hardened kernel yet.
- `test_wifi_modules.sh` PASS: four existing unsigned baseline rtw88 modules signed as temporary copies. All original payloads compared byte-for-byte; four valid signatures accepted and four altered payloads rejected offline. Kernel trust and module loading untested.
- [Early boot investigation](../../docs/hardware/BOOT_CHAIN_ANALYSIS.md#stored-loader-evidence-2026-12-24): both stock FIT copies identical, all 12 component SHA-256 checks passed. No device access.

- `check-g52.sh` PASS: isolated Bifrost GPU archive contains `mali_kbase_core_linux.o` (g29p1-12eac0) and `platform/rk/mali_kbase_config_rk.o`. Resolved config SHA-256 `0e44acd877e5aa07cb9d5d07e650cb206f93675df4abec83411fc9864c7e8b0c`. Full kernel linkage, EGL/GLES pairing and device rendering remain untested for this profile.

- `5a863fc`: streamed all 39 stock archives on the VM, verified 18 image hashes and sizes including 22 contiguous super pieces. Matching DTBs at offsets 32147456 and 37787648. No restore performed.
- Diagnostic initramfs: two VM builds matched SHA-256 `fc7957529e3d94b05264c968ddbcf7f2e8b5147a3de07cc3a052a2bcb904df33`. QEMU user mode rejected non-PID-1 execution as expected. This does not establish a kernel boot.
- VM signing rehearsal: systemd DynamicUser, tmpfs and private network; synthetic 4096-byte input, SHA256_RSA4096 AVB footer verified, one-byte change rejected. No production key or OTA.

## Build ledger

| Date | Build ID | Commit | Manifest | Result | Notes |
|---|---|---|---|---|---|
| 2026-12-21 | kernel-toolchain-1 | Rockchip `develop-6.1` `77168c8d` | `rockchip_defconfig` | PASS (compile only) | Linux 6.1.172, clang/LLVM, 33:42 wall, 1.8 GB peak RSS. Toolchain check, not a product build. Boot NOT TESTED |
| 2026-12-21 | kernel-android14-1 | Hardkernel `rk35_14.0.0_master` `3d9a2eac` | `rockchip_defconfig` + `android-14.config` | PASS (compile only) | Linux 6.1.172, clang 18.1.3, 39:46 wall, 2.36 GB peak RSS, `Image` 36,827,144 bytes, 4 modules. Boot NOT TESTED |
| 2026-12-22 | kernel-nexus-1 | Hardkernel `rk35_14.0.0_master` `3d9a2eac` | `rockchip_defconfig` + `android-14.config` + `nexus_x88pro.config` | PASS (compile only) | `6.1.172-nexus`, `Image` 35,956,744 bytes, peak RSS 2.29 GB. Plus rtw88 SDIO modules (`lwfinger/rtw88` `f1dd7c3a`): 4 modules, 0 warnings. Boot NOT TESTED |
| 2026-12-22 | npu-module-experiment | Hardkernel `3d9a2eac` | Server-only NPU module | FAIL | `modpost`: undefined `iommu_get_dma_cookie` in `rknpu.ko` (server build log 2). |
| 2026-12-22 | npu-builtin-experiment | Hardkernel `3d9a2eac` | Server-only NPU built in, NPU enabled in DT | PASS (compile only) | Server run 3: `Image` 35,958,792 bytes, SHA-256 `51540600f1c543fc6e844737c1b4af3c072a85e980d772d5f1c579f9e7d73a3a`. Same release string as `kernel-nexus-1`. Keep separate from the NPU-off repository configuration. Boot NOT TESTED. |
| 2026-12-24 | dtb-guards-1 | Hardkernel `3d9a2eac`, NEXUS DTS `e61f118` | [Board checks](../../scripts/build/README.md), dtc 1.7.0 | PASS (compile only) | 158,305 bytes, SHA-256 `bfc3942e81a016516a1f720d59fb8ec9233ae8ba86ae1c767933188904322144`. 16 warnings in included SoC files. A disposable DTS with `vccio1` on 3.3 V was rejected. Boot NOT TESTED. |
| 2026-12-24 | bt-h5-objects-1 | Hardkernel `3d9a2eac` | [Isolated serdev + Realtek H5 experiment](KERNEL_EVALUATION.md#rtl8821cs-bluetooth) | PASS (four objects only) | UART controller ID and DT matching unresolved. Kernel link and device NOT TESTED for this config. |
| 2026-12-24 | kernel-nexus-2 | Hardkernel `3d9a2eac`, rtw88 `f1dd7c3a` | NPU off, Android 14 + repository fragment | PASS (compile only) | `6.1.172-nexus`, four in-tree modules and four Wi-Fi modules. [Artifact checks](#kernel-nexus-2). Boot and Wi-Fi loading NOT TESTED. |

## kernel-nexus-2

Fresh output directory, Clang 18.1.3, exit 0. The build started before the final wrapper safeguards landed. The fragment and Kbuild matched `cd10801` byte for byte. The compile log had three `cyttsp5` touchscreen Kconfig warnings. `Image` has the same size as `kernel-nexus-1` but a different digest. Bit-for-bit reproducibility remains unverified.

All four Wi-Fi modules reported `6.1.172-nexus` and the SDIO module advertised `sdio:c*v024CdC821*`. All 235 versioned imports from `modprobe --dump-modversions` matched the kernel and rtw88 `Module.symvers` files. Re-reading the image and modules reproduced the build log digests.

| Artifact | SHA-256 |
|---|---|
| Resolved `.config` | `333f8e98d3492168805d64cf5a900fb8e5b1b2b3358db2a12a75ef0a64457a9e` |
| `Image` (35,956,744 bytes) | `90663c32f54c888e2fff9058eaa72c3b1672fe2496f0e1621806a0d91a35e014` |
| `rtw_core.ko` | `acda41b03a0acd47a9a3601bc371acfb08c2b2612ddf8af4aa5df4d5ce6f0a4b` |
| `rtw_sdio.ko` | `21d6ac2c76ead1407a68eb39d8395afb1f616f12d476c0a6571ac3ebb8e2e6db` |
| `rtw_8821c.ko` | `629b50147008e699e9865120342de4041c78c89877c878f737bcdee052b2cfe6` |
| `rtw_8821cs.ko` | `efba3901418fc0a39ae60b58c161e293a4521c34b5910dd47709224cef6587ca` |

## 2026-12-25 live address capture (read-only)

- **Old blocker explained with live data.** Read the stack U-Boot environment
  and stock header while the unit idled between modes (no write, no flash, no
  mode change by this work):
  - U-Boot strings: `kernel_addr_r=0x00a80000`, `kernel_addr_c=0x04080000`,
    `kernel_addr_no_low_bl32_r=0x00280000`, `fdt_addr_r=0x0a100000`,
    `ramdisk_addr_r=0x0a200000`. Live `Kernel code` starts at `0x00280000`,
    matching, so the strings describe the executing loader.
  - Stock `boot` header (first MiB): kernel 31,318,024 @ `0x10008000`,
    ramdisk 822,484 @ `0x11000000`, second 5,641,728 @ `0x10f00000`,
    dtb 108,583 @ `0x11f00000`, tags `0x10000100`. Stock `/chosen` initrd
    decodes to `[0x0a200000,0x0a2c8cd4)`.
  - `/proc/iomem`: first bank `00200000-083fffff`, main bank
    `09400000-efffffff`, high bank `100000000-17fffffff`; main-bank
    reservations only `0a100000`, `0a200000`, `10000000` (CMA), `e9f00000`
    (logo), `eff00000`. `MemTotal` 7,892,900 kB still double-counts the high bank.
- **Exact failure of the current fixture:** it keeps header kernel `0x10008000`
  with a 35,823,624-byte kernel, spanning `0x10008000-0x12232008`, through CMA,
  header ramdisk, second and dtb; and `0x10008000` is not 2 MiB aligned. Stock
  fitted because its kernel was 31.3 MB.
- **Unbooted relocation model:** kernel `0x14000000`, ramdisk `0x1a000000`,
  second `0x1b000000`, dtb `0x1c000000` in the main bank is aligned and clear of
  every live reservation (range arithmetic only). Not authorized; the packed
  header and loader component handling still need hardware proof.

- **Relocated diagnostic pack PASS (host/QEMU only).** Added an opt-in
  `relocated` placement to `boot-layout-lab.sh` (sixth argument) that passes
  `--base 0x14000000` with offsets 0/0x06000000/0x07000000/0/0x08000000 to
  `mkbootimg`. Output `layout.img` 36,411,392 bytes SHA-256
  `5b25daf737fbf30f1d66865ad098a7861f7bcb0bfc80ccc799315a5799849517`,
  declaring kernel `0x14000000`, ramdisk `0x1a000000`, second `0x1b000000`,
  dtb `0x1c000000`, tags `0x14000000`. `verify-boot-layout.py` now reads the
  declared addresses (and echoes them) instead of assuming the stock set;
  `check-boot-memory.py` reports `PACKED PLACEMENT CLEAN` (exit 0) when no
  literal conflict remains, and still `BLOCKED` (exit 1) for the stock-address
  layout. `smoke-packed.sh` reached PID 1/IDLE in QEMU with all four payloads
  intact. 58 unit tests pass. This is not authorization to boot; loader
  honor of these addresses is unproven.

- **U-Boot load-path audit (offline disassembly, decisive).** The stored U-Boot
  (SHA-256 `18481342…333c6f`, `evb_rk3568`) does **not** use the Android v2
  header load addresses: the loader reads only sizes/page_size/header_version,
  and copies kernel→`android_addr_r`, ramdisk→`ramdisk_addr_r`,
  dtb→`fdt_addr_r`, second/dtbo→`malloc`. `0x10008000` is not a sentinel (absent
  from the image). `fastboot boot` writes `0x5242c300` to `pmugrf+0x200`
  (`0xfdc20200`) and resets; it never calls `bootm`. `android_addr_r` has no
  default and no `env_set` xref. Consequences: the relocated-header pack is
  internally consistent but its addresses are inert on this board, and the
  previous fastboot-boot handoff plan is withdrawn. See
  [UBOOT_LOAD_PATH_AUDIT.md](../../docs/recovery/UBOOT_LOAD_PATH_AUDIT.md) and the
  rewritten [HARDWARE_HANDOFF_STEPS.md](../../docs/recovery/HARDWARE_HANDOFF_STEPS.md).

- **kmsg/pmsg-observable diagnostic init PASS (host/QEMU).** Rewrote
  `device/nexus/rk3566_x88pro/diagnostic/init.c` so each legacy line is written
  to fd 1 **and** mirrored to `/dev/kmsg` as a real printk record
  (`devkmsg_write`→`devkmsg_emit`→`vprintk_emit`), plus an early marker, a
  best-effort effective-DTB proof block and one `/dev/pmsg0` marker. Ramdisk
  list gained `nod /dev/kmsg c 1 11`, `dir /proc`, `dir /sys`; `/dev/pmsg0` is
  deliberately omitted because pstore registers it with a **dynamic** major.
  Verified from the pinned tree that kmsg is char 1:11 and `PSTORE_CONSOLE`,
  `PSTORE_PMSG`, `DEVTMPFS` are all on. `smoke-qemu.sh` now accepts the
  duplicated (console + printk) pair while still rejecting reversed, prefixed,
  suffixed, wrong-release, triple and panic/oops logs; 26 harness cases pass.
  Fresh VM build: init SHA-256 `0c7b08f2fa79a1ac55bb0867d479b25fc6dca2a2b97da0e09145a05a8d5f3bef`,
  ramdisk `718edf931149cd63fc260b01e94121e2c516f6a989a51aae8ad04fab95b8753e`;
  QEMU PASS with `NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC`,
  `NEXUS_DIAG_PROOF_BEGIN/END` and `NEXUS_DIAG_RELEASE` all present as
  timestamped printk lines. DT/proof file lines are absent under QEMU because
  the init mounts nothing and `/proc`/`/sys` are unpopulated — as designed.
- **EDID VIC fix correction (CI-caught).** The first VIC 144 change masked the
  native bit unconditionally (`b & !0x80`), which turned VIC 144 into 16 and
  still reported 1080p60 — CI failed on `a31c03c`. Fixed: only bytes below 0x80
  are masked, because 128–255 extensions carry that bit in the code itself.
  Re-validated all three `display.rs` test cases against a faithful Python model
  of `inspect` (fixture construction, CTA walking, checksums) before re-push.

- **Diagnostic ramdisk reproducibility PASS (two independent builds).** Two
  fresh source exports into fresh output directories produced byte-identical
  artifacts: `init` SHA-256
  `0c7b08f2fa79a1ac55bb0867d479b25fc6dca2a2b97da0e09145a05a8d5f3bef` and
  `ramdisk.cpio.gz` `718edf931149cd63fc260b01e94121e2c516f6a989a51aae8ad04fab95b8753e`,
  matching the earlier fixture. Mechanisms confirmed rather than assumed: gzip
  `-n` (removing it changes the hash) and `gen_init_cpio -t 0` (the cpio entry
  mtime is the only field that varied in a control run). The ELF build-id is a
  content hash, stable across cwd, TZ, umask, HOME, TMPDIR and
  `SOURCE_DATE_EPOCH`; `-Wl,--build-id=none` is therefore unnecessary and would
  only discard an identifier useful when grepping a captured log.
- **Public-repo hygiene review.** Removed the reference unit's live LAN address,
  operator host address, private working-directory name, build-host absolute
  path and session-narration wording from the recovery documents; the README
  host description is now generic. No device serial, MAC address, key material
  or personal name has ever been committed.

- **Hardening gap audit (product profile).** Both profiles were missing four
  low-risk, high-value settings that the tree offers on this ARMv8.2 SoC:
  `BPF_UNPRIV_DEFAULT_OFF` (the tree default is `y` but the resolved config had
  `BPF_SYSCALL=y` with the switch absent), `SECURITY_YAMA`,
  `SECURITY_LOCKDOWN_LSM`/`_EARLY`, and `RANDOMIZE_MODULE_REGION_FULL`. All
  five were confirmed MISSING from the shipped `cc71e27d…` config and are now
  pinned in `kernel/configs/x88-hardening.config` and enforced by
  `check-x88-config.py`. Also recorded as infeasible on this board/toolchain:
  `CFI_CLANG` (needs LTO, which would change every module's build),
  `ARM64_PTR_AUTH`/`ARM64_BTI_KERNEL` (Cortex-A55 is v8.2, no pointer
  authentication or BTI), `ZERO_CALL_USED_REGS` (x86-only), `PANIC_ON_OOPS`
  (not in 6.1), and `INIT_ON_FREE_DEFAULT_ON` (absent from this tree).

- **Diagnostic config reproducibility PASS (2026-12-28).** A fresh output
  directory, driven by the same steps `build-diagnostic-kernel.sh` performs
  (`rockchip_defconfig` → `android-14.config` → `merge_config.sh -m` with both
  fragments → `olddefconfig`), regenerated the configuration that built the
  shipped Image **byte for byte**:
  `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`,
  identical to the `.config.old` left beside that build. `CONFIG_ARM64=y`,
  `CONFIG_FIQ_DEBUGGER=y`, `CONFIG_ROCKCHIP_FIQ_DEBUGGER=y` and
  `CONFIG_PSTORE_CONSOLE=y` are all present, and the arch header reads
  `# Linux/arm64`. This confirms the `afe3d2f0…` value quoted throughout the
  documentation is the true digest rather than a transcription.

  This settles the **inputs**. It does not settle bit-for-bit `Image`
  reproducibility, which depends on compiler and linker determinism and is
  tracked separately.

- **Bit-for-bit `Image` reproduction FAILS across output directories, and the cause of the object difference is proven (2026-12-28).** A full rebuild was run through the real `build-diagnostic-kernel.sh` in a fresh output directory on the pinned `3d9a2eac` tree: exit 0, all fail-closed checks passed, `.config` byte-identical at `afe3d2f0…`, kernel release string identical, embedded version banner identical (`Thu Dec 24 00:00:00 UTC 2026`, clang 18.1.3, LLD 18.1.3). The resulting `Image` is **35,823,624 bytes — the same size as the shipped `f6d3341…`** — but differs in **960,612 bytes (2.68%) across 1,102 regions**, and the digest is `26ea15bf5652c8e61a840b0d4573f31f57e5c3d3983b22a382098f89904b3d5f`.

  The difference originates at compile time, not at link time: `fiq_debugger.o`, `8250_dw.o`, `kernel/sched/core.o` and `init/main.o` all differ between the two builds while `vmlinux` has the same size (440,540,528 bytes).

  **Mechanism isolated by direct experiment.** Compiling one trivial source file twice with identical flags from two different working directories produced two different objects (`a1818f…` vs `6b8684…`); repeating with `-fdebug-compilation-dir=/tmp/fixed` produced byte-identical objects (`c2dc09…` both), and the unpinned object was shown to contain its absolute directory as a string. With `CONFIG_DEBUG_INFO=y` and no pinned compilation directory, every object embeds the `O=` path, so two builds in different directories can never match.

  **What is still unexplained.** `arch/arm64/Makefile` creates the Image with `objcopy -O binary -R .note -R .note.gnu.build-id -R .comment -S`, which strips debug and symbol information and removes the build-id, and `strings` finds no output path inside either Image. So the embedded directory explains the object hashes but not, on its own, the residual Image difference, which remains open. The test that would settle it is two builds into the **same** output directory; that has not been run.

  **Practical consequence.** The documented build command reproduces the *configuration* exactly but does **not** reproduce the shipped `f6d3341…` bytes from a different directory. Verification of a rebuilt Image must therefore rest on the config digest, the version banner, the fail-closed checks and the QEMU/packed smoke markers, not on an expected hash. Pinning `-fdebug-compilation-dir` (or reusing a fixed `O=` path) is the obvious candidate for making cross-directory comparison meaningful, and it is unvalidated.

  **Section analysis (2026-12-28).** Comparing the two `vmlinux` files section by
  section, 31 sections are identical and 12 differ. The differing non-debug
  sections are `.text` (43,609 of 21,031,152 bytes, 0.21%), `.rodata` (894,533 of
  8,065,874, 11.1%), `__bug_table` (6,836 of 155,508, 4.4%), `.data` (10,385 of
  4,141,648), `.init.text`, `.init.data`, `.exit.text`, `.notes` and
  `__modver`; `.debug_info`, `.debug_str` and `.symtab` differ as expected from
  the embedded compilation directory. The section name sets are identical and no
  section changes size.

  Inspecting the differing runs in `.rodata` shows **no path strings and no
  changed message text**: the differences are small, consistent shifts inside
  8-byte values at identical offsets, for example `J`→`M`, `l`→`o`, `P`→`S`
  (each +3) around otherwise byte-identical text such as `raw_syscalls`. That is
  the signature of a layout shift in referenced addresses, not of different
  content.

  This **corrects the earlier note in this entry**: the embedded compilation
  directory explains the object hashes but does not account for the `Image`
  difference, which reaches runtime sections. Because the differences are
  address shifts rather than semantic changes, the two Images are functionally
  equivalent in the sense that matters here, and the shipped `f6d3341…` remains
  the artifact of record. What would pin the cause is a rebuild into the same
  directory, or a build with `-fdebug-compilation-dir` and `-ffile-prefix-map`
  pinned; neither has been run.
