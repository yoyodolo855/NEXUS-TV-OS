# launcher

The launcher UI and APK are pending Phase 6. The standalone Java grid navigation component can be compiled and tested on AntiGem before platform integration. A Kotlin or Java Views adapter will need to map stable app identities to retained indices, hand focus to adjacent controls at grid boundaries and handle empty lists. Android accessibility, remote input and frame timing require device tests.

From the repository root with AntiGem's existing Ubuntu JDK:

```sh
proot-distro login ubuntu --bind "$PWD:/nexus" -- bash /nexus/tests/build/test_launcher_core.sh
```

On a Linux host with JDK 17 or 21, run `bash tests/build/test_launcher_core.sh`. Expect `GridFocus PASS`; compiler warnings or assertion failures stop the test. Temporary classes are removed on exit. No Android SDK, network or TV connection is needed.
