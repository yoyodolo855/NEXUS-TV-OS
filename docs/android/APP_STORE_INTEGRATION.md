# F-Droid integration into the ROM

**Status: planned, not implemented.** The release ships F-Droid as its only app store
([D23](../../DECISIONS.md), [ADR-010](../architecture/ADR-010-degoogled-distribution-and-app-store.md)).
This document records what bundling it correctly requires, from F-Droid's own project
documentation, so the build work does not start from guesswork.

> **Update 2027-01-01 — F-Droid 2.0 removes Privileged Extension installation.**
> The research below describes the legacy F-Droid 1.x design. F-Droid 2.0.0 explicitly
> removed installation through the Privileged Extension; 2.0.3 only migrates old
> PrivExt users. Since F-Droid 1.19 the **Session Installer** handles later updates after
> the first user-approved install, with no root/PrivExt. The recommended product store
> is therefore **F-Droid Basic 2.0.3** (`org.fdroid.basic`, GPL-3.0-or-later, Android 7+,
> includes Android TV banners and omits Nearby/panic features), with the official repo
> only by default. First install still needs user approval; zero-touch provisioning is
> not provided. Keep Privileged Extension only for a legacy F-Droid 1.23.2 fallback if
> zero-touch installation is proven mandatory. See
> [BUILTIN_APPS.md](BUILTIN_APPS.md) for the current selection.

## The requirement most projects miss

Since Android 5.0, **F-Droid cannot be given install privileges by itself, not even as a
system app**. The component that does the installing is a separate, deliberately tiny
package: the **F-Droid Privileged Extension**. F-Droid talks to it through an internal key
check, and the extension holds only the install and delete powers.

Consequences that matter for a TV:

- **"Unknown sources" can stay disabled.** Without the extension, every install forces the
  user through a settings toggle and a confirmation screen — on a remote-only device that
  is a genuinely bad experience, and it teaches users to enable a dangerous setting.
- **Background updates work** without a confirmation click per app.
- **System updates do not remove F-Droid**, because it is part of the system image.

## What goes into the build

| Item | Value |
|---|---|
| Package to place in the system image | `F-DroidPrivilegedExtension` via `PRODUCT_PACKAGES` |
| Source | `privileged-extension.git` from `https://gitlab.com/fdroid/`, mirror at `github.com/f-droid/privileged-extension` |
| Pinned revision used in F-Droid's own example | `refs/tags/0.2.14` |
| Licence | **Apache-2.0** (the extension), so bundling carries no copyleft obligation |
| Client licence | **GPL-3.0** — redistributing the APK means source must remain available |

F-Droid documents an `Android.mk` in that repository specifically so it can be pulled in
with `repo` and built into a product. The manifest fragment from their README:

```xml
<remote name="fdroid" fetch="https://gitlab.com/fdroid/" />
<project path="packages/apps/F-DroidPrivilegedExtension"
         name="privileged-extension.git" remote="fdroid"
         revision="refs/tags/0.2.14" />
```

The extension **trusts only official F-Droid builds** by default, and F-Droid recommends
also shipping `https://f-droid.org/F-Droid.apk` in the ROM. Both must be verified against
the published identities, which are pinned here so a future build can be checked without
searching:

- APK signing certificate SHA-256:
  `43238d512c1e5eb2d6569f4a3afbf5523418b82e0a3ed1552770abb9a9c9ccab`
- PGP signing key fingerprint:
  `37D2 C987 89D8 3119 4839 4E3E 41E7 044E 1DBA 2E89`

## Two things deliberately not done

1. **No privileged store of our own.** The extension grants only F-Droid the install path.
   Making our own app a privileged installer would be a much larger trust surface for the
   same benefit, and F-Droid's design exists to avoid it.
2. **No second catalogue, no Play proxy.** A "Play without Google" client (Aurora and
   similar) works by impersonating the Play API against Google's servers. That contradicts
   D23 and is not to be bundled.

## Open questions to settle before Phase 6

- **Leanback usability.** The F-Droid client is built for touch. It runs on a TV, but
  remote navigation is awkward. Whether to accept it, or to evaluate a remote-friendly
  fork, is undecided. This is the single largest UX risk in shipping F-Droid on this
  device, and it should be measured on the unit, not argued about.
- **Repository index.** Ship the official index only, or add a curated mirror later? Start
  with the official index; anything else is an availability question, not a product one.
- **Default application set.** Not decided. The store being F-Droid does not determine
  which apps ship.

## How to verify it worked

On a built image, before release:

```sh
adb shell pm list packages | grep -E 'org\.fdroid\.fdroid($|\.privileged)'
```

Both IDs must be present, and "Unknown sources" must remain **disabled** while an install
still completes. That last part is the real test: package presence alone does not prove the
privileged path works.

The package audit (`scripts/product/audit_packages.py`) will need both
IDs in the reviewed base list, with the provenance recorded as for any other package.

## Sources

- F-Droid client README (privileged install, unknown sources) — `github.com/f-droid/fdroidclient`
- F-Droid Privileged Extension README (build integration, signatures, OTA) —
  `github.com/f-droid/privileged-extension`
