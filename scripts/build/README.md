# Compile the X88 Pro 20 kernel, board description and Wi-Fi modules

## Isolated experiments

### Phase 4 boot layout lab

On Ubuntu with `fdtput`, GCC, Python 3 and the prerequisites below, run from the repository root with separate fresh output paths:

```bash
bash scripts/build/boot-layout-lab.sh "$HOME/nexus/kernel-hk-a14" "${IMAGE:?ARM64 kernel Image}" "${RAMDISK:?diagnostic ramdisk}" "$HOME/nexus/work/layout-new"
```

Expect `LAYOUT_ONLY_DONE`. Inspect `dt.log` or the first failing check before retrying. The pinned packers create a synthetic Android v2 fixture with one Rockchip resource entry and two copies of a modified lab DTB. The verifier reconstructs the legacy ID, RSCE entry, both tree slots, payloads and padding from the inputs. SHA-1 is required by the historical file format; the separate SHA-256 manifest records artifacts. This lab checks bytes only. **Do not transfer or flash the fixture.** See [loader and memory constraints](../../docs/recovery/RAM_BOOT_READINESS.md).

The lab uses `dtc` to rewrite property padding after `fdtput`, then compares decoded trees and checks that another serialization produces identical bytes. `lab-isolation.sh` applies and rechecks the fixed 20-node disabled set before and after packing; run `bash tests/build/test_lab_isolation.sh` for its synthetic regression tests. Earlier lab fixtures have different hashes.

To test the extracted diagnostic payloads with the same original inputs and a fresh output directory:

```bash
bash scripts/build/smoke-packed.sh "$HOME/nexus/kernel-hk-a14" "$HOME/nexus/work/layout-new" "${IMAGE:?diagnostic Image}" "${RAMDISK:?diagnostic ramdisk}" "$HOME/nexus/work/roundtrip-new"
```

The pinned unpacker must recover all four components exactly. Expect `PACKED_PAYLOADS_DONE (virt only)` after the QEMU test and final hash checks. QEMU supplies its own device tree and bypasses the Android loader. The physical boot restrictions still apply.

### Experimental hardened link

`bash scripts/build/build-x88-test.sh "$HOME/nexus/kernel-hk-a14" "$HOME/nexus/work/x88-link-new"` configures a fresh test build. Requires OpenSSL and the kernel prerequisites below. Expect `X88_TEST_COMPILE_DONE`; stop on any error. It discards the private key at certificate generation and checks the embedded certificate. This purposely prevents signing loadable modules for this test kernel. Repeated outputs will differ because of the fresh certificate. Never use this profile for a device trial.

### GPU and emulator

On the Ubuntu host with the prerequisites below plus GCC, the AArch64 GCC cross toolchain, static libc, cpio, gzip and QEMU system ARM, use fresh paths:

```bash
set -eu
kernel=$HOME/nexus/kernel-hk-a14
run=$(mktemp -d "$HOME/nexus/experiment.XXXXXXXX")
bash scripts/build/check-g52.sh "$kernel" "$run/gpu"
bash scripts/build/build-diagnostic-ramdisk.sh "$kernel" "$run/ram"
bash scripts/build/build-diagnostic-kernel.sh "$kernel" "$run/diag"
bash scripts/build/smoke-qemu.sh "$run/diag/arch/arm64/boot/Image" "$run/ram/ramdisk.cpio.gz" "$run/serial.log"
```

Expect `G52_COMPILE_DONE`, `RAMDISK_DONE`, `DIAGNOSTIC_KERNEL_DONE` and `QEMU virt smoke: PASS` respectively. Stop on a missing marker and inspect the first error. The GPU build checks objects separately; the diagnostic build uses PL011 for QEMU, keeps the `ttyFIQ0` FIQ console, PSTORE/ramoops, legacy KEXEC and NETCONSOLE, excludes MMC block access, and validates the resolved `.config` before and after compilation via `check-x88-config.py --diagnostic`. The emulated board has no X88 peripherals. Never flash these outputs.

The host-only isolated wrapper pins the recorded 2026-12-25 diagnostic config (`afe3d2f0…`) before applying `kernel/configs/isolated-off.txt`, which also excludes KEXEC/KEXEC_FILE/CRASH_DUMP. Its guard test rejects a mismatched base before any compile or Image creation.

## Baseline

Run from this repository's root on the Linux build host, as the unprivileged build user. These commands only compile. They do not produce a boot image, connect to a box or install anything.

Use a clean Hardkernel checkout at `3d9a2eac47af7496d54715c33045d89e9a27213b` and a local `lwfinger/rtw88` repository containing `f1dd7c3a5b87478ab23c3dbb1f8f0d6b82f3f71c` ([sources](../../docs/research/SOURCES.md)). Use paths without whitespace. The host needs the kernel build dependencies, Bash, GNU coreutils, Git, tar, LLVM/Clang, ccache, cpp, dtc, fdtget and modinfo. The reference host uses Clang 18.1.3 and dtc 1.7.0.

```bash
(
  set -eu
  kernel=$HOME/nexus/kernel-hk-a14
  run=$(mktemp -d "$HOME/nexus/build.XXXXXXXX")
  echo "Build directory: $run"
  bash scripts/build/build-nexus-dtb.sh "$kernel" "$run/dt"
  bash scripts/build/build-kernel-nexus.sh "$kernel" "$run/out" "$run/compile.log"
  bash scripts/build/build-wifi-rtw88.sh "$run/out" "$HOME/nexus/rtw88" kernel/wifi/rtw88/Kbuild.nexus
)
```

Require exit status zero at every stage. On failure, stop, read the first error and inspect `compile.log` for kernel compiler errors. Keep the failed directory for diagnosis and retry in a new directory. Never clean an existing checkout or reuse the previous build's artifacts.

| Last line | What passed | Where to look |
|---|---|---|
| `DTB_DONE` | Board identity, live 3-bank `/memory`, reserved logo/LUT/CMA/ramoops, `chosen`/`fiq-debugger`/UART2 console contract, disabled DDR/NPU, IO-domain voltages, checked eMMC/OTG parity and Bluetooth/Wi-Fi pins in the compiled DTB | `dt/rk3566-nexus-x88pro.dtb` |
| `KERNEL_DONE` | Android 14 base, repository fragment settings, `Image modules`, nonempty release and symbol table | `out/arch/arm64/boot/Image`, `out/Module.symvers` |
| `WIFI_DONE` | Release, SDIO alias, versioned imports, dependencies and firmware hash ([requires kmod and Python 3.9+](../../kernel/wifi/README.md)) | `out.rtw88.<random>/` next to `out`; the script prints the path |

The kernel wrapper defaults to a new directory under `~/nexus/out` if no output path is supplied. An explicit output path must be new. Existing logs and DTBs are protected. Leave `NEXUS_FRAGMENT` unset: the wrapper now always uses `kernel/configs/nexus_x88pro.config`. It merges the fragment in the output directory. The Wi-Fi wrapper builds a Git archive of the pin, so local rtw88 edits and untracked files stay outside the build.

For a host-only regression check, run `bash tests/build/test_build_guards.sh` here. It uses fake kernel tools and real device tree tools on temporary fixtures. Expect `Build wrapper tests: PASS`. A failure blocks submission; inspect the failed guard before running a full build. See [build history](../../BUILD_HISTORY.md) for actual compilation results.
