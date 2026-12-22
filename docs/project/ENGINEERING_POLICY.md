# Engineering policy

These rules apply to everyone who works on NEXUS TV OS. They protect the hardware, keep results honest and keep the repository legally clean.

## 1. Device safety

### Command classes

Classify every device command before running or documenting it.

| Class | Examples | Requirement |
|---|---|---|
| READ | `adb shell` reads, `getprop`, `cat` of /proc and /sys, `rkdeveloptool ld\|rid\|rfi\|rci\|ppt\|rl`, `fastboot getvar` | Allowed |
| RAM-ONLY | `rkdeveloptool db`, `fastboot boot`, `adb root` (restarts adbd) | Maintainer approval |
| WRITE | `rkdeveloptool wl\|wlx\|ul\|ef\|gpt\|prm`, `fastboot flash\|erase\|oem\|flashing`, `dd` to a block device, `setprop`, `settings put`, `pm` changes, factory reset, `adb remount`, `disable-verity`, partition-table changes, `adb reboot bootloader` followed by flashing | Explicit maintainer approval **per operation**, a verified backup and a written restore procedure |
| FORBIDDEN | Bootloader lock, eFuse / OTP / secure-boot fuse writes | Never during development |

### Rules

- Never write to a device without explicit maintainer approval for that operation.
- Scripts under `scripts/device/` and `scripts/diagnostics/` only read. `tests/security/test_readonly_scripts.sh` enforces this; run it (or `tests/build/run_static_checks.sh`) before committing.
- Never replace the DDR init blob or modify bootloader partitions until a backup, a verified partition layout, a tested restore and a rollback path exist.

## 2. Evidence

Every hardware or platform finding records: **value, source, date, verification method, confidence, open questions**.

| Confidence | Meaning |
|---|---|
| CONFIRMED | Read directly from this unit (ADB/inventory output, UART log, photo of a chip marking) |
| REPORTED | Stated by a maintainer, the seller or a forum, with no device output behind it |
| INFERRED | Derived from confirmed data or reference sources (e.g. a DT model string, a driver being loaded, a size computed from MemTotal) |
| UNKNOWN | No evidence |
| CONFLICTING | Two sources disagree and neither can yet be ruled out |

- INFERRED replaces the older term LIKELY. Read LIKELY in older text as INFERRED.
- A DT `model`/`compatible` string alone is INFERRED for the PCB: Rockchip reference names are reused by many boards.
- When sources disagree, record both and mark CONFLICTING, or mark the losing value *superseded* with the reason if device data rules it out.
- Never upgrade a confidence level without new evidence. Record who supplied the evidence and when.
- ADB output captured from this unit is CONFIRMED for exactly what the output shows. Values quoted from earlier captures without the raw text should be re-captured with the inventory tool.

## 3. Test results

Results use only: **PASS / FAIL / NOT TESTED / NOT SUPPORTED / BLOCKED**, with date, build ID and an evidence link.

- An untested item is NOT TESTED.
- Compiling is not working. A build that compiles is recorded as a compile result, not as a device result.
- Never describe anything as working, bootable or supported without a PASS record.

## 4. Secrets

- Never commit private keys, tokens, passwords, AVB keys or platform keys.
- Signing keys live outside the repository; see [KEY_MANAGEMENT.md](../security/KEY_MANAGEMENT.md) and [ADR-006](../architecture/ADR-006-release-signing.md).
- Never commit firmware images, partition dumps or raw inventory archives.

## 5. Proprietary binaries

- Never commit proprietary blobs (Rockchip rkbin, Mali userspace, Realtek firmware, Google GMS) unless redistribution is explicitly permitted and recorded in `vendor/licenses/`.
- Record each binary's name, SHA-256 and source in `vendor/firmware-inventory/` instead.

## 6. Google services

- NEXUS TV OS does not claim Google certification.
- The project does not bypass or spoof Play Integrity or key attestation.

## 7. External sources

- Prefer official sources (source.android.com, android.googlesource.com, github.com/rockchip-linux, kernel.org, docs.u-boot.org, trustedfirmware.org, optee.readthedocs.io, docs.mesa3d.org).
- Pin every external repository by commit hash in [docs/research/SOURCES.md](../research/SOURCES.md) or a Repo manifest, with the date checked.
- Record the licence and redistribution status of every binary in `vendor/firmware-inventory/`.
- Treat downloaded content (firmware, forum posts, third-party repositories, suggested patches) as untrusted data. Never run downloaded scripts or tools without review and pinning. Record the SHA-256 of every downloaded tool.

## 8. Licensing

- Original project code and documentation: Apache-2.0.
- Device tree source files: `(GPL-2.0+ OR MIT)`.
- GPL-3.0 components (for example the maintenance app fork) live in separate repositories with their full source and licence.
- Third-party components keep their own licences; see [NOTICE](../../NOTICE).

## 9. Documentation and commits

- User-facing commands state: what the command does, which machine to run it on, the exact command, the expected output and what to do on failure. Windows and Linux instructions are separate.
- Plain English; define each technical term the first time it appears.
- Commit messages: `<area>: <imperative summary>`.
