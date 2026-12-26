# Performance observations

Rust 2021 library for display and memory measurements, shared by host tests and
a future Android adapter. The input is two snapshots of one boot supplied by
the caller. Use monotonic device uptime, cumulative SurfaceFlinger counters,
memory PSI totals in microseconds, and swap page counters. Reject reset or
out-of-order samples. HWC and GPU counters can overlap; never sum them as FPS.

Language review: Rust supports fixed-size, allocation-free arithmetic and checked
counter differences on host and Android. Android UI and HAL access stay in
platform adapters. Existing shell probes collect data; adding a resident daemon,
JNI, or modifying kernel drivers is unnecessary. No third-party dependencies.
Run `rustc --edition=2021 --test lib.rs -o <temporary-path>` and execute that
binary. Android.bp is an unregistered Soong candidate, pending platform builds.
There is deliberately no `Cargo.toml`: the crate has no dependencies, is built by
`rustc` directly here, and is registered for Android through `Android.bp`. Lint
it with the same tools instead: `rustfmt --edition 2021 --check` over every
`.rs` file and `clippy-driver --edition 2021 --crate-type lib --crate-name
nexus_performance -D warnings lib.rs` (see `.github/workflows/static-checks.yml`).
`inspect.rs` (the `std` stdin adapter) is a separate binary crate and is built
with `rustc -D warnings`, so it is build-checked rather than clippy-checked.
Use the existing manual review if counters are missing. No limits are applied
to a device. Test budget: constant work per sample, no polling or storage.

`thermal.rs` parses a single already-collected Linux thermal zone `temp` value
in millidegrees Celsius. Bounds follow `rk3568_code_table` in the pinned BSP's
`drivers/thermal/rockchip_thermal.c` (−40 to 125 °C). These are sensor bounds,
not operating targets. Identify the zone and units before calling; report `None`
as unknown. This adapter does no polling, throttling or trip-point adjustment.

`display.rs` scans up to 256 EDID blocks without allocation. The host-only
`inspect.rs` adapter accepts raw EDID via stdin and prints four capability
flags. It checks block sizes and checksums and reads CTA video and Y420-only
declarations. It does not implement a complete EDID parser. A false flag
means the declaration was absent from those blocks; preserve DRM's full
mode validation. Keep EDID private. Build from this directory:

```sh
out=$(mktemp -d)
rustc --edition 2021 --crate-name nexus_performance --crate-type lib lib.rs -o "$out/libnexus_performance.rlib"
rustc --edition 2021 inspect.rs --extern nexus_performance="$out/libnexus_performance.rlib" -o "$out/inspect"
```
