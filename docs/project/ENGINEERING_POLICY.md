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

## 4a. Language, performance and tool selection

Consider Rust across the entire OS, including graphics, media, input, memory
management, diagnostics, system services, app logic and build infrastructure.
Prefer it where integration is straightforward and the resulting component
meets latency and memory budgets. Measure changes; avoid wholesale kernel or
bootloader rewrites. This preference extends beyond maintenance and security.

- For every new component, refactor, build tool, service, app module,
  diagnostic or host utility, record a short language and implementation review
  before coding. Consider Rust, C++, Kotlin, Java, Python and shell according to
  the component's ABI, latency, memory, portability, available toolchain and
  security requirements.
- Rust is the default first candidate for new security-sensitive, concurrent,
  parsing, networking, update, maintenance-service and host-tool code. Prefer a
  small Rust boundary when it improves memory safety or responsiveness without
  forcing an unnecessary kernel, bootloader or Android framework rewrite.
- Use C or C++ when an existing kernel, Rockchip, Android NDK, graphics, media
  or firmware ABI requires it. Keep the boundary narrow, validate inputs and
  add tests. Do not rewrite stable code solely because it is written in C or
  C++.
- Use Kotlin or Java for Android framework and UI integration when that is the
  supported platform contract. Move performance-critical or security-sensitive
  native parts to Rust only when the JNI/NDK boundary, packaging, debugging and
  measured benefit justify the added complexity.
- Use Python and shell for orchestration, inventory, reproducibility checks and
  offline analysis where their startup and runtime costs are acceptable. Do not
  use them for long-running privileged services when a safer compiled boundary
  is practical.
- Every language choice must include a failure model, resource budget, test
  plan, licensing review and a fallback or migration boundary. A faster
  language alone is not evidence of better performance; measure it on the
  target or a clearly identified emulator.
- At the start of each work package, review the reference material and checklists
  that apply to it. Documentation and tooling guide the work; they do not
  replace source review, tests or hardware evidence.

### Parallel and background work

Independent tasks may run in parallel on the build host. Assign separate files
to each worker and review the combined changes before pushing. Reserve the
deepest review for boot, integrity, security and ABI decisions. Keep device
operations, release authority and private evidence out of unattended jobs.
Never duplicate a running build, and never run more than two compile jobs on
the shared host.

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

## Repository access control

`main` is protected on the public repository and must stay protected:

| Rule | Setting |
|---|---|
| Pull request required | yes |
| Approving reviews | 1, stale reviews dismissed |
| Required status check | `checks` (the single CI job), strict |
| Force push | denied |
| Branch deletion | denied |
| Conversation resolution | required before merge |

Rationale: the repository publishes an operating-system project. A direct push
to `main` bypasses CI and any review, which is how an unverified boot path, a
removed safety check or a leaked value would reach the default branch. Protection
is a repository setting, not a file, so record any change to it in
[DECISIONS.md](../../DECISIONS.md).

## Committing while parallel work is in flight

Parallel tasks share one working tree. A commit made while another task is still
writing captures a partial file, and the result is a broken build at `HEAD` even
though every individual change was reviewed.

Rules:

1. Never run `git add -A` while a parallel task is running. Stage explicit paths,
   and only paths whose author has reported completion.
2. A task reports completion before its files are committed. Its report must name
   every file it changed.
3. After any commit that touches build scripts, run the affected script once, not
   only the test suite. Tests can pass while a script is broken if no test
   executes the broken path.
4. If a broken commit reaches the branch, restore the last working revision of the
   specific file rather than reverting the commit, and record what was restored
   and why.

## Reading a verification result

A long build prints hundreds of lines. Twice this project reported a failing gate
as passing because the output was read only far enough to see the expected
markers, without reading the verdict line.

Rules:

1. Run any verification that takes more than a few seconds through
   `scripts/build/run-verdict.sh`, naming the exact token the command prints on
   success, for example:
   ```bash
   bash scripts/build/run-verdict.sh --pass LAYOUT_ONLY_DONE -- \
     bash scripts/build/boot-layout-lab.sh ...
   ```
   It prints one line, `VERDICT PASS: <token>` or `VERDICT FAIL: <reason>`, and
   fails when the token is absent, repeated, or accompanied by a forbidden token
   or a non-zero exit. No other output reaches the caller.
2. When a script is run directly, quote the verdict line in the report, not a
   summary of the surrounding output. "I saw the markers" is not a result.
3. A wrapper that cannot fail is worthless: `tests/build/test_run_verdict.sh`
   covers pass, absent, repeated, forbidden, non-zero-exit and usage paths, and
   the cases are checked by breaking the rule as well as obeying it.
4. `--forbid` sees only the wrapped command's own stdout and stderr. When a script
   writes its evidence to another file, `--forbid` protects nothing there. For
   the QEMU smoke that file is the guest serial log, and crash detection belongs
   to `smoke-qemu.sh`; a test pins that limitation rather than leaving it
   implied.
