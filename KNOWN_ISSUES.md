# Known issues

| ID | Issue | Status |
|---|---|---|
| K1 | PowerShell collector not yet run on real Windows | Open (T7) |
| K2 | Inventory collector not yet run against a real device | Closed 2026-12-20: collector 0.1.0 ran non-root (E4). Collector 0.1.1 on the real box NOT TESTED |
| K3 | Some skill files contain facts marked "verify in synced tree" (virtual A/B makefile path, ATV product names, MPP licence) | Open |
| K4 | Stock firmware: high cumulative missed-frame counters (HWC 435,468) with a 60 Hz UI on a 4K30 output and client composition. Cause unknown | Open (T11, `docs/performance/FRAME_PACING_INVESTIGATION.md`) |
| K5 | Stock HWC returns no EDID/display identification data | Open (check `drm_display` EDID dump) |
| K6 | Stock `/dev/dri/card0` and `renderD128` are world-writable (0666) | Open (T17; NEXUS should not copy this) |
| K7 | Stock RTC HYM8563 (i2c-3, 0x51) times out and reads 2000-00-00; time comes only from the network | Open (chip absent or faulty; check a board photo) |
| K8 | Stock `/proc/meminfo` MemTotal disagrees with the kernel boot memory map (R24) | **Explained 2026-12-26:** MemTotal 7,887,496 kB exceeds the managed total by exactly 2,097,152 kB, the size of the >4 GiB bank, so the vendor accounting counts that bank twice. Values remain wrong; the cause is known. Size budgets on the kernel map, not MemTotal |
| K9 | Stock `rknpu` probe fails (-12, no reserved memory) | Open, low priority (NPU unused) |
| K10 | Stock extra `mali_kbase.ko` fails symbol-version checks; the built-in kbase is used | Open, harmless |
| K11 | Inventory sections `cmdline`, `mounts_fstab`, `audio`, `wifi`, `usb` return rc=1 without root (partial data) | Open (collector: tolerate per-command denials) |
