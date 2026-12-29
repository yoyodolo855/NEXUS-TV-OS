# Build host requirements

The TV box is the target. The developer workstation builds lightweight app components locally using its Ubuntu JDK ([launcher test](../../launcher/README.md)). The VM handles kernel and driver builds. The requirements below apply to a full Android platform build (ADR-005).

| Item | Minimum (official AOSP) | Recommended |
|---|---|---|
| CPU | 64-bit x86 | 16+ cores |
| RAM | 64 GB | 96-128 GB |
| Disk | 400 GB free (250 GB source + 150 GB build) | 1 TB NVMe SSD |
| OS | Ubuntu 18.04+ (64-bit) | Current Ubuntu LTS |

Source: https://source.android.com/docs/setup/start/requirements (checked 2026-12-18).

Detailed setup (`INSTALL_BUILD_ENVIRONMENT.md`, `BUILD_DEPENDENCIES.md`, `REPRODUCIBLE_BUILD.md`) will be written in Phase 3 once the target branch and kernel are decided.

## Offline preflight for one clean Android build

Run as the intended build user from the repository root. Point both arguments at **existing local directories** on the intended filesystems. Source defaults to the current directory; output defaults to source.

```sh
python3 -B scripts/build/android-preflight.py --source /build/src --output /build/out
```

The script reads Linux metadata and checks executable names on `PATH`. It creates no directories or probe files, runs no external commands and makes no network or device requests. Reports omit hostnames, account names, paths and filesystem identifiers.

- **Exit 0:** the measured minimums and sync command checks passed. **Exit 1:** a required check failed or could not be established. Exit 2 indicates invalid arguments.
- The project baseline is x86-64 Linux with Ubuntu 18.04+. Other distributions need separate review. Physical `MemTotal` and every visible cgroup v2 `memory.max` must allow 64 GB each. The script expects the standard `/sys/fs/cgroup` mount; missing evidence or unsupported v1 memory limits block a pass. Swap never counts. Logical CPU count and `MemAvailable` are snapshots for planning, with no pass threshold.
- GB means 1,000,000,000 bytes. Directories must permit read, write and traversal, with free inodes reported. The same filesystem (`st_dev`) needs 400 GB free once; separate filesystems need 250 GB for source and 150 GB for output. Review inode headroom, quotas, shared storage pools, hidden container limits, competing workloads and extra space for caches, target files and other branches separately.
- `git` and `repo` are required for the documented sync workflow. System `java`, `javac`, `clang`, `ninja` and `ccache` are informational only; branches may supply prebuilts. Presence checks establish neither versions nor a complete dependency set.

