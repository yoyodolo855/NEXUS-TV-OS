# Android 14 FCM 8: Linux 6.1 base config check

Use this offline host check on the **full resolved `.config`** for each kernel
build under review. A defconfig, merge fragment or the base file itself cannot
establish what Kconfig resolved. The checker cannot detect incomplete inputs.

## Source and pin

The [AOSP Android 14 r67 matrix build rules](https://android.googlesource.com/platform/hardware/interfaces/+/refs/tags/android-14.0.0_r67/compatibility_matrices/Android.bp)
include `kernel_config_u_6.1` in matrix 8. The [kernel configuration module](https://android.googlesource.com/kernel/configs/+/c8839fdd3da998d3373b91e9b64b9e25483f72e8/u/android-6.1/Android.bp)
names `android-base.config` and separate conditional XML. For android14-6.1,
the actual directory in `kernel/configs` is `u/android-6.1`.

Verified `android-14.0.0_r67` and its resolved commit
`c8839fdd3da998d3373b91e9b64b9e25483f72e8` yield identical decoded base bytes:
6,442 bytes, SHA-256 `2d8004e182a0ac0d1aff7bbafb46dfbd05e8d22e03fdecca7d3e2b5c1f50f5c8`.
There are 263 requirements: 248 built-ins, 14 disabled symbols and one quoted
Binder device list. No upstream file is bundled.

## Run

If needed, stage the reference once on a connected host outside the checkout
(Bash, GNU base64). Use an existing checkout's matching file offline instead
by setting `BASE` to its path.

```bash
set -o pipefail
BASE=$(mktemp)
curl -fsSL 'https://android.googlesource.com/kernel/configs/+/c8839fdd3da998d3373b91e9b64b9e25483f72e8/u/android-6.1/android-base.config?format=TEXT' | base64 --decode > "$BASE"
```

From the repository root, set `KERNEL_OUT` to the corresponding build output
directory. The checker and synthetic tests use only Python 3.9+ standard library.

```sh
python3 -B scripts/product/check_kernel_base.py --base "$BASE" "${KERNEL_OUT:?}/.config"
python3 -B -m unittest discover -s tests/product -p test_kernel_base.py
```

Exit **0** means all base values match; **1** means differences. Both print
JSON with input hashes, counts and sorted differences (`null` means missing).
Exit **2** indicates usage, read, digest or parsing errors, including duplicate
symbols. Keep the original decoded bytes; line ending changes invalidate the pin.

`# CONFIG_X is not set` and `CONFIG_X=n` mean disabled. As in
[libvintf's KernelInfo::matchKernelConfigs](https://android.googlesource.com/platform/system/libvintf/+/refs/tags/android-14.0.0_r67/KernelInfo.cpp),
absence satisfies only a disabled requirement. A module cannot satisfy `y`.
Quoted values must match exactly, including device order. Extra symbols are
allowed. Review dependencies and regenerate the resolved config after changes.

## ARM64 conditions and VM results (2026-12-24 UTC)

To include [conditional XML](https://android.googlesource.com/kernel/configs/+/c8839fdd3da998d3373b91e9b64b9e25483f72e8/u/android-6.1/android-base-conditional.xml),
use the same retrieval and decoding process with `android-base-conditional.xml`.
Pass the decoded file as `--conditional "$XML"`. Expected SHA-256:
`69c74f73b5d7021e03f6d825d1fbefc988b0cb26db7965c5caac03ba2b28122e`.
The pinned file consists of XML fragments, ten groups, boolean values only.
Every condition in a group must match. The checker requires ARM64 for this mode.

Six groups applied to each resolved config, adding 19 requirements to the 263.

| Linux 6.1.172 profile | Config SHA-256 | Matches |
|---|---|---:|
| G52 experiment | `0e44acd877e5aa07cb9d5d07e650cb206f93675df4abec83411fc9864c7e8b0c` | 282/282 |
| Hardened | `cc71e27d5bd1629da97c87b0fe0c16c2ad1dffb8385341821940396a18636690` | 281/282 |
| Hardened with restricted SysRq, configuration only | `e37f8e73ff5623904512fa7368340336befae6a7fd216c4889c03a0d5d415d2e` | 282/282 |

Only `CONFIG_MAGIC_SYSRQ=y` was missing. To reproduce the trial, use a **fresh**
output directory and copy the resolved hardened config. Leave the original and
isolated diagnostic profiles unchanged.

```bash
mkdir -- "$TRIAL"
cp "$KERNEL_OUT/.config" "$TRIAL/.config"
"$KERNEL/scripts/config" --file "$TRIAL/.config" -e MAGIC_SYSRQ --set-val MAGIC_SYSRQ_DEFAULT_ENABLE 0x0 -d MAGIC_SYSRQ_SERIAL
make -C "$KERNEL" O="$TRIAL" ARCH=arm64 LLVM=1 LLVM_IAS=1 olddefconfig
"$KERNEL/scripts/diffconfig" "$KERNEL_OUT/.config" "$TRIAL/.config"
python3 -B scripts/product/check_kernel_base.py --base "$BASE" --conditional "$XML" "$TRIAL/.config"
```

Only those three settings changed. Zero suppresses keyboard SysRq by default.
The pinned `drivers/tty/sysrq.c` still supports privileged `/proc/sysrq-trigger`
and a boot-time override. Review final command line, runtime sysctl, SELinux
access and recovery requirements before adopting this tradeoff. The trial has
not been compiled or booted. No release configuration changed.

This comparison skips recommendations, kernel release and patch level, ACK/GKI/KMI,
module availability and runtime behavior. It establishes neither the applicable
FCM level nor VINTF compatibility. Follow the [platform acceptance checks](PLATFORM_BRINGUP.md#4-kernel-and-vintf-acceptance-t20)
with the actual generated matrices, `checkvintf` and device tests.
