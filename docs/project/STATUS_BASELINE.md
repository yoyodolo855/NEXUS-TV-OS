# NEXUS Phase 4 — status baseline

Snapshot taken 2026-12-26 for the daily status check. Regenerate figures rather
than trusting them; this file only records the method and the shape of the
answer.

## How the status check works

Read-only. It collects, in order:

1. `git log --oneline -1` and `git log --since='24 hours ago' --oneline | wc -l`
   — head commit and churn.
2. `python3 -B -m unittest discover -s tests/build|host|product|recovery -p 'test_*.py'`
   — Python suite counts. `tests/signing` holds a Rust-binary test: run
   directly it needs the built `nexus-artifact-guard` as `argv[1]`; under
   `discover` it uses a `target/` build if one exists and otherwise skips with
   that instruction instead of erroring. The authoritative run is the CI step
   that passes the release binary to `tests/signing/test_artifact_guard.py`.
3. `proot-distro login ubuntu --bind "$PWD:/nexus" -- bash /nexus/tests/build/test_launcher_core.sh`
   — launcher suites and check count.
4. `python3 -B scripts/docs/check_markdown_links.py` — link integrity.
5. `gh run list --branch feature/phase4-host --limit 2 --json headSha,conclusion`
   — CI state of the head commit.
6. Counts of `^- ` in `docs/kernel/BUILD_LEDGER.md` and
   `docs/recovery/EVIDENCE_LOG.md` — evidence growth.
7. `ROADMAP.md` phase table — the authoritative phase status.

## Phase definition (from ROADMAP.md)

| Phase | Gate | Blocking dependency |
|---|---|---|
| 0 Foundation | Structure reviewed and pushed | none |
| 1 Hardware research | SoC, DRAM, eMMC, PCB, Wi-Fi/BT, partitions CONFIRMED | PCB still open; DRAM narrowed to one of LPDDR2/3/4/4X, DDR3/DDR4 excluded (2026-12-28) |
| 2 Stock backup | Every partition backed up, restore reviewed | full recovery untested |
| 3 Feasibility | Decision approved | none |
| 4 Boot and kernel | Boots non-persistently; recovery proven | loader address semantics; hardware access |
| 5 Android platform | Reproducible AOSP build that boots | blocked on memory, not disk: `soong_build` peak 26 GB on a 31.3 GiB shared host, 25.7% stall; source syncs and Soong bootstraps (measured 2026-12-29) |
| 6 TV interface | UI tests pass on device | device |
| 7 Security and performance | Measured report | Phase 5 and device |
| 8 Hardware validation | Full matrix PASS | device |
| 9 Release | Signed release and guides | Phases 5-8 |

## Estimation rule

Remaining days are computed from the **unfinished phases** and re-reported
unchanged while nothing moves. A day count therefore only moves when a phase
gate closes or a new dependency appears; daily work that does not close a gate
leaves the estimate as it was. Blockers are listed separately and do not
inflate the count on their own.

## Current baseline (2026-12-26)

- Head: `5f37e52`, CI green, working tree clean.
- Python suites: build 58, host 14, product 15, recovery 14 — all pass.
- Launcher: 15 suites, 208,313 checks, pass.
- Links: 350 across 77 files, all resolve.
- Evidence: 50 build-ledger entries, 18 evidence-log entries.
- Phases closed: 0, 1 (partially — PCB/DRAM open), 2 (partially — recovery
  untested), 3, 4 (no — blocked on loader semantics and hardware).
