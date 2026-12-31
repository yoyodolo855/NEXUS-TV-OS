# Minimal Android 17 TV product

**Target, NOT TESTED.** Android 17 TV on the X88 Pro 20, using the [platform strategy](../architecture/ADR-001-platform-strategy.md). No reviewed Android 17 factory package baseline exists yet. The [2026-12-20 stock analysis](../hardware/STOCK_ROM_ANALYSIS.md) confirms Android 11 and `com.smartbox.launcher` on the inspected unit. It gives no Android 17 dependency list or performance baseline. Do not import the stock app set or publish personal inventories.

## Factory scope

- Keep one remote-friendly home screen, TV settings, essential setup, input method, accessibility, network and Bluetooth pairing, media playback infrastructure and the planned maintenance and signed update functions. Prefer existing platform functions over duplicate apps.
- Preserve the framework, System UI, providers, permissions, installer, credential and certificate services, network stack, media and TV input, supported WebView provider and all required modules, overlays, hardware services and transitive dependencies. Names vary by build. Verify the dependency graph and test each change. Never disable required components or security updates to save RAM or pass an audit.
- Omit optional browsers, phone apps, assistants, streaming clients, games, alternate stores, extra launchers, promotions, ad services, analytics agents, vendor updaters, task killers and debug utilities from the factory build. Users choose optional apps after setup. **The only app store in the release is [F-Droid](https://f-droid.org/); Google Play and GMS are withdrawn entirely** ([D23](../../DECISIONS.md), [ADR-010](../architecture/ADR-010-degoogled-distribution-and-app-store.md)). The default application set beyond the store is not yet decided.
- Require a release `user` build, enforcing SELinux, no root access, Android Debug Bridge (ADB) off by default, release signing, verified boot where enforceable and authenticated project OS updates. Review [security requirements](../security/SECURITY_ARCHITECTURE.md) independently.
- Compare repeated cold boots to usable home, remote response, frame timing, idle memory pressure, CPU, wakeups and playback drops on the same board, output mode, workload and thermal conditions. Record build IDs, runs and regressions against the last accepted build; investigate before release. Keep maintenance work on demand or scheduled while idle. Avoid persistent polling and forced process cleanup.

## Offline package gate

1. Derive `base.txt` independently from the pinned product build, module manifests and dependency review. List **every expected installed package** for the reference user, including `android`, overlays and disabled packages. For `licensed-play`, also prepare `play.txt` containing only the exact approved additions, including the [core IDs](../../config/product/play-core.txt). Lists use one bare case-sensitive ID per line, optional blank lines and whole-line `#` comments. No patterns or duplicates. Keep a review record per ID with purpose, source, version, signer, licence, dependency evidence and reviewer. Tie both lists to the build and setup stage. Never approve a list copied blindly from the observed inventory.
2. On a future authorized clean test build before personal installs or restores, save a complete listing for each relevant user. Example **READ**, Linux host with an already authorized test connection: `adb shell pm list packages --user 0 > installed.txt`. Expect successful exit and `package:ID` lines. Verify the intended TV user; substitute its numeric ID and use its matching baseline. On command failure, discard the capture and resolve access or user selection. Do not enable debugging on a release device for this check. See [ADB package manager](https://developer.android.com/tools/adb#pm). Keep captures and reports private.
3. On a Linux host from the repository root, with Python 3 and the private files in `$WORKDIR`, run the matching comparison:

```sh
python3 scripts/product/audit_packages.py --profile minimal --base "$WORKDIR/base.txt" "$WORKDIR/installed.txt"
```

```sh
python3 scripts/product/audit_packages.py --profile licensed-play --base "$WORKDIR/base.txt" --dependencies "$WORKDIR/play.txt" "$WORKDIR/installed.txt"
```

Exit **0**: JSON `PASS` for exact package membership. **1**: JSON `FAIL`; investigate `missing`, `excluded` and `unreviewed` IDs against source and build changes. **2**: invalid arguments, files or policy; check stderr and correct the inputs. Block release on either error. Review at build time; the tool never changes packages. [Explicit exclusions](../../config/product/excluded.txt) are examples enforced for both profiles. The base reserves `com.google.*` and Play core IDs for review; names cannot establish ownership. If a required platform component conflicts, stop and review the rule and provenance before proceeding.

This checks only supplied package names. It cannot verify capture completeness, signatures, enabled state, running code, other users, system partition contents, Android version, licensing or certification. Separately inspect the built images, native services, modular system packages (APEX), privileged grants and enabled components. **Package membership cannot prove network isolation.** Review endpoint configuration and measure traffic during setup, idle, playback, updates and Play use, including platform connectivity checks, time sync and third-party app traffic. Record destinations, purpose and observation limits; preserve essential security and connectivity functions.

For synthetic regression tests on a Linux host from the repository root, run `python3 -B -m unittest discover -s tests/product -v`. Expect `OK`; investigate any failed case before relying on the audit. These tests use temporary invented inventories and provide no device evidence.
