# ADR-003: NEXUS Maintenance app (performance, security check, cleanup)

- Status: **Proposed, 2026-12-20.** Desk study. The mature SD Maid SE option remains evaluated; a smaller Rust-first policy core is proposed in [ADR-008](ADR-008-rust-maintenance-service.md). No maintenance app is integrated or device-tested.
- Deciders: NEXUS TV OS maintainers.
- Requirement (2026-12-20): one custom app for this OS covering performance optimisation, security check, RAM cleanup, cache cleanup, storage cleanup and temp folder cleanup. Base it on the best open-source app on GitHub, adapted to this hardware and OS.

## Candidates (checked 2026-12-20 via the GitHub API)

| Project | Licence | Activity | Features | TV fit | Verdict |
|---|---|---|---|---|---|
| **SD Maid SE** `d4rken-org/sdmaid-se` | GPL-3.0 | Last push 2026-12-20; release v2.3.0-rc0 (2026-12-11); 8.7k stars | AppCleaner (caches), CorpseFinder (leftovers of removed apps), SystemCleaner (filter-based temp/log files), StorageAnalyzer, Deduplicator, AppControl, Scheduler, root/Shizuku/ADB modes | Manifest declares `LEANBACK_LAUNCHER`, leanback and touchscreen not required | **Chosen base** |
| Cache Cleaner `bmx666/android-appcachecleaner` | AGPL-3.0 | Last push 2026-10-24; 585 stars | App cache only, by driving Settings through Accessibility | Accessibility automation is fragile on TV | Rejected: one feature, fragile mechanism |
| Storage-Cleaner `aminechraibi/Storage-Cleaner` | not declared | Last push 2026-10-18; 0 stars | Cache list, settings shortcut | Unknown | Rejected: no licence, no track record |
| Sentinel Audit `aminechraibi/sentinel-audit` | not checked | new | Anti-spyware / app audit | Unknown | Idea source only for the security check |

No maintained open-source app combines cleanup with a device security check. The security check is therefore a new module.

## Decision

Fork the **SD Maid SE FOSS flavour**, pinned to a release tag (`v2.3.0-rc0` today; pin the commit in `docs/research/SOURCES.md` when the fork is made). Rename it to NEXUS Maintenance and ship it as a **platform-signed privileged system app** (`/system_ext/priv-app`) with a privapp-permissions allowlist.

Running as a privileged app removes the need for root, Shizuku or Accessibility automation. `CLEAR_APP_CACHE` and `PACKAGE_USAGE_STATS` are granted by the system build, so cache clearing uses the platform API (`PackageManager.freeStorageAndNotify`) instead of pressing buttons in Settings.

### Feature mapping

| Requirement | Implementation | Source |
|---|---|---|
| Cache cleanup | AppCleaner via the privileged cache API | SD Maid SE |
| Storage cleanup | CorpseFinder + StorageAnalyzer + Deduplicator | SD Maid SE |
| Temp folder cleanup | SystemCleaner filters for `/data/local/tmp`, app `cache/`, `.thumbnails`, logs, `lost+found` contents (user-visible paths only; never system or vendor partitions) | SD Maid SE + project filters |
| RAM cleanup | **Show** memory use and the heaviest processes; one action to stop a chosen app (`forceStopPackage`). No automatic "kill all". | New module |
| Performance optimisation | Read-only status of the tuning the OS ships (zram size, LMKD settings, CPU governor, GPU devfreq, refresh rate vs content); a button to run a cache trim. The tuning itself lives in the OS build, not the app. | New module |
| Security check | Read-only checklist: SELinux enforcing, verified boot state (`ro.boot.verifiedbootstate`), `ro.debuggable`, ADB and wireless ADB on/off, unknown-sources installers, apps with Accessibility or Device Admin, security patch level, update channel = project repo (ADR-002), `/dev/dri` permissions (T17) | New module |

### Why no "kill all apps" RAM cleaner

Android keeps cached processes in RAM on purpose. LMKD frees them when memory is needed. Killing them makes apps cold-start again, which costs CPU, power and time, and some restart at once. On an 8 GB box (INFERRED, D10) the gains come from OS tuning (zram, LMKD, fewer background services), which the OS build provides. The app shows the memory state and lets the user stop one misbehaving app.

### Hardware/OS adaptation

- D-pad navigation and focus states on every screen (TV remote, no touch).
- Remove Google Play billing, Play upgrade and other online flows. Remove the `INTERNET` permission if nothing remaining needs it.
- Drop the root and Shizuku modules. Privileged permissions replace them.
- Default schedule: weekly cache and temp cleanup while idle; no media deletion without confirmation (Deduplicator off by default).
- Exclusions: never touch `/system`, `/vendor`, `/odm`, `/metadata`, `/data/misc` keys or other app data beyond caches.

## Licence consequences (GPL-3.0)

- The fork must stay GPL-3.0. Anyone who receives the APK or an OS image containing it must be able to get the complete corresponding source of the app.
- The project's own code stays Apache-2.0 (D1). The fork lives in its own repository (for example `NEXUS-TV-OS-maintenance`) with its own `LICENSE`, and the OS build includes it as a prebuilt or a Repo project. Record it in `vendor/licenses/` and `NOTICE`.
- OS images are published from the public repository (ADR-002 Q1), so the app source must be public or offered with the image.
- Keep the original copyright notices and credit d4rken-org.

## Trade-offs

- Chosen: mature, actively maintained cleaning engine with TV support. Cost: GPL-3.0 obligations and a large codebase (many Gradle modules) to keep rebased.
- Alternative: write a small Apache-2.0 app from scratch. Cost: rebuilding filter databases and edge cases that SD Maid SE already handles. Rejected for now. Revisit if rebasing the fork becomes too costly.

## Open questions

- Q0: [ADR-008](ADR-008-rust-maintenance-service.md) defines the Rust-first
  policy/report core and a Kotlin/Java Android adapter. Compare its measured
  scope and maintenance cost with a fork before selecting the shipped design.

- Q1: Which SD Maid SE modules to keep (smaller is easier to maintain). Proposed: AppCleaner, CorpseFinder, SystemCleaner, StorageAnalyzer, Scheduler. Drop Media Squeeze and Swiper.
- Q2: Fork timing. It needs the Android build to exist (Phase 6 with the launcher). Until then this ADR is the plan only.
