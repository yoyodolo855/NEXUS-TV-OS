# launcher

The first lightweight launcher APK and shared Java focus/catalog core are implemented for offline validation. The core uses stable app identities, restores focus after an app list refresh, and handles empty lists and incomplete grid rows. System launcher integration, accessibility review, remote behavior and frame timing still require device tests.

From the repository root with the workstation's Ubuntu JDK:

```sh
proot-distro login ubuntu --bind "$PWD:/nexus" -- bash /nexus/tests/build/test_launcher_core.sh
```

On a Linux host with JDK 17 or 21 and Python 3, run `bash tests/build/test_launcher_core.sh`. Expect `GridFocus and AppCatalog PASS` and Python `OK`; compiler warnings or assertion failures stop the test. Temporary classes are removed on exit. No Android SDK, network or TV connection is needed.

Each tile owns focused and idle backgrounds so moving focus reuses them and refreshing a focused button preserves its highlight. The offline source checks verify selector wiring and sRGB contrast (at least 4.5:1 for labels and 3:1 between fills). They cannot verify Android rendering, remote input or frame timing.

## Offline launcher APK (local build)

`org.nexustv.launcher` is a minimal Android TV home activity. It queries installed activities declaring `LEANBACK_LAUNCHER`, sorts them by visible label, displays them in a D-pad grid and starts the selected activity. It declares no permissions, uses no Google libraries and bundles no other apps. It only has the leanback launch category; it is not an Android HOME handler yet and must not be installed as a system default. Its API 34 target matches the planned Android 14 integration stage. Minimum Android 14.

Use AAPT2 16.0.0.4-4, Ubuntu JDK 21, Python 3 and these local inputs outside Git:

- `$HOME/.cache/nexus-android/android.jar`: [AOSP API 34 public stubs](https://android.googlesource.com/platform/prebuilts/sdk/+/refs/tags/android-14.0.0_r67/34/public/android.jar), Git blob `63081055d9f6d17cd72cdda0be733bb190c68b14`.
- In the same cache directory use `apt-get download d8=37.0.0` from the configured Termux repository, then `dpkg-deb -x d8_37.0.0_all.deb extracted`. The script checks both JAR hashes before compilation.

Run `bash scripts/build/build-launcher-grid.sh out/grid-new` from the repository root with a fresh output path. Expect a Leanback activity and SHA-256 for `grid-unsigned.apk`. Stop on failure. This command does not sign or install anything.

2026-12-24: earlier ten-tile focus probe builds compared identical (`2e6d49d661b6f8e70b7ee9327b910a812d39aca2f823c46dc68bd322e6476e29`). A separate disposable-key copy passed `apksigner verify` using APK signature scheme v3. The current dynamic-app build passed strict JDK 17 compilation and manifest inspection, SHA-256 `19cde2abb5cfd8afddef0a7b6b990cdd1e9bbf4c80b712d52942037cf3a5cd33`. It remains unsigned and has no emulator or device runtime test. It is not release-ready.
