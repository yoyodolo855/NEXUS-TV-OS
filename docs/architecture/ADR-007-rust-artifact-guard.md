# ADR-007: Rust artifact guard at the release-signing boundary

## Status

Host build and fixture validation passed. Signing integration remains pending.

## Context

NEXUS has no complete Android product build yet, while the release-signing
boundary needs a small, reviewable component that can reject accidental or
malicious input changes before AVB, OTA or APK signing. Python and shell are
already used for build orchestration. The guard should add memory safety and a
small dependency surface without replacing Android's compatibility-critical
`avbtool`.

## Evaluation

| Candidate | Fit | Decision |
|---|---|---|
| Android `avbtool` | Required AVB metadata and signing compatibility | Retain; wrap with independent checks |
| Cosign / Sigstore | OCI and transparency-oriented signing | Useful for container provenance, does not create Android AVB footers |
| Minisign / signify | Simple detached file signatures | Useful for generic downloads, insufficient for AVB/OTA image construction |
| Python guard | Available immediately and easy to modify | Keep for existing audits; larger dynamic runtime surface |
| Rust standard-library guard | Small static host tool, explicit parsing and ownership | Selected for pre-signing artifact validation |

## Decision

Implement `tools/nexus-artifact-guard` as a dependency-free Rust 2021 CLI. It
accepts a root and tab-separated manifest, rejects unsafe paths and symlinks,
rejects likely private-key filenames, verifies regular-file size and SHA-256,
and emits a single machine-readable PASS result. It never receives a private
key and never performs signing.

```mermaid
flowchart LR
  B[Reproducible build] --> M[Immutable manifest]
  M --> G[Rust artifact guard]
  G --> P[Independent policy authorization]
  P --> H[HSM or non-exportable signing service]
  H --> V[avbtool / OTA verification]
  V --> R[Separate release approval]
```

## Consequences

- Positive: memory-safe parsing, no network or third-party runtime dependencies,
  explicit refusal of symlink escapes and private-material paths, easy static
  deployment on the VM.
- Negative: it does not establish artifact provenance by itself, does not
  validate AVB footer semantics, and cannot protect a compromised privileged VM
  or replace independent authorization and non-exportable key custody.
- Rust must be installed and pinned on the VM or a dedicated build environment;
  until then this source is not considered a passing binary.

## Verification plan

Run `cargo fmt --check`, `cargo test`, `cargo clippy --all-targets --all-features`
and a release build with the pinned Rust toolchain. Add integration tests for
duplicate entries, malformed hashes, size changes, symlink escapes, traversal,
private-material names and a valid multi-artifact manifest. Integrate only after
the binary hash is recorded and the VM service policy is independently reviewed.

The isolated Ubuntu Rust 1.75 build passed the checks above. The Rust engineer
review retained Rust for bounded streaming and used Python's standard-library
hashlib as an independent test oracle. No extra third-party source was imported.
The guard limits the manifest to 1 MiB and streams artifacts in 64 KiB reads.
Fail closed on any error. A future signer must authenticate the manifest and
consume the same immutable snapshot; this standalone process cannot guarantee
that another process opens the same bytes. See BUILD_HISTORY.md for the VM run.
