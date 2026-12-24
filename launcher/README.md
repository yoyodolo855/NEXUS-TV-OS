# launcher

The launcher UI and APK are pending Phase 6. The standalone Java grid navigation component can be compiled and tested on AntiGem before platform integration. A Kotlin or Java Views adapter will need to map stable app identities to retained indices, hand focus to adjacent controls at grid boundaries and handle empty lists. Android accessibility, remote input and frame timing require device tests.

From the repository root with AntiGem's existing Ubuntu JDK:

```sh
proot-distro login ubuntu --bind "$PWD:/nexus" -- bash /nexus/tests/build/test_launcher_core.sh
```

On a Linux host with JDK 17 or 21, run `bash tests/build/test_launcher_core.sh`. Expect `GridFocus PASS`; compiler warnings or assertion failures stop the test. Temporary classes are removed on exit. No Android SDK, network or TV connection is needed.

## Standalone Android packaging test (AntiGem)

The development-only `org.nexustv.gridprobe` exercises focus with ten numbered buttons. It declares no permissions or HOME intent. Exclude it from factory images. Its API 34 target matches the Android 14 bring-up stage. Minimum Android 11. It is separate from the future launcher.

Use AntiGem AAPT2 16.0.0.4-4, Ubuntu JDK 21, Python 3 and these local inputs outside Git:

- `$HOME/.cache/nexus-android/android.jar`: [AOSP API 34 public stubs](https://android.googlesource.com/platform/prebuilts/sdk/+/refs/tags/android-14.0.0_r67/34/public/android.jar), Git blob `63081055d9f6d17cd72cdda0be733bb190c68b14`.
- In the same cache directory use `apt-get download d8=37.0.0` from the configured Termux repository, then `dpkg-deb -x d8_37.0.0_all.deb extracted`. The script checks both JAR hashes before compilation.

Run `bash scripts/build/antigem-grid.sh out/grid-new` from the repository root with a fresh output path. Expect a Leanback activity and SHA-256 for `grid-unsigned.apk`. Stop on failure. This command does not sign or install anything.

2026-12-24: two AntiGem builds compared identical (`2e6d49d661b6f8e70b7ee9327b910a812d39aca2f823c46dc68bd322e6476e29`). A separate disposable-key copy passed `apksigner verify` using APK signature scheme v3. No runtime test or release authorization.
