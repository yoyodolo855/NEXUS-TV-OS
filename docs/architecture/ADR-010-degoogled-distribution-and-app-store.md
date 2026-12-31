# ADR-010: De-Googled distribution with F-Droid as the only app store

**Status: ACCEPTED** (owner decision, 2026-12-31, recorded as D23). Supersedes
[D5](../../DECISIONS.md) and retires the `licensed-play` profile.

## Context

The product is an Android-based TV OS for one 4K box. Until now the repository treated
Google Mobile Services as absent by default but kept Play as a *proposed exception*,
conditional on a licence and certification that were never obtained. That exception is now
withdrawn: the release ships **F-Droid** as its app store and **no Google Play**.

The owner's requirement is a completely de-Googled OS. That is a product decision, not a
technical preference, and it has consequences that must be written down rather than
discovered at release.

## Decision

1. **No Google Play Store, no GMS, no Google account.** The `licensed-play` profile is
   retired. `docs/android/GMS_AND_PLAY_STORE.md` records the withdrawal.
2. **F-Droid is the shipped app store.** It is the only catalogue the release points at.
   Applications are free and open source by F-Droid's own inclusion policy, which matches
   the rest of this project.
3. **Applications the user wants but F-Droid does not carry are the user's choice**, via
   Android's standard installer. The OS does not bundle alternative stores, does not
   proxy another store, and does not implement Google accounts, Play Integrity or licence
   spoofing. Side-loading remains possible because Android permits it; it is not promoted.
4. **No component of the release may depend on a Google service** for boot, setup,
   updates, networking or core function.

## Consequences

### Usability that must be measured, not assumed

- **F-Droid is not a Leanback application.** Its client is built for touch. On a TV it
  installs and runs, but remote navigation is awkward, and "install from this source" has
  to be granted in settings. This is a genuine usability risk for a remote-only device and
  must be tested on the unit before release. Whether a remote-friendly fork is adopted is
  an open question, not a decision taken here.
- **The catalogue is FOSS-only.** Popular streaming clients, and many games, are absent.
  Users who want them will side-load.

### DRM and streaming — the largest real cost

Many streaming services require Google-certified DRM. Measured on the unit on 2026-12-31:

| Item | Finding | Class |
|---|---|---|
| Widevine HAL | `android.hardware.drm@1.3-service.widevine` running | CONFIRMED |
| TEE | `tee0`, `teepriv0`, `tee-supplicant` running | CONFIRMED |
| Keybox in `/vendor` or `/system` | not found | CONFIRMED (absence of a file) |
| **Widevine security level** | **L1 unconfirmed; L3 is the likely outcome** | INFERRED |

Widevine **L1** requires provisioning bound to a certified device. L1 is what HD and 4K
playback of protected content depends on. Without certification, the expected outcome is
**L3**, which limits protected playback to lower resolutions, and several apps refuse to
run at all without GMS regardless of DRM.

Therefore: **a de-Googled build of this box should be expected to lose the major streaming
apps.** That is a consequence of the decision, not a defect to be worked around, and no
attempt will be made to spoof attestation or integrity to recover it.

### What "de-Googled" does and does not mean here

- It does **not** mean removing AOSP. Android itself is Google-authored and Apache-2.0;
  the framework, System UI and providers stay.
- It **does** mean no GMS packages, no Play, no Google account, no Google update service,
  no Google connectivity check, no Google analytics or advertising identifiers.
- The existing package audit (`config/product/excluded.txt`, `play-core.txt`) becomes a
  guard against accidental Google packages rather than a licence boundary. `play-core.txt`
  is retained as the list of package IDs that must **never** appear.

## Verification

- `scripts/product/audit_packages.py` remains the release gate.
- The `licensed-play` profile has been **removed from the tool**, with the tests updated so
  the flag cannot return unnoticed. Keeping an unused licence path in a de-Googled release
  would be a trap for the next person.
- Network observation during setup, idle, playback and update must show no Google
  endpoints. This is a release check, not a one-off.
