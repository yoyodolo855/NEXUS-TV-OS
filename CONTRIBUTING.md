# Contributing

## Before you start

- Read the [engineering policy](docs/project/ENGINEERING_POLICY.md) (device safety, evidence, licensing) and [SECURITY.md](SECURITY.md).
- Check [PROJECT_STATUS.md](PROJECT_STATUS.md) and [ROADMAP.md](ROADMAP.md) for the current phase and open work.
- Before each work package, review the reference material that applies to it and record the language choice, explaining why it fits the component's performance, responsiveness, security and platform boundary.

## Branches and commits

- `main` is protected by review. Work on `feature/<topic>`.
- Commit messages: `<area>: <imperative summary>`, e.g. `hardware: add DRM connector collection`.
- One logical change per commit. Kernel patches follow kernel style (`git format-patch`, Signed-off-by).

## Required checks before a pull request

```sh
./tests/build/run_static_checks.sh      # syntax, read-only audit, secret scan
```

## Never commit

- Private keys, tokens, passwords, `.pem`/`.pk8`/`.x509` signing material.
- Firmware images, partition dumps, inventory archives containing serial numbers you have not reviewed.
- Proprietary binaries (rkbin, Mali, Realtek firmware, GMS).
- Full AOSP / kernel source trees (use manifests and patch series).

## Documentation

- Every hardware statement needs evidence and a confidence level.
- Every new service, tool, app module and parser needs a language review. Consider Rust first for memory safety, concurrency and low-overhead native work; preserve required Android, kernel and vendor ABIs when another language is the correct boundary.
- Every user-facing command needs: what it does, where to run it, expected output, what to do on failure.

## Writing style

Reference documentation (`docs/**`, `BUILD_HISTORY.md`, `README.md` and the other
top-level pages) is written for a reader who does not know the history.

- **Factual voice.** State what is, what was measured and what follows. Record
  opinion and speculation as an explicitly labelled open question, not as
  narration.
- **No first person.** Do not use "I", "we" or "our". Name the actor instead
  ("the operator", "the build VM", "the audit").
- **No second-person instructions in reference docs.** "You should run…" belongs
  in a procedure page, and there it is an imperative ("Run…"). Reference pages
  state requirements: "A handoff requires a verified-clean BCB."
- **Evidence classes on empirical claims.** Tag every factual claim about the
  device, a loader, a build or a measurement with **CONFIRMED** (verified against
  the device, a recorded artifact or a hash), **INFERRED** (derived from indirect
  evidence) or **NOT TESTED** (written or compiled but never validated on
  hardware). Use UNKNOWN for a value that was never determined. Do not upgrade a
  class without a new measurement.
- **No emoji.** Use plain text and Markdown structure for emphasis.
- **ISO 8601 dates.** `2026-12-25`, and `2026-12-25T14:03Z` when a time is
  needed. Never "yesterday", "recently" or a month name.
- **One statement, one home.** Give each conclusion a single authoritative
  document; other pages link to it instead of restating it. Point-in-time
  measurements go in [docs/recovery/EVIDENCE_LOG.md](docs/recovery/EVIDENCE_LOG.md);
  dated build entries go in [docs/kernel/BUILD_LEDGER.md](docs/kernel/BUILD_LEDGER.md).
- **Run the link checker** before a pull request that touches documentation:
  `python3 -I -B scripts/docs/check_markdown_links.py`.
