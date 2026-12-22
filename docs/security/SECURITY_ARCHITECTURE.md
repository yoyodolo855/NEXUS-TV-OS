# Security architecture (target, not implemented)

| Feature | Target | Depends on | Status |
|---|---|---|---|
| SELinux | Enforcing, no permissive domains in user builds | Device policy | NOT TESTED |
| Verified Boot (AVB 2.0) + dm-verity | Enforced with our own key | Bootloader support (UNKNOWN on this board) | NOT TESTED |
| Rollback protection | Rollback index stored in tamper-resistant storage | RPMB/OP-TEE support (UNKNOWN) | NOT TESTED |
| File-based encryption | Enabled | Kernel inline/software crypto, keystore | NOT TESTED |
| KeyMint / Gatekeeper | TEE-backed if OP-TEE TA exists, otherwise software, documented as such | OP-TEE | NOT TESTED |
| Production props | `ro.debuggable=0`, `ro.secure=1`, `ro.adb.secure=1`, USB debugging off by default | Build config | NOT TESTED |
| Signed OTA | Signature-verified updates, no downgrade, only from the project repo; bootloader excluded | ADR-002 | NOT TESTED |
| Bootloader lock | **Not done in development.** Considered only after recovery is proven, with maintainer approval | Everything above | NOT TESTED |

## Stock baseline (CONFIRMED, inventory E4, 2026-12-20)

| Feature | Stock value | NEXUS target |
|---|---|---|
| Build type | userdebug, release-keys, `ro.debuggable=1` | user build |
| SELinux | Permissive (kernel cmdline) | Enforcing |
| ADB | `ro.adb.secure=0` (no key prompt), network ADB on TCP 5555 enabled by property | Off by default, key-authenticated when on |
| AVB | Bootloader unlocked, `verifiedbootstate=orange`, verity enforcing | Own key; lock only after proven recovery |
| Encryption | FBE v2 aes-256-xts with inline crypto | Keep |
| TEE | OP-TEE 3.6; Keymaster 4.1, Gatekeeper and Weaver on OP-TEE | Keep TEE backing; KeyMint on Android 14+ needs a matching TA (UNKNOWN) |
| Kernel module signing | None (MODVERSIONS only) | Signed modules |
| Fingerprint | Spoofed Pixel 5 fingerprint | Honest NEXUS fingerprint; no certification claims |
| Vendor services | `abc` daemon with root-service property; OEM FOTA client and app market | Removed |
| DRM nodes | 0666 | Group-restricted |
| Security patch | 2021-06-05 | Current AOSP patch level of the chosen release |

Rule: a feature is described as supported only after an on-device test records PASS in `HARDWARE_TEST_RESULTS.md`.
