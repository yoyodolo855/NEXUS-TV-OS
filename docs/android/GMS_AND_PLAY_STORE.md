# Google Play Store and GMS

**Withdrawn 2026-12-31 (D23).** This document previously described `minimal` as the default
with a licensed Play variant as a proposed exception. That exception no longer exists.

The release **ships F-Droid as its only app store** and is **completely de-Googled**. No
Google Play Store, no Google Mobile Services, no Google account, no Google update service,
no Google connectivity check or analytics. See
[ADR-010](../architecture/ADR-010-degoogled-distribution-and-app-store.md) for the decision
and its consequences.

## What is excluded

- Google Play Store and Play Services.
- Google Services Framework and the account, authentication and sync services that depend
  on it.
- Google's own update and telemetry paths, and any component that requires them for boot,
  setup, updates, networking or core function.

`config/product/play-core.txt` is now a **denylist**: the package IDs listed there must
never appear in a release. It is no longer a licence boundary, because there is no licence
to honour.

## What is not excluded

Android itself. AOSP is Google-authored and Apache-2.0; the framework, System UI,
providers, permissions, media and TV input all stay. De-Googling removes proprietary
services, not the operating system.

## The honest cost

Two costs are accepted with this decision, and neither should be discovered at release:

1. **Streaming.** Certified DRM is the biggest casualty. Measured on the unit on
   2026-12-31: the Widevine HAL and a TEE are both present, but **no keybox exists** in
   `/vendor` or `/system`, so **Widevine L1 is unconfirmed and L3 is the expected
   outcome**. L1 is what HD and 4K protected playback depends on. Several services also
   refuse to run without GMS regardless of DRM. Expect the major streaming apps to be
   lost.
2. **Usability.** F-Droid is not a Leanback application; its client is built for touch and
   is awkward with a remote. Whether a remote-friendly fork is adopted is an open
   question.

Neither cost is to be worked around by spoofing device identity, attestation or integrity
results. That is out of bounds for this project.

## What users still get

Android's standard, user-approved installation path. Applications F-Droid does not carry,
or that a user obtains elsewhere, can be installed through the standard installer with the
usual permission checks. The OS does not bundle a second store, does not proxy another
store, and does not pretend to be a certified device.

## Release checks

- `python3 scripts/product/audit_packages.py --base ...` remains the package gate. The
  `licensed-play` profile has been **removed** from the tool, not merely retired, so no
  release path can select it.
- Network observation during setup, idle, playback and update must show **no Google
  endpoints**. Package membership cannot prove that; only measurement can.

References: [F-Droid](https://f-droid.org/), [Android compatibility overview](https://source.android.com/docs/compatibility/overview).
