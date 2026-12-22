# Restore stock firmware

**Status: DRAFT.** A verified backup of this box exists (2026-12-22, `BACKUP_RECORD.md`). The partition write-back path was tested on `misc` (PASS, 2026-12-22). Loader-mode and MaskROM restores are NOT TESTED, so **do not flash or erase boot-critical partitions**.

## What exists

- A full image of every partition except `userdata`, plus the GPT/idblock start area and the backup GPT. It is stored in a private folder on the build server, with SHA-256 values in `BACKUP_RECORD.md`.

## Restore paths (to be proven by T15)

| Situation | Path | Status |
|---|---|---|
| Android boots, one partition is damaged | `adb root`, then `dd` the saved image back to `/dev/block/by-name/<name>`. Verify with `sha256sum` | **PASS on `misc` (2026-12-22)**; other partitions NOT TESTED |
| Android does not boot, U-Boot works | Loader mode (`adb reboot loader` or the reset button), `rkdeveloptool wl <start-sector> <image>` from a USB host | NOT TESTED; needs a USB host with `rkdeveloptool` |
| Nothing boots | MaskROM (`2207:350a`): `rkdeveloptool db <loader>`, then write `head.img` at sector 0 and the partitions at the sectors in `PARTITION_ANALYSIS.md` | NOT TESTED; the loader must be built from this box's idblock or a matching rkbin loader |

Exact commands go here after T15. Every write needs per-operation maintainer approval (`docs/project/ENGINEERING_POLICY.md`, safety rule 1).
