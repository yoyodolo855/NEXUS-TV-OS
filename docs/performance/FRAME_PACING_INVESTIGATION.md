# Frame-pacing investigation (stock firmware baseline)

Area: performance, GPU/media · Updated 2026-12-24 · Stock observations collected. Controlled mode comparison pending.

## X88 stock revisit, 2026-12-24 UTC

Three `dumpsys SurfaceFlinger` reads reported 16,666,666 ns VSYNC, refresh
60.000002 and HWC active mode 3 at **3840×2160p30.00**. WM reports 1080p.
The HDMI sink's private 256-byte EDID passed both block checksums. CTA revision
3 lists VIC 95 (2160p30) and 16 (1080p60) in the video block. VICs 96/97 and
101/102 occur only in extended tag 14 (YCbCr 4:2:0 video). On this input,
2160p60 therefore needs 4:2:0 support across the chain. Check small colored
text and gradients as well as motion; do not force an unadvertised format.
This evidence describes the connected sink and input at capture time.

Four read-only samples with 20-second pauses, device uptime at start of each
read below. The reads took 120–150 ms. No setting changed. Activity was
uncontrolled. Hardware composer and GPU counters overlap.

| Uptime s | Total missed | HWC missed | GPU missed | SoC/GPU °C |
|---:|---:|---:|---:|---:|
|47993.07|146624|139895|22105|57.777/55.000|
|48013.34|147270|140541|22236|57.777/55.555|
|48033.65|147940|141211|22356|57.777/54.375|
|48053.92|148589|141860|22470|57.777/55.000|

Totals grew by 1965/1965/365 over 60.85 s. Memory PSI some/full totals
stayed at 2611153/924305 µs; swap in/out stayed zero. H1 is plausible;
this does not isolate a cause or measure displayed FPS. The [Rust core](../../platform/performance/)
replays the endpoints. Compare 1080p60 first, then 2160p60 only if negotiated
with the sink. Preserve the original mode until a supervised comparison.

## Observation

From ADB on the stock unit (`dumpsys SurfaceFlinger`, 2026-12-20):

| Counter | Value |
|---|---|
| Total missed frames | 445,507 |
| HWC missed frames | 435,468 |
| GPU missed frames | 99,950 |

Also observed: output mode 3840×2160 **30 Hz**; UI 1920×1080 at 60 Hz; the sampled layer used client (GLES) composition.

These counters are **cumulative since boot**. Without the uptime and the total frame count they give no rate and do not prove a fault. No GPU, kernel or HWC change is made on the basis of these numbers.

## Hypotheses (all UNKNOWN until measured)

| ID | Hypothesis | Test that separates it |
|---|---|---|
| H1 | A 60 Hz UI on a 30 Hz HDMI mode causes about half of all frames to be counted as missed by HWC. The seller lists HDMI 2.0a 4K@60, so 30 Hz is probably a TV/cable/EDID limit or a setting, not the box's limit | Compare counter growth per minute at 4K30 vs 1080p60 output, same idle screen; check whether the TV offers 4K60 in the mode list (`drm_display`) |
| H2 | Client (GLES) composition plus 4K upscaling raises GPU time | Count client vs device layers during idle, menu scroll and video |
| H3 | Missed frames come from one app or launcher animation | Per-layer stats while idle on launcher vs Settings vs black screen |
| H4 | Thermal or DVFS throttling | GPU/CPU frequency and temperature during the test |

## Method (read-only; no settings changes by scripts)

Every command reads state only. Resolution changes in step 3 are done **by hand in the stock Settings UI**, not by a script.

1. Record context: `adb shell uptime`, `adb shell dumpsys SurfaceFlinger | grep -iE 'missed|refresh|activeMode|composition'`.
2. Delta measurement: capture the counters, wait exactly 60 s on an idle home screen, capture again. Rate = difference / 60 s. Repeat 3 times.
3. Switch HDMI output to 1080p60 (Settings → Display), then repeat step 2. Switch back afterwards.
4. Scroll test: repeat step 2 while scrolling a Settings list with the remote.
5. Frame timeline for one app: `adb shell dumpsys gfxinfo com.android.tv.settings framestats` (read-only; prints jank percentiles).
6. Thermal: `adb shell cat /sys/class/thermal/thermal_zone*/temp` before and after; GPU frequency from `/sys/class/devfreq/*gpu*/cur_freq`.
7. Optional trace (writes a file to the box's `/data/misc/perfetto-traces`, so it needs maintainer approval first): a 10 s Perfetto trace with `gfx view sched freq`.

Script: `scripts/diagnostics/frame-pacing-snapshot.sh` (steps 1, 2 and 6). Two stock runs are recorded in [E6](../hardware/HARDWARE_INVENTORY.md#stock-revisit-e6). It prints to the terminal only and is covered by `tests/security/test_readonly_scripts.sh`.

Linux host: `bash scripts/diagnostics/frame-pacing-snapshot.sh 60`. Windows: run the same file from Git Bash or WSL with `adb` in PATH.

## Pass criteria for NEXUS (later phases)

- Idle home screen: missed-frame rate < 1 per minute at the output's native refresh.
- UI renders at the output refresh (no 60-on-30 mismatch).
- Device (overlay) composition for full-screen video.

## Results

| Date | Test | Result | Evidence |
|---|---|---|---|
| 2026-12-24 | Delta at 4K30 | Observational only | Four samples above; controlled idle comparison pending |
| | Delta at 1080p60 | NOT TESTED | |
| | Scroll | NOT TESTED | |
| | gfxinfo | NOT TESTED | |
