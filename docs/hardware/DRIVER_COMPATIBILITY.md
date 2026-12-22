# Driver Compatibility

Status: **Draft. Stock column updated 2026-12-20 from inventory E4 (CONFIRMED unless noted). Candidate columns from source research (2026-12-18).**

Kernel candidates: Rockchip BSP 5.10 (`develop-5.10`), Rockchip BSP 6.1 (`develop-6.1`), Rockchip BSP 6.6 (`develop-6.6`), ACK `android16-6.12`, ACK `android17-6.18`, mainline. "Yes" means a driver exists in that tree. It does **not** mean it works on this board (all are NOT TESTED).

| Function | Stock driver (4.19) | Rockchip BSP 5.10/6.1/6.6 | ACK 6.12 / 6.18 (GKI + vendor modules) | Mainline | Notes / risk |
|---|---|---|---|---|---|
| CPU/SMP, cpufreq, cpuidle | 4 × A55, cpufreq-dt 408–1800 MHz, `interactive` governor | Yes | Core in GKI; RK clk/opp as vendor modules | Yes | Low |
| eMMC (dw_mmc / sdhci-of-dwcmshc) | sdhci `fe310000`, HS200; SD on dw_mmc `fe2b0000` | Yes | Vendor modules | Yes | Low |
| USB 2/3 (dwc3, xhci, inno/naneng PHY) | 2 × DWC3 (`fd000000` host, `fcc00000` OTG/ADB gadget) + 2 × EHCI/OHCI | Yes | Vendor modules | Yes | Low |
| HDMI + VOP2 display | Rockchip DRM, `card0`/`renderD128`; HDCP 1.x (CONFIRMED) | Yes (Rockchip DRM) | Needs Rockchip DRM as vendor modules | Yes (VOP2, dw-hdmi) since 6.x | Medium: Android HWC expects Rockchip DRM props |
| GPU Mali-G52 | `bifrost_kbase` built in, userspace `g2p0-01eac0` | Yes (kbase) | kbase out-of-tree, must match userspace blob version | Panfrost | **High**: kbase version must match proprietary `libGLES_mali` |
| VPU decode (rkvdec2, vdpu) | `mpp_service`: rkvdec2, vdpu2, rkvenc, vepu2, jpegd, iep2; OMX only, no vendor Codec2 | Yes (mpp_service) | Port as vendor module | Hantro (`rockchip,rk3568-vpu`, 1080p class) only. Mainline `rkvdec` (checked v7.4-rc7) has no RK3566/RK3568 compatible, so no mainline HEVC/VP9/4K decode | **High** |
| RGA 2D | `rga` misc device (CONFIRMED) | Yes | Vendor module | Partial | Medium |
| Wi-Fi RTL8821CS (SDIO `024C:C821`, CONFIRMED) | Realtek vendor `8821cs.ko` v5.12.0-8, fw v24.8 | Realtek vendor driver | rtw88 or vendor driver as module | rtw88 `rtw88_8821cs` (since 6.4) | Medium |
| BT RTL8821CS (UART H5) | rtkbt userspace, `/dev/ttyS1`, BT HAL 1.0 | hci_uart + btrtl | hci_uart/btrtl (GKI has BT core) | Yes | Medium: Android BT HAL + firmware path |
| Ethernet (gmac + PHY) | `rk_gmac-dwmac` RGMII, RTL8211F (`0x001cc916`) on Generic PHY driver | Yes | stmmac vendor module | Yes | Low |
| RTC HYM8563 | rtc-hym8563 at i2c-3 0x51; **I2C timeouts**, reads 2000-00-00 | Yes | rtc-hym8563 module | Yes | Low |
| Audio (I2S/HDMI audio, SPDIF) | I2S `fe400000` → HDMI, SPDIF `fe460000`; Audio HAL 6.0 | Yes | Vendor modules | Yes | Medium |
| Thermal (tsadc) | tsadc, trips 70/85/115 °C | Yes | Vendor module | Yes | Low |
| Watchdog (dw_wdt) | `fe600000.watchdog` (CONFIRMED) | Yes | Module | Yes | Low |
| IR receiver (PWM remotectl) | `fe700030.pwm` remotectl | Yes (`rockchip_pwm_remotectl`) | Vendor module | `pwm-ir-rx`/gpio-ir differ | Medium |
| PMIC (RK809/RK817?) | UNKNOWN (root DT needed) | Yes | Vendor module | Yes | Depends on board |
| Binder / BinderFS | Yes (Android 11) | Yes | Yes | Yes | Low |
| OP-TEE driver | `opteearmtz00` (CONFIRMED) | Yes | `optee` in GKI | Yes | Low |
| ION | In use (CONFIRMED, `/sys/class/misc/ion`) | Removed in newer trees | **Not supported** (Android 17 removed ION) | Removed | Vendor userspace must use DMA-BUF heaps |

## Android 17 implication

Android 17 QPR1+ drops `android12-5.10` and `android13-5.10`. A Rockchip 5.10 BSP kernel therefore cannot be the final kernel for Android 17 QPR2. The final kernel must be 6.1, 6.6, 6.12 or 6.18 based. Rockchip publishes `develop-6.1` and `develop-6.6` BSP branches, which are the most promising for hardware coverage (see `docs/kernel/KERNEL_EVALUATION.md`).
