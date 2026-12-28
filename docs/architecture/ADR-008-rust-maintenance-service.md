# ADR-008: Rust-first maintenance and security service boundary

## Status

Proposed for offline preparation. No Android platform build or device runtime
test exists.

The [shared performance library](../../platform/performance/) now provides
host-tested frame-counter, PSI, swap, memory-accounting and display observations.
Reuse it in a future report adapter. No permissions or daemon are needed for
the pure calculations. Android data access, workload identity and trusted
security status inputs remain separate integration gates.

## Context

NEXUS needs a lightweight maintenance feature covering security status,
performance observations, cache cleanup and selected storage checks. The
existing ADR-003 considered forking SD Maid SE, a mature GPL-3.0 application
with a broad feature set. A full fork would add a large rebasing and privilege
surface before the Android product exists.

## Evaluation

| Candidate | Strength | Limitation | Decision |
|---|---|---|---|
| SD Maid SE FOSS | Mature cleaners and TV manifest | Large GPL-3.0 fork; privileged integration still required | Keep as a future evaluated option |
| Android Kotlin/Java app only | Direct framework APIs and simplest UI | More exposed parsing and policy logic if native work grows | Use for UI/framework adapter |
| Rust native service | Memory-safe parsing, bounded workers, small policy core | NDK/Binder packaging and platform permissions need validation | Preferred for new policy and scanner core |
| Shell/Python service | Fast to prototype | Poor fit for privileged long-running service | Do not ship as a daemon |

## Decision

Design a small Rust core with no network permission and no persistent polling.
The Android Kotlin/Java adapter supplies framework data through narrow typed
calls; the Rust core validates and classifies observations, produces a bounded
report, and returns explicit action plans. Destructive actions remain separate,
user-confirmed Android framework calls. The first release should report status
and inspect storage; it should not automatically kill processes or delete user
media.

```mermaid
flowchart LR
  UI[TV Java/Kotlin UI] --> A[Small framework adapter]
  A --> R[Rust policy and report core]
  R --> O[Read-only observations]
  A --> U[User confirmation]
  U --> C[Explicit Android cleanup APIs]
```

The Rust core should initially handle: typed security findings, package-list
comparison, path allowlists, bounded file metadata scans, zram/LMKD/thermal
observation parsing and deterministic JSON reports. It must reject unknown
formats and forbidden paths. It must never access `/system`, `/vendor`, `/odm`,
`/metadata` or `/data/misc` cleanup targets.

## Consequences and gates

- Positive: smaller trusted policy surface, memory-safe parsing, low idle cost
  and host-testable logic before Android integration.
- Negative: JNI/NDK or AIDL boundary, Rust toolchain packaging and debugging
  complexity. SD Maid SE functionality is not reproduced automatically.
- Required before implementation: pin the Android API branch, choose AIDL/JNI
  boundary, confirm platform permission model, define GPL/Apache separation,
  compile with the actual Android Rust toolchain and add unit/fuzz/property
  tests for path and report parsing.
- Required before shipping: Android framework tests, SELinux policy review,
  D-pad accessibility tests, idle CPU/memory measurements and physical-box
  validation.

The service is a preparation target. It is not a privileged app, security
enforcement mechanism or release component until those gates pass.
