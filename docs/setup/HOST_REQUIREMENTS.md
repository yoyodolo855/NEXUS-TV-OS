# Build host requirements

The TV box is the target, **not** the build machine. Development is done without a desktop PC: code and documentation are written on an ARM-based Android device, which cannot build AOSP. All builds run on a remote Linux build server (ADR-005).

| Item | Minimum (official AOSP) | Recommended |
|---|---|---|
| CPU | 64-bit x86 | 16+ cores |
| RAM | 64 GB | 96-128 GB |
| Disk | 400 GB free (250 GB source + 150 GB build) | 1 TB NVMe SSD |
| OS | Ubuntu 18.04+ (64-bit) | Current Ubuntu LTS |

Source: https://source.android.com/docs/setup/start/requirements (checked 2026-12-18).

Detailed setup (`INSTALL_BUILD_ENVIRONMENT.md`, `BUILD_DEPENDENCIES.md`, `REPRODUCIBLE_BUILD.md`) will be written in Phase 3 once the target branch and kernel are decided.

## Project build server (set up 2026-12-21)

Builds run on a remote Ubuntu virtual machine, driven over SSH (ADR-005). Access details and keys stay outside the repository.

| Item | Value (measured 2026-12-21) |
|---|---|
| OS | Ubuntu 24.04.5 LTS, x86_64, KVM guest |
| CPU | 4 vCPU |
| RAM | 7.7 GiB, about 4.2 GiB free because other services run on the server |
| Swap | 32 GiB swap file, mode 0600, in `/etc/fstab` |
| Disk | 397 GB free |
| Build user | Dedicated account; key-only SSH; passwordless sudo only for apt, mkswap, swapon, fallocate, tee |
| Toolchain | clang/lld 18.1.3, aarch64-linux-gnu-gcc 13.3.0, dtc, ccache (5 GiB), u-boot-tools, bison, flex, libssl-dev, libelf-dev, dwarves |

### Toolchain test (2026-12-21): PASS

- Source: `rockchip-linux/kernel` branch `develop-6.1`, commit `77168c8d5ab82399f65a80e9f807b50ba37cf483`.
- Config: `rockchip_linux_defconfig` (a Linux config, not the Android one; it only proves the toolchain).
- Command: `make ARCH=arm64 LLVM=1 CC="ccache clang" -j4 Image rockchip/rk3566-box-demo-v10.dtb modules`.
- Result: exit 0, `Image` 34.7 MB, demo DTB 162 KB, no errors. Wall time **33 min 43 s** cold cache; peak memory 1.8 GB.
- This kernel is **not** for the box and was not run anywhere.

### Limits

- Full LineageOS: AOSP asks for 64 GB RAM. This server has 7.7 GiB plus 32 GiB swap, so a full build will swap heavily and may fail. Expected 1 day or more per clean build (estimate, NOT TESTED). Options if it fails: build with `-j2`, rent a bigger server for full builds only, or foss.crave.io (needs a public tree).
- The server is shared with other services; builds run under `nice`.
