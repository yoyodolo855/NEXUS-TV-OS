# ADR-009 — Platform feasibility on the available build host

**Status: ACCEPTED, 2027-01-01. Decision: keep the existing Android platform direction on the upgraded build VM (Option A path; Options C and D rejected).**
This record exists because a measured constraint has invalidated an assumption in
ADR-001, and the project's own rules say a change of direction is decided in an
ADR rather than by drift.

## Context

ADR-001 chose Android, with Android 17 (`android17-qpr2-release`) as the newest
step and Android 14 as the fallback. Phase 5 is "a reproducible AOSP build that
boots".

On 2026-12-29 the build was attempted on the available host and measured:

| Measurement | Value |
|---|---|
| Host | 31.3 GiB RAM, 32 GiB swap, **4 CPUs**, 301 GB free |
| Source sync (`android-17.0.0_r2`, shallow, partial clone) | **succeeded**, 164 GB tree |
| Build system bootstrap (`lunch`, `m nothing` to Soong self-build) | **succeeded** |
| `soong_build` on the full tree | **26 GB RSS**, 29.4 of 32 GB used, 14.8 GB swap, **25.7% memory stall** |

The run was stopped deliberately because the machine also carries unrelated
services. A follow-up attempt to bound the process with `GOMEMLIMIT` failed for a
specific reason: AOSP launches `soong_build` with a curated environment
(`invocationEnv := make(map[string]string)`), so the Go runtime limit never reached
the process. Patching that map did not change it; the real launch path was not
located in the time available.

Two properties make this a hard blocker rather than a tuning problem:

- **`soong_build` analyses the whole tree before any target is selected**, so
  building a single module costs the same memory as building everything. There is
  no `-j` to lower.
- **The host is shared.** Even if the build could swap its way through, doing so
  degrades unrelated workloads for hours, which this project has already done once
  by mistake on 2026-12-29 and should not repeat.

## Options

**A. A larger build host.** The straightforward answer: 64 GB and 16+ cores is the
documented floor. Out of reach today; the owner has stated the current host is the
limit.

**B. A reduced Android tree.** Sync a manifest subset so `soong_build` analyses less.
Unproven and risky: the Android build graph is heavily cross-referenced, and the
effort would be spent discovering which omissions break the build rather than
building an OS. Worth a bounded experiment, not a plan.

**C. A non-Android platform for this unit.** A minimal Linux userspace over the 6.1
kernel this project already builds and links. It is:
- buildable on this host (kernel builds fit comfortably; a musl userspace is small),
- consistent with decision D22 (new components in Rust),
- aligned with the stated goals — small, fast, no Google services — far better than
  AOSP on a 6.1 GiB RK3566,
- **but** it contradicts ADR-001 and would abandon the Android application ecosystem,
  the vendor GPU stack assumptions in ADR-005, and the Launcher work in Phase 6.

**D. Keep the vendor Android and stop at the kernel.** Ship the hardened NEXUS
kernel, recovery and boot work over stock Android 11, without a rebuilt platform.
Honest, deliverable on this host, and much smaller in scope than the roadmap.

## Consequences of each

| Option | Phase 5 | Phases 6–9 | Cost |
|---|---|---|---|
| A | possible | unchanged | money |
| B | maybe | unchanged | weeks of unknown yield |
| C | becomes "build a lean userspace" | rewritten for Linux | invalidates ADR-001, ADR-005 and Phase 6 |
| D | withdrawn | most withdrawn | smallest deliverable |

## Recommendation

**Do not choose by preference; choose by what can be verified.** The project's own
standard is that a claim is worth what a measurement supports. On that standard:

- Option A is the only one that preserves the current plan, and it needs hardware
  the owner has said is unavailable.
- Option C is the only one that produces a real OS *on this hardware*, and it is
  the only option whose build cost has been measured to fit.
- Option D is the only one that ships something soon.

The honest recommendation is **A if the host can change, otherwise C** — with D as
the fallback if the owner prefers to keep Android at any cost. **This ADR does not
select among them.** ADR-001 stays in force until this is accepted, and Phase 5
stays blocked and reported as blocked until then.

## What is not in question

None of the Phase 4 work depends on this decision. The kernel, the diagnostic
artifacts, the loader audit, the recovery path and the device documentation are
useful under every option, and the boot experiment remains the next step regardless.

## Measured outcome, 2026-12-31: the blocking premise no longer holds

This ADR was opened because `soong_build` needed 26 GB RSS on a 31.3 GiB host. The host has
since been upgraded to **61.3 GiB**, and the same tree was built to completion:

| Measurement | Value |
|---|---|
| Target | `android-17.0.0_r2`, unmodified |
| Result | **`Build Succeeded: 231893 steps`, `EXIT=0`** |
| Elapsed | **28 h 36 m** (2.29 steps/s) |
| Disk | about 260 GB for tree plus `out/`; 182 GB free afterwards |
| Product | `generic_arm64` — **not a bootable device image** |

So the specific constraint this ADR was raised about — memory pressure making
`soong_build` impossible — **is resolved by the upgrade**. Options A (larger host) and B
(reduced Android tree) are no longer motivated by memory.

What remains true, and is a different concern:

- the build is **slow** rather than impossible, which matters for iteration but not for
  feasibility;
- the completed product is a **generic platform**, not a device image. There is no kernel
  to pack, so `boot.img` is absent and `ramdisk.img` is a stub. "AOSP builds" and "the
  device boots" are separate gates, and only the first is demonstrated.

**The decision in this ADR is left to the owner.** The evidence now supports keeping the
existing direction (build the platform on this host) rather than changing platform target,
because the host completed the work it was said to be unable to do.

## Decision (2027-01-01)

The owner confirmed the build VM was upgraded to 64 GB class RAM with sufficient disk
(the host reports 62 GiB visible and 214 GiB free after workspace cleanup) and directed
all project work to that VM. The owner also reiterated that the target remains the
de-Googled Android-based NEXUS TV OS and that the Rust preference is independent of host
size.

**Accepted: continue the existing Android platform plan on the build VM.** The
memory-pressure blocker that opened this ADR is gone; the completed `android-17.0.0_r2`
platform build demonstrates the host can do the work. Options B (reduced tree), C
(non-Android Linux userspace) and D (kernel only over stock Android) are not chosen:
C and D would abandon the Android TV ecosystem the owner wants, and B is unnecessary now
that the full tree builds.

Rust remains the preferred language for new userspace components under D22; that is a
code-quality choice, not a reason to change the platform or host.

Consequences: Phase 5 is unblocked and moves from "build the platform" to "build a
bootable device target", using the verified 6.1 kernel/DTB, the fixed boot-image packer,
the matching RTL8821CS modules and a NEXUS device product configuration. The platform
build is still not a device image until that target boots on hardware.
