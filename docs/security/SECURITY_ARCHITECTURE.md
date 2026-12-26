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

## Exact-unit kernel experiment (2026-12-24)

From the repository root on the Linux build VM, using the pinned Hardkernel source and a previously compiled unsigned rtw88 directory:

```bash
bash scripts/build/configure-x88.sh "$HOME/nexus/kernel-hk-a14" "$HOME/nexus/out/x88-new"
bash tests/signing/test_wifi_modules.sh "$HOME/nexus/kernel-hk-a14" "${RTW_MODULES:?set the unsigned module directory}"
```

Use a fresh output directory under an existing parent. Expect `X88_CONFIG_DONE` and `PASS: disposable module signatures only; kernel loading untested`. Stop on a mismatch. Configuration alone generates no signing key. Do not use this output for release builds: Kbuild's default `certs/signing_key.pem` would generate a local key during compilation. Provision the independently controlled module trust certificate before a production build.

`x88-hardening.config` adds memory protections, requires signed modules, disallows debugfs by default and removes the Broadcom SDIO driver, FIQ debugger, SysRq, GPU profiling and vendor loader update interface. The revised compile experiment also excludes Rockchip's MMC vendor-storage backend after a compiler failure. Ordinary MMC block support stays required. The revised build passed with a disposable certificate and no reusable private key. Verify identity and calibration dependencies before any hardware use. This profile is for the RTL8821CS unit only. Retain the separate diagnostic profile for console testing. Check serial boot arguments, Wi-Fi power sequencing, SELinux policy, GPU performance and media playback before promotion. Enabling a kernel feature cannot establish runtime enforcement.

The offline module test uses the pinned kernel's `sign-file`, a one-day disposable RSA certificate, a temporary key on tmpfs and copies of the four modules. OpenSSL verifies detached CMS against that certificate and rejects altered content. No module is loaded. The VM has swap; this test environment is unsuitable for production keys.

## Isolated diagnostic profile (host only)

Keep this experiment separate from the Android kernel and the earlier diagnostic
build. Starting with the resolved diagnostic `.config` whose digest is pinned
in the wrapper (currently the 2026-12-25 config SHA-256 `afe3d2f0…`; applying
`isolated-off.txt` yields the recorded isolated config `8c0afd7c…`), use fresh
output paths on the Linux build host:

```bash
bash scripts/build/build-isolated-diagnostic.sh "$KERNEL" "$BASE/.config" "$OUT"
python3 -I -B scripts/build/check-x88-config.py --isolated "$OUT/.config"
bash scripts/build/build-diagnostic-ramdisk.sh "$KERNEL" "$RAM"
bash scripts/build/boot-layout-lab.sh "$KERNEL" "$OUT/arch/arm64/boot/Image" "$RAM/ramdisk.cpio.gz" "$LAB" uart2
python3 -I -B scripts/build/check-boot-memory.py "$LAB/layout.img"
```

The last command must return 1 (placement blocked); 2 means malformed input.
The following independent check boots extracted payloads with the QEMU virt DT:

```bash
bash scripts/build/smoke-packed.sh "$KERNEL" "$LAB" "$OUT/arch/arm64/boot/Image" "$RAM/ramdisk.cpio.gz" "$SMOKE"
```

The resolved config must omit block devices, MMC, MTD, USB, PCI, networking,
modules, vendor storage, pstore, watchdog and kexec, retain serial consoles,
initramfs support and hardening, and specify empty built-in boot arguments and
initramfs source. Parent dependencies can hide disabled Kconfig symbols. The
existing Python checker rejects duplicate declarations and enabled children;
shell drives the BSP's native `scripts/config` and a two-job LLVM build. These
host-only checks reuse the existing tools without adding runtime dependencies.
Disabling media also requires excluding the Samsung DCPHY and RGB13H LED
drivers, which use V4L2 fields absent from the reduced configuration.
The RKX110/X120 SerDes panel otherwise links against absent DRM and MIPI DSI
symbols. Keep this panel, its PWM driver and the parent MFD out of the probe.
The RK630 I²C driver expects the TV encoder register map, and the legacy
Rockchip USB PHY expects USB role helpers. Both fail linkage without their
respective subsystems. Exclude the RK630 family and the legacy PHY as well.

The ramdisk build checks ARM64 static PIE layout, separate executable and
writable loads, a non-executable stack, RELRO and the three-entry archive.
The packed smoke test accepts only the reviewed compressed ramdisk digest.
Review source, compiler, ELF permissions, archive contents and reproducibility
before changing that pin. Neither a config match nor an emulator pass verifies
the loader, the final DT, write isolation on hardware, or a safe return path.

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
