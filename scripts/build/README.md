# Compile the X88 Pro 20 kernel, board description and Wi-Fi modules

## Isolated experiments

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

Expect `G52_COMPILE_DONE`, `RAMDISK_DONE`, `DIAGNOSTIC_KERNEL_DONE` and `QEMU virt smoke: PASS` respectively. Stop on a missing marker and inspect the first error. The GPU build checks objects separately; the diagnostic build uses PL011 for QEMU and excludes MMC block access. The emulated board has no X88 peripherals. Never flash these outputs.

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
| `DTB_DONE` | Board identity, disabled DDR scaling and NPU, both fixed voltages and all eight I/O domain supplies in the compiled DTB | `dt/rk3566-nexus-x88pro.dtb` |
| `KERNEL_DONE` | Android 14 base, repository fragment settings, `Image modules`, nonempty release and symbol table | `out/arch/arm64/boot/Image`, `out/Module.symvers` |
| `WIFI_DONE` | Four module release strings and the RTL8821CS SDIO alias | `out.rtw88.<random>/` next to `out`; the script prints the path |

The kernel wrapper defaults to a new directory under `~/nexus/out` if no output path is supplied. An explicit output path must be new. Existing logs and DTBs are protected. Leave `NEXUS_FRAGMENT` unset: the wrapper now always uses `kernel/configs/nexus_x88pro.config`. It merges the fragment in the output directory. The Wi-Fi wrapper builds a Git archive of the pin, so local rtw88 edits and untracked files stay outside the build.

For a host-only regression check, run `bash tests/build/test_build_guards.sh` here. It uses fake kernel tools and real device tree tools on temporary fixtures. Expect `Build wrapper tests: PASS`. A failure blocks submission; inspect the failed guard before running a full build. See [build history](../../BUILD_HISTORY.md) for actual compilation results.
