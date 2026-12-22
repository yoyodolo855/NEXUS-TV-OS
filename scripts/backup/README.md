# scripts/backup

Backup scripts (Phase 2). Backups must be verified by SHA-256 and re-read.

| Script | What it does | Device access |
|---|---|---|
| `backup-emmc-adb.sh` | Reads partitions from the box over ADB (needs `adb root`), saves gzip images, compares box-side and host-side SHA-256, writes `MANIFEST.txt` | READ only on the box (`dd if=`, `sha256sum`); `adb root` itself is RAM-only and needs approval |

Plan and result: `docs/recovery/BACKUP_PLAN.md`, `docs/recovery/BACKUP_RECORD.md`. Output contains private data (serial, MAC, secure storage): keep it in git-ignored `backups/` or a private chmod-700 folder, never in git.
