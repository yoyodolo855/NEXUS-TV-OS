# Implementation plan (dependency-aware)

Updated: 2026-12-22. Based on ADR-001 (Accepted).

Phases follow `ROADMAP.md`. **Backup comes before any boot work.** Phase numbers stay fixed (2 = backup, 3 = feasibility, 4 = boot, D9). Desk work for Phase 3 and kernel compile work may run early because it does not touch the device.

## Dependency graph

```
Inventory ──┬─> Parse ──┬─> Partition layout ─> Backup plan ─> Backup (done) ─> Restore test
            │           ├─> Stock DT analysis ─> NEXUS DT draft (compiles) ──────────┐
            │           ├─> Wi-Fi driver decision ───────────────────────────────────┤
            │           └─> Frame-pacing baseline                                    │
            └─> DDR type (UART log) ─────────────────────────────────────────────────┤
Mali blob source ─┐                                                                  │
Android SDK kernel ┴─> ADR-001 Accepted ─> Kernel build (compiles) ──────────────────┴─> RAM-only boot test (approval)
```

## Work packages

| Step | Work | Depends on | Writes to device? | Area | Status |
|---|---|---|---|---|---|
| 1 | Hardware inventory (read-only ADB) | none | No | Hardware | Done (E4, E5) |
| 2 | Parse inventory: hardware, DT, partitions, Wi-Fi | 1 | No | Hardware, device tree, bootloader, wireless | Done |
| 3 | Frame-pacing baseline on stock | none (ADB) | No | Performance | Pending |
| 4 | Mali blob source + licence, Android SDK kernel availability | none (desk) | No | GPU / media, platform | Done (kernel source found) |
| 5 | Accept or revise ADR-001 | 2, 4 | No | Platform | Done (Accepted) |
| 6 | Backup plan | 2 | No | Bootloader | Done |
| 7 | Backup, SHA-256 verified by re-read | 6 | No (reads; `adb root` with approval) | Bootloader | Done 2026-12-22 |
| 8 | Partition restore test; restore guide | 7 | Yes, approval per operation | Bootloader | `misc` passed; independent recovery not proven |
| 9 | Build server setup | none | No | Build | Done |
| 10 | Kernel 6.1 Android config + NEXUS DT, built on the build server | 2, 5, 9 | No | Kernel, device tree | Compiles; boot NOT TESTED |
| 11 | RTL8821CS Wi-Fi/BT driver on 6.1 | 10 | No | Wireless | Wi-Fi ABI and isolated Bluetooth UART matcher passed; board binding and runtime pending |
| 12 | Release signing helpers (ADR-006) | Independent policy and key custody | No | Security | Disposable VM AVB test passed; production blocked |
| 13 | [RAM-only kernel boot](../recovery/RAM_BOOT_READINESS.md) | 8, 10 | Approval per run | Bootloader, kernel | Blocked. Loader download is not Linux boot. |
| 14 | AOSP / LineageOS device tree + vendor HALs, first Android boot | 13 | Approval per flash | Platform | Pending |

## Not started on purpose

Bootloader replacement, Android platform and launcher implementation. Each waits for its gate.