This screen cannot establish build readiness. The recorded server below falls short on RAM and disk. Follow the separate [platform bring-up gates](../android/PLATFORM_BRINGUP.md#3-before-allocating-a-full-build) for source access, product registration, packaging and compatibility. A kernel compile or a successful preflight gives no authorization to sync, build or boot.

Synthetic tests: `python3 -B tests/build/test_android_preflight.py`.

## Project build server (set up 2026-12-21)

2026-12-24 preflight: **BLOCKED**. Physical memory 8,319,787,008 bytes; shared free space about 365 GB. With an isolated Ubuntu `repo` launcher on PATH, only physical RAM and free disk failed. Verified the Ubuntu `repo` 2.36.1-1ubuntu0.1 package against the apt index (SHA-256 `c4df5a3a5c71c038496a9c31b112c81c1263957303e125cea0e2cc7d400bc9b8`) and extracted it locally. `repo version` reports launcher 2.36; no Android workspace initialized and no global package changes. The default PATH still lacks `repo`.

Builds run on a remote Ubuntu virtual machine, driven over SSH (ADR-005). Access details and keys stay outside the repository.

| Item | Value (re-measured 2026-12-29; the 2026-12-21 values are noted where they changed) |
|---|---|
| OS | Ubuntu 24.04.5 LTS, x86_64, KVM guest |
| CPU | 4 vCPU |
| RAM | **31.3 GiB physical** (`MemTotal: 32860496 kB`), about 29 GiB available idle. Was 7.7 GiB until the provider power cycle on 2026-12-29 |
| Swap | 32 GiB swap file, mode 0600, in `/etc/fstab` |
| Disk | **301 GB free** with the AOSP tree removed; 135 GB free while the 164 GB Android 17 tree is on disk. Was 312 GiB on 2026-12-21 and 365 GB at the 2026-12-24 preflight |
| Build user | Dedicated account; key-only SSH; passwordless sudo only for apt, mkswap, swapon, fallocate, tee |
| Toolchain | clang/lld 18.1.3, aarch64-linux-gnu-gcc 13.3.0, dtc, ccache (5 GiB), u-boot-tools, bison, flex, libssl-dev, libelf-dev, dwarves |

### Toolchain test (2026-12-21): PASS

- Source: `rockchip-linux/kernel` branch `develop-6.1`, commit `77168c8d5ab82399f65a80e9f807b50ba37cf483`.
- Config: `rockchip_linux_defconfig` (a Linux config, not the Android one; it only proves the toolchain).
- Command: `make ARCH=arm64 LLVM=1 CC="ccache clang" -j4 Image rockchip/rk3566-box-demo-v10.dtb modules`.
- Result: exit 0, `Image` 34.7 MB, demo DTB 162 KB, no errors. Wall time **33 min 43 s** cold cache; peak memory 1.8 GB.
- This kernel is **not** for the box and was not run anywhere.

### Limits

- Full LineageOS/AOSP: the official figure is 64 GB RAM and 16+ cores. This server has
  31.3 GiB and 4 cores, so it is below the floor on both counts. This is no longer an
  estimate: on 2026-12-29 `soong_build` reached 26 GB RSS and 14.8 GB of swap on the
  Android 17 tree and the run was stopped at 25.7% memory stall. Swap must not be
  relied on (see below), which makes it a hard fail rather than a slow path.
  Details and options are in ADR-009 and `docs/android/PLATFORM_BRINGUP.md`.
- The server is shared with other services; builds run under `nice`.

### Swap is present but must not be relied on (owner instruction, 2026-12-29)

The host has 32 GiB of swap, and using it makes the machine slower — the owner has
said so explicitly, and the counters agree that it has been used hard today
(`pswpout` 10,165,195 pages). **A workload that reaches into swap is therefore not
considered to fit**, even if it eventually completes.

This is a stricter standard than "it survived", and it changes one conclusion: the
`soong_build` run that peaked at 26 GB RSS was also holding 14.8 GB in swap, so its
real working set was around 40 GB on a 32 GiB machine. Under a no-swap rule that is
not a near miss, it is a hard fail.

**No global setting was changed.** `vm.swappiness` and the swap itself were left
alone, because lowering or removing them would push the failure onto the unrelated
workloads that share the host — making our position look better by making theirs
worse. The rule is applied to our own work instead: do not start something that
needs swap, and stop it if it starts to.

### A RAM upgrade does not apply from a guest reboot (measured 2026-12-28)

A larger instance was ordered for this host. A guest `systemctl reboot` was run
and the host came back after about four minutes with uptime reset, so the reboot
itself succeeded — but the kernel was still handed the old amount at boot:

```
Memory: 8042848K/8381440K available   (up 4 minutes, kvm)
MemTotal: 8124772 kB   SwapTotal: 33554428 kB
```

The hypervisor presented an 8 GB machine to the guest, so changing the instance
size needs a **power off and start at the provider**, not a reboot from inside
the guest. Until that is confirmed by `MemTotal`, this page must be read as
describing an 8 GB / 302 GB-free host.

**Updated 2026-12-29: the upgrade was applied at the provider.** The guest now
reports `MemTotal: 32860496 kB` (31.3 GiB) and `SwapTotal: 33554428 kB`, with
**4 CPUs** and **301 GB free**. The earlier note stands as the explanation of why
a guest reboot alone was not enough: the change needed a provider power cycle.

Even at 32 GB the Phase 5 gate stays open: `android-preflight.py` requires 64 GB
because that is AOSP's official figure. 32 GB with 32 GiB swap moves the question
from "cannot" to "below the official floor but plausibly workable with reduced
parallelism" — a judgement, not a pass, and it stays NOT TESTED until a build
either completes or fails. **Disk is the tighter constraint**: 301 GB free against
the 400 GB the preflight requires, and 4 cores against a 16+ recommendation. A
shallow sync keeps the source affordable; the output directory is what has to be
watched.
