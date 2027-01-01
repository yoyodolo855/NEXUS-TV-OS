# Hardware Inventory: X88 Pro20 (RK3566)

Status: **Phase 1 closed 2027-01-01. Full non-root inventory (E4) parsed 2026-12-20.** Root-only sections (fdt, iomem, clk_summary, root dmesg, root kernel config, root partitions) were skipped and stay UNKNOWN.

Confidence levels (`docs/project/ENGINEERING_POLICY.md`): **CONFIRMED** (read from this unit) · **REPORTED** (maintainer/seller/forum statement) · **INFERRED** (derived from confirmed data or reference sources) · **UNKNOWN** · **CONFLICTING**.

Last updated: 2027-01-01

## Evidence sources used

| ID | Source | Date | Method | Notes |
|---|---|---|---|---|
| E1 | Maintainer ADB diagnostics (private notes) | 2026-12-20 | Non-root `adb shell`: `getprop`, `ls /dev/dri`, `ls -l /sys/class/misc`, `dumpsys SurfaceFlinger`, package list | Private, not in Git |
| E2 | Earlier maintainer ADB diagnostics | before 2026-12-20 | Non-root `adb shell` | Model, platform, API, build ID, MemTotal. Re-captured by E4 |
| E3 | Maintainer observation | 2026-12-20 | Storage size in Android: about 120 GB | Matches E4 (116 GiB) |
| E6 | [Stock revisit](#stock-revisit-e6) | 2026-12-24 UTC | Network ADB as uid 2000, collector 0.1.3 with `--skip-large`, direct reads and live DT archive | Private checksummed capture; 43 unique sections, five partial |
| E5 | Maintainer ADB run (network ADB, non-root, read-only) | 2026-12-21 | Collector 0.1.1 full run (`20261221T163053Z`, without `--skip-large`), full live DT via `tar` of `/sys/firmware/devicetree/base` decompiled with `dtc -I fs`, GPT sectors from sysfs, vendor config files, HAL list, firmware/module SHA-256, USB port test | Raw data private in `backups/inventory/run2/` |
| E4 | Maintainer inventory run, stamp `20261220T120750Z`, collector **0.1.0**, non-root, `--skip-large`, from a Linux shell on Android over network ADB | 2026-12-20 | `scripts/host/collect-inventory.sh` | 41 non-root sections ran. Partial output (rc=1) in `cmdline`, `mounts_fstab`, `audio`, `wifi`, `usb`. Skipped (root): `cmdline_root`, `partitions_root`, `fdt`, `kernel_config_root`, `drm_debug`, `iomem_root`, `clk_summary_root`, `dmesg_root`. Skipped (`--skip-large`): `devicetree_props`, `logcat`, `dumpsys_package`. Raw files are private (MACs, serials, network data) and are not in Git |
| S1 | Seller page boxput.com "X88 PRO 20 Rockchip RK3566 Android 11 TV Box" | 2026-12-20 | Read page text | REPORTED. Photos saved privately, not yet analysed (T18) |
| S2 | github.com/metajemo/x88pro-android16 (`master`) | 2026-12-20 | README, BoardConfig | REPORTED, another unit of the same family |
| S3 | Armbian forum threads 48381 and 18255 | 2026-12-20 | Read threads | REPORTED |
| R1 | Rockchip BSP kernel `develop-4.19` @ `f39b590ea11da2d897644e42119ba5099b2eefc8` | 2026-12-20 | `rk3566-box-demo-v10.dts(i)`, `rk3566-box.dtsi` | Reference design, not our PCB |
| R2 | Mainline Linux `rk356x-base.dtsi` | 2026-12-20 | Address check | |
| E7 | UART serial capture, 1,500,000 8N1 on RK3566 UART2 (private log) | 2027-01-01 | Putty serial log of stock, 6.1 and diagnostic boots | Memory, LPDDR4 type and kernel boot proof |
| E8 | Board photographs (private) | 2027-01-01 | Visual inspection of both PCB sides | Board model/revision/date; module markings |

## Inventory

| # | Item | Value | Confidence | Source / method | Open questions |
|---|---|---|---|---|---|
| 1 | SoC | Rockchip RK3566 | CONFIRMED | E4 `cpuinfo` SoC id `35662000`; DT compatible `rockchip,rk3566-box-demo-v10` | Chip photo optional |
| 2 | CPU | 4 × Cortex-A55 r2p0, 408–1800 MHz, governor `interactive` | CONFIRMED | E4 `cpuinfo`, `cpufreq` | |
| 3 | RAM size | **6 GiB** physical (6144 MB). Stock MemTotal exceeds managed RAM by 2 GiB | CONFIRMED | E7 loader banner `LPDDR4, 324MHz ... Size=6144MB`; agrees with E5/E6 | |
| 4 | RAM type / vendor | **LPDDR4**, dual CS, 6 GiB; vendor and part number UNKNOWN. DDR3 and DDR4 excluded | CONFIRMED for type via E7 loader banner: `LPDDR4, 324MHz`, `BW=32 Col=10 Bk=8 CS0 Row=17 CS1 Row=17 CS=2 Die BW=16 Size=6144MB` (loader `DDR Version V1.06 20210326`) | E7 UART boot log; agrees with E5/E6 | DRAM vendor/part markings |
| 4c | Reset button | Next to the LAN port | REPORTED (maintainers) | DT has `adc-keys` (vol-up at ≈0 V on saradc ch0) and no gpio-keys, so the button is probably the ADC recovery key (INFERRED) | Not pressed; function NOT TESTED |
| 4a | DMC (DDR) frequency | 324–920 MHz devfreq | CONFIRMED | E4 `devfreq` | DDR type still unknown |
| 4b | zram | 3.94 GB, lz4, swappiness 100 | CONFIRMED | E4 `memory` | |
| 5 | eMMC | `128G32`, manfid 0x11 (Toshiba/Kioxia), date 02/2019, eMMC 5.1 (rev 0x8), HS200, 244,277,248 sectors (116 GiB) | CONFIRMED | E4 `mmc_storage` | |
| 5a | eMMC health | `life_time` 0x03/0x00 (20–30 % type A used), `pre_eol_info` 0x01 (normal) | CONFIRMED | E4 `mmc_storage` | |
| 5b | eMMC hardware partitions | boot0 4 MiB, boot1 4 MiB, RPMB 4 MiB | CONFIRMED | E4 | Back up boot0/boot1 in Phase 2 |
| 5c | eMMC host | `mmcblk2` on `fe310000.sdhci` | CONFIRMED | E4 `mmc_storage`, DT bootargs | |
| 5d | microSD slot | `mmc0` at `fe2b0000` | CONFIRMED (controller) | E4 | Max card size not tested |
| 6 | Product model | `X88Pro20` | CONFIRMED | E4 `00_summary` | |
| 7 | DT model / compatible | "Rockchip RK3566 BOX DEMO V10 ANDROID Board", `rockchip,rk3566-box-demo-v10` | CONFIRMED | E4 `devicetree_strings` | |
| 8 | PCB model / revision | **`X88PRO-RK3566-4D32-V1.0`, dated `2021-03-26`** | CONFIRMED | E8 board photographs of both sides | |
| 9 | Build | Android 11 (SDK 30), `RQ2A.210505.003`, patch 2021-06-05, **userdebug** with release-keys, built 2021-08-02 by the OEM (Hugsun), Rockchip SDK `ANDROID11_RKR7` / `rk356x_ANDROID11.0_BOX_V1.0` | CONFIRMED | E4 `00_summary`, `build_props` | |
| 9a | Build fingerprint | **Spoofed** to a Google Pixel 5 (`google/redfin`) fingerprint, Pixel feature flags set | CONFIRMED | E4 `build_props` | NEXUS never spoofs fingerprints (no certification claims) |
| 9b | Treble / partitions | Treble on, dynamic partitions on, VNDK 30, vendor manifest target-level 5 | CONFIRMED | E4 | |
| 10 | Bootloader / AVB state | `verifiedbootstate=orange`, `flash.locked=0` (unlocked), `veritymode=enforcing` | CONFIRMED | E4 `boot_props` | U-Boot version needs UART |
| 10a | Slot layout | **Non-A/B**: `slot_suffix` empty, no `ab_update`, no virtual A/B | CONFIRMED | E4 `boot_props` | |
| 11 | Secure-boot eFuse | UNKNOWN | UNKNOWN | | UART log |
| 12 | TEE | OP-TEE 3.6; Keymaster 4.1 TEE-backed (`OpteeKeymasterDevice`); Gatekeeper on OP-TEE; Weaver HAL present | CONFIRMED | E4 `security`, `hals` | Whether RPMB is provisioned |
| 12a | Storage encryption | FBE v2, aes-256-xts, inline crypto | CONFIRMED | E4 `mounts_fstab` | |
| 12b | SELinux | **Permissive** (`androidboot.selinux=permissive`) | CONFIRMED | E4 `security` | |
| 12c | ADB | `ro.adb.secure=0`, `ro.debuggable=1`, network ADB enabled by property, TCP 5555 | CONFIRMED | E4 | |
| 13 | Partition table | GPT, 15 partitions on `mmcblk2` | CONFIRMED | E4 `partitions` | See `PARTITION_ANALYSIS.md` |
| 15 | Kernel | 4.19.172 #87, Linaro GCC 6.3.1, PREEMPT, HZ 300 | CONFIRMED | E4 `proc_version`, `kernel_config` (IKCONFIG) | |
| 15a | Kernel config | MODVERSIONS on, no MODULE_SIG, PSI, ZRAM, F2FS, FS_VERITY, DM_VERITY_AVB; debug options on (MALI_BIFROST_DEBUG, SCHEDSTATS) | CONFIRMED | E4 `kernel_config` | |
| 15b | Boot command line | `console=ttyFIQ0 earlycon=uart8250,mmio32,0xfe660000 storagemedia=emmc androidboot.dtb_idx=0 boot_devices=fe310000.sdhci,fe330000.nandc firmware_class.path=/vendor/etc/firmware` (part) | CONFIRMED | E4 DT `chosen/bootargs`, dmesg. `/proc/cmdline` was denied | Full root cmdline |
| 16 | GPU | Mali-G52 (kbase reports "1 cores r1p0 0x7402"), DDK `g2p0-01eac0`, `bifrost_kbase` built into the kernel. The extra `mali_kbase.ko` fails symbol versions (harmless, unused) | CONFIRMED | E4 `gpu`, `modules`, dmesg | |
| 16a | GPU frequency | devfreq 200–700 MHz | CONFIRMED | E4 `devfreq` | |
| 17 | GPU APIs | GLES 3.2, Vulkan 1.1 (conformance 1.2.2.3) | CONFIRMED | E4 `vulkan`, E1 | |
| 18 | Graphics HALs | HWC2 1.1.149 (composer 2.1), gralloc 4.0 Bifrost, AFBC on | CONFIRMED | E1, E4 `hals` | |
| 19 | DRM nodes | `/dev/dri/card0`, `renderD128`, mode 0666 | CONFIRMED | E1 | Hardening item (K6) |
| 20 | ION | In use | CONFIRMED | E1 | Android 17 removed ION |
| 21 | RGA | RGA2 | CONFIRMED | E1, E4 `media_vpu` | |
| 22 | Display | DW HDMI TX v2.11a with HDCP, VOP2. Output 3840×2160p30 to the test TV; UI 1920×1080@60 upscaled; overscan 100. HDR10 and HLG yes, Dolby Vision and HDR10+ no. EDID offers 4096×2160 and 3840×2160 modes | CONFIRMED | E4 `drm_display`, E1 | Why 4K30 and not 4K60 (K4) |
| 22a | CEC | CEC HAL running | CONFIRMED (service) | E4 `hals` | Function NOT TESTED |
| 24 | Video hardware | `rkvdec2`, `rkvenc`, `vdpu2`, `vepu2`, `jpegd`, `iep2`, RGA2; `/dev/mpp_service` | CONFIRMED | E4 `media_vpu` | |
| 24a | Decoders (OMX) | AVC 4096×2160 (perf 2160p30), HEVC 4096×2160 (2160p60), VP9 4096×2160 (2160p60); VP8, H.263, MPEG-4, FLV, MJPEG up to 1080p. **No hardware AV1** | CONFIRMED (declared) | E4 `media_codecs_xml`, `media_dumpsys` | Real playback NOT TESTED |
| 24b | Encoders (OMX) | AVC and HEVC 1080p60 | CONFIRMED (declared) | E4 | |
| 24c | Codec2 | Software only; no vendor Codec2 | CONFIRMED | E4 | Matters for Android 14+ (OMX deprecated) |
| 24d | DRM (Widevine) | Widevine HAL 1.3 present | CONFIRMED (service) | E4 `hals` | Security level (L1/L3) UNKNOWN |
| 25 | Wi-Fi | **Realtek RTL8821CS over SDIO** (SDIO ID `024C:C821`) on `mmc1` at `fe2c0000`; driver `8821cs.ko` v5.12.0-8, firmware v24.8, 1T1R 802.11ac. Module fitted: Fn-Link `8221A-SRC` | CONFIRMED | E4 `sdio_bus`, `modules`, `wifi`; E8 module marking | DT still says `ap6398s` (generic value) |
| 26 | Bluetooth | Realtek, UART H5 on `/dev/ttyS1` (`rtkbt.conf`), BT HAL 1.0 | CONFIRMED | E4 `bluetooth` | BT version (seller 4.2) |
| 27 | Ethernet | `rk_gmac-dwmac`, RGMII; PHY id `0x001cc916` = Realtek RTL8211F, bound to the Generic PHY driver | CONFIRMED | E4 `network_interfaces`, dmesg | Gigabit link NOT TESTED |
| 28 | Audio | HDMI over I2S (`fe400000`), SPDIF (`fe460000`). Active output AUX_DIGITAL, PCM16, 44.1 kHz stereo. Audio HAL 6.0. `ro.support.lossless.bitstream=true` | CONFIRMED | E4 `audio` (partial, rc=1) | Passthrough (DD/DTS) UNKNOWN |
| 28a | USB | Two DWC3 controllers: `fd000000` usbhost (xHCI buses 5, 6) and `fcc00000` usbdrd/OTG (xHCI buses 7, 8; ADB gadget controller). Two EHCI/OHCI pairs at `fd800000` and `fd880000` | CONFIRMED (controllers) | E4 `usb` (partial, rc=1) | **Physical port mapping UNKNOWN** (needed for MaskROM, T19) |
| 28b | Physical ports | 1 × USB-A blue (USB 3.0) → host controller `fd000000`; 1 × USB-A normal (USB 2.0) → **OTG controller `fcc00000`**; 1 × HDMI; 1 × optical SPDIF; 1 × microSD slot; RJ-45 LAN; reset button next to the LAN port | Ports REPORTED (maintainers); mapping CONFIRMED | E5 2026-12-21: a USB device in the blue port enumerated as `5-1` on `fd000000` (480 Mb/s); mouse receiver in the normal port as `7-1` on `fcc00000` | The normal USB 2.0 port is the MaskROM/recovery port (INFERRED: Rockchip MaskROM uses the OTG controller) |
| 29 | RTC | HYM8563 on i2c-3 address 0x51; I2C reads time out and it reports 2000-00-00 | CONFIRMED (node + failure) | E4 `rtc`, dmesg | Chip absent or broken (K7) |
| 30 | PMIC / regulators | **No PMIC.** PWM regulators vdd_cpu (0.80–1.20 V) and vdd_logic (0.80–1.10 V); fixed 0.95 V for GPU/NPU/DDR center; fixed 12 V → 5 V → 3.3 V / 1.8 V | CONFIRMED (DT content) | E5 live DT | Full power tree in DEVICE_TREE_ANALYSIS.md |
| 31 | Thermal | Trips at 70, 85, 115 °C. Idle about 60 °C SoC, 58 °C GPU | CONFIRMED | E4 `thermal_power` | Load test NOT TESTED |
| 32 | Watchdog | `fe600000.watchdog` | CONFIRMED | E1 | |
| 33 | IR receiver | `fe700030.pwm` remotectl, keylayout `fe700030_pwm.kl` | CONFIRMED | E4 `input_ir` | |
| 33a | Front LED display | HT1628 driver | CONFIRMED (driver) | E4 `modules`/dmesg | |
| 34 | NPU | `rknpu` probe fails (-12, no reserved memory); rknn HAL still runs | CONFIRMED | dmesg, E4 `hals` | Not needed for a TV OS |
| 35 | Vendor storage | Rockchip `vendor_storage` present | CONFIRMED | E1 | **Never write** |
| 36 | Vendor services of concern | `/vendor/bin/abc` daemon in domain `u:r:abc:s0` with `persist.sys.rootservice=1`; vendor FOTA client and app market (Adups); Rockchip update service | CONFIRMED (present); purpose INFERRED | E4 `processes`, props | See RISKS R22, R23 |

## Stock revisit (E6)

X88Pro20, Android 11, 4.19.172. The initial 0.1.2 run timed out in
`devicetree_props` and repeated two sections during a source edit. Use the
0.1.3 snapshot run instead. `cmdline`, `mounts_fstab`, `audio`, `wifi` and
`usb` returned 1; exclude them from conclusions. Separate reads confirmed:

- `/proc/zoneinfo` with 4096-byte pages: DMA32 present/managed 978432/951424,
  Normal 524288/496162, Movable 0/0. Present **6,010,880 KiB** equals the
  sum of the three nonzero live DT memory ranges. Managed **5,790,344 KiB**
  is exactly **2,097,152 KiB below MemTotal**. Repeated samples agree. This
  strengthens the 6 GiB inference; chip density, type and the reason for the
  accounting discrepancy still require independent evidence.
- Stock `ro.adb.secure=0`, TCP port 5555, SELinux permissive, verified boot
  orange, flash lock 0, verity enforcing. UDC `fcc00000.dwc3` reported
  `not attached` repeatedly despite the reported cable. OTG path unresolved.
  `/proc/iomem` denied; no loader addresses or recovery behavior established.
- SDIO `024C:C821`, driver `rtl8821cs`, wlan0 up. Bluetooth manager ON;
  `rtkbt.conf` specifies ttyS1:H5, `/sys/class/tty/ttyS1/device` resolves to
  `fe650000.serial` (active), matching DT `serial1`. Live DT GPIO2 offsets
  and flags: reset 15/0, wake 17/0, wake_host_irq 16/0, uart_rts 13/1.
  These describe stock configuration. Electrical timing, cold revision tuple,
  actual firmware selection and Linux 6.1 serdev ownership remain open.
- Android display mode 1920×1080 at 60.000004 Hz; fb0 virtual size 3840×2160.
  Wire refresh unknown. Mali-G52 r1p0 ID 0x7402; stock GPU governor
  `simple_ondemand` (200/300/400/600/700 MHz offered). Two 60-second
  SurfaceFlinger samples gave total/HWC/GPU deltas 298/298/0 and
  1536/745/1106. Workload uncontrolled, first sample concurrent with inventory;
  counters can overlap. Do not treat as FPS or an idle benchmark.

The host collector keeps shell for Android command orchestration and bounded
Python parsing for offline reports. The additional reads use existing Android
commands; no new dependencies or persistent process. Incomplete zone triples
produce UNKNOWN. Test with `tests/host/test_inventory_stdin.sh` and the host suite.

## RAM resolution (revised 2026-12-20 with E4)

| Value | Source | Status |
|---|---|---|
| MemTotal 7,887,496 kB | E4 `/proc/meminfo` | CONFIRMED as a reported value |
| `Memory: 5785448K/6010880K available` | E4 dmesg (kernel boot memory map) | CONFIRMED |
| CommitLimit implies about 5.79 GB of RAM | E4 `/proc/meminfo` | CONFIRMED (value) |
| Vulkan device heap 0x1612a2000 (about 5.9 GB) | E4 `vulkan` | CONFIRMED |
| Firmware name contains `6g` | E4 update property | CONFIRMED |
| MemAvailable stays close to MemTotal with about 5 GB in use | E4 `/proc/meminfo` | CONFIRMED, internally inconsistent |
| 8 GB | S1 seller pairing, S2 | REPORTED, contradicted |

Conclusion (E5/E6): **6 GiB physical, INFERRED with strong evidence.** The live device tree `/memory` node places the top of mapped DRAM at 0x1_8000_0000 (6 GiB). This agrees with the kernel boot map, zone accounting, CommitLimit, GPU heap and firmware name. The maintenance app should flag stock MemTotal as unreliable. The exact cause of the discrepancy is unverified.

## Conflicts with community data (S2)

| Item | S2 / seller | This unit (E4) | Result |
|---|---|---|---|
| Wi-Fi | AP6398S (S2, DT) | RTL8821CS, SDIO `024C:C821` | Device wins. CONFIRMED RTL8821CS |
| RAM | 8 GB (S1, S2) | about 6 GB kernel map | CONFLICTING (see above) |
| USB | S2 1 × 3.0 + 2 × 2.0 + USB-C; S1 1 × 3.0 + 1 × 2.0 | 2 DWC3 + 2 EHCI controllers; the unit has 1 × 3.0 (blue) + 1 × 2.0 | The unit and S1 agree; S2 is a different board. OTG port UNKNOWN |
| HDR | S2 "no HDR" | HDR10 + HLG | Device wins |
| Partitions | S2 non-A/B, 15 partitions | Same shape, sizes in `PARTITION_ANALYSIS.md` | Matches |
| Ethernet PHY | RTL8211 (S2) | RTL8211F | Matches |

Firmware, device trees and DDR blobs from other variants must not be used on this unit.

## Physical inspection still needed

DRAM part numbers and type, PCB revision, UART header, MaskROM button/pads and USB port mapping. Seller photos are saved privately (T18). A 3.3 V USB-UART adapter (1500000 8N1) gives the DDR and U-Boot banners.
