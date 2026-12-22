# Stock ROM Analysis

Status: **Partial (2026-12-20).** Graphics stack known from maintainer ADB diagnostics (private notes). Build, security and partition items wait for the full inventory.

Evidence IDs (E1, E2, R1) are defined in `HARDWARE_INVENTORY.md`.

| Item | Value | Confidence | Evidence |
|---|---|---|---|
| Product model | `X88Pro20` | CONFIRMED (maintainer ADB read) | E2 |
| Platform | `rk356x`; SDK board name `rk30sdk` | CONFIRMED (maintainer ADB read) | E2 |
| Android | 11, API 30, build ID `RQ2A.210505.003` (AOSP Android 11 build ID; the date code 210505 means 2021-05-05) | CONFIRMED (maintainer ADB read) | E2 |
| Fingerprint, build type, security patch | UNKNOWN | UNKNOWN | `00_summary` |
| SELinux, `ro.debuggable`, `adb root` | UNKNOWN | UNKNOWN | `security_state` |
| Kernel | 4.19.172 | REPORTED | maintainers |
| TEE | OP-TEE TrustZone driver registered | CONFIRMED | E1 `opteearmtz00` |
| EGL / GLES | Mali Bifrost `g2p0-01eac0`, EGL 1.4, GLES 3.2; `ro.hardware.egl=mali` | CONFIRMED | E1 |
| Vulkan | 1.1.0, enabled by `persist.vendor.rk_vulkan=true` | CONFIRMED | E1 |
| Gralloc | `android.hardware.graphics.allocator@4.0` service (`vendor.gralloc-4-0`); AFBC on; framebuffer 1920×1080 | CONFIRMED | E1 |
| HWC | Rockchip HWC2 1.1.149, `composer@2.1-service` (HIDL) | CONFIRMED | E1 |
| Buffer sharing | ION (`/sys/class/misc/ion`) | CONFIRMED | E1 |
| Display | HDMI-A-1, 3840×2160p30 out, UI 1920×1080@60; HDR10/HLG; no EDID from HWC | CONFIRMED | E1 |
| RenderEngine protected context | 0 (no protected GPU path) | CONFIRMED | E1 |
| Composition | Client (GLES) composition used for the observed layer | CONFIRMED (one snapshot) | E1 |
| Missed frames (cumulative since boot) | total 445,507; HWC 435,468; GPU 99,950 | CONFIRMED (counters); cause UNKNOWN | E1 |
| Codec2 / OMX | UNKNOWN | UNKNOWN | `media_codecs_xml`, `media_dumpsys` |
| Wi-Fi / BT HAL | UNKNOWN | UNKNOWN | `wifi`, `bluetooth` |
| Firmware files (+SHA-256) | UNKNOWN | UNKNOWN | `firmware_files` |
| Stock launcher | `com.smartbox.launcher` | CONFIRMED | E1 |
| TV settings | `com.android.tv.settings` | CONFIRMED | E1 |
| Third-party apps | Private app list. **Not recorded in Git** | | |

## What this tells us

- The stock graphics stack is the standard Rockchip Android 11 SDK stack: vendor Mali Bifrost kbase + blob, Rockchip gralloc 4 and HWC2 with AFBC. It works today. NEXUS keeps an equivalent vendor stack until a tested replacement exists.
- The HIDL `composer@2.1` and ION are both legacy. Android 17 expects the AIDL composer and has removed ION, so the stock vendor userspace cannot be reused as-is on Android 17.
- The display runs 4K at 30 Hz while the UI renders at 1080p60. A 60 Hz UI on a 30 Hz output means every second frame cannot be shown. This alone may explain a large share of the HWC missed-frame count (hypothesis, NOT TESTED). See `docs/performance/FRAME_PACING_INVESTIGATION.md`.

## Stock firmware images found online

See `docs/research/FIRMWARE_CANDIDATES.md`. **No candidate is confirmed to match this board. None may be flashed.**
