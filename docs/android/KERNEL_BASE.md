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
| Hardened with restricted SysRq, linked | `e37f8e73ff5623904512fa7368340336befae6a7fd216c4889c03a0d5d415d2e` | 282/282 |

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
access and recovery requirements before adopting this tradeoff. No release
configuration changed. The stock Android 11 runtime reported `kernel.sysrq=0`
on 2026-12-24; this says nothing about how Android init will configure NEXUS.

> **Superseded note (2027-01-01).** The `cc71e27d…` hardened output below predates the
> five hardening settings added to `kernel/configs/x88-hardening.config`. A clean rebuild
> with all of them is recorded in `BUILD_HISTORY.md`: config
> `b3f2ad46…`, Image `2b2e3c61…`, with matching RTL8821CS modules passing the ABI check.
> Prefer that build for new work; the 2026-12-24 results remain as history.

## Incremental compile on the VM

Use only the trusted, stationary `cc71e27d…` hardened output and its original
disposable public certificate. The wrapper copies that output into a new
directory, pins both configs, and checks the resolved settings before and after
linkage. `REFS` contains the pinned decoded files named `base` and
`conditional.xml`. Use a fresh absolute path for `OUT` and the same pinned
kernel, host LLVM and ccache setup as the hardened build.

```bash
bash scripts/build/build-x88-fcm8.sh "$KERNEL" "$KERNEL_OUT" "$OUT" "$REFS"
bash scripts/build/build-wifi-rtw88.sh "$OUT" "$RTW_REPO" kernel/wifi/rtw88/Kbuild.nexus
```

On 2026-12-24 the VM linked `__handle_sysrq` and Bifrost g29p1-12eac0.
The 35,774,472-byte Image SHA-256 is
`b5ea6d9c2d3b8dbd72f9f5f0ada3dc2d8404b6e93642883c7b36f74f4d64fa89`.
Keep the original modules separate: both experiments use the same release
string. All four newly built RTL8821CS modules passed the offline ABI screen.
Separate copies passed the disposable signature and altered-content tests.
That disposable signer differs from the embedded certificate. These tests do
not establish module loading or production trust. No board boot occurred.

A second incremental build in another output directory matched `.config`,
`Module.symvers` and the embedded certificate. Its Image SHA-256 was
`f69fb766379b5ed530e6610e74a4347391f918b885c6981499ee456d6206c50c`.
Both Images are 35,774,472 bytes and differ in exactly 20 bytes starting at
offset 29,696,956: the GNU build ID (`e784b5be0e4835ac07c685bbcca0288b41b92c3e`
versus `93c8c3c5c2afbbddd5d0538107af51f8dcc2d2c0`). The two 438,393,712-byte
`vmlinux` files have SHA-256 values
`1998b1ddaa8c7e67c544b91c07488513f0cde1fd1c3e32b36673505c1074fcf1` and
`fcdcd27ccfb78d62dc30dfd39605eac13745b4747128032315b9a46c57654e3b`.

SHA-256 comparisons of section contents found differences only in `.notes`,
`.debug_str`, `.debug_info` and `.symtab`; every other section matched,
including the allocated code and data. `.debug_str` is 6,228,052 versus
6,228,055 bytes (+3, matching the output directory name length difference).
Each contains one `DW_AT_comp_dir` path string. Removing that token leaves the
same 293,309 other strings in identical order, but the token is at index
183,492 in one table and 27,784 in the other. `.debug_info` has equal size
(244,600,711 bytes) but 14,020,333 differing bytes; `.symtab` has equal size
and 3,297 differing local debug-symbol entries (`$d.*` and three
`__pi_$d.*`). A controlled Clang 18.1.3 /
LLD 18.1.3 test on the VM produced different `--build-id=sha1` values from
debug builds in different paths; `--strip-debug` or `-fdebug-prefix-map`
made those small test Build IDs match. That identifies the debug path as a
Build ID input in this toolchain, but a full-kernel prefix-map rebuild has
not been run. Keep both digests distinct, check the whole artifact when
verifying integrity, and resolve full-kernel reproducibility before release.

This comparison skips recommendations, kernel release and patch level, ACK/GKI/KMI,
module availability and runtime behavior. It establishes neither the applicable
FCM level nor VINTF compatibility. Follow the [platform acceptance checks](PLATFORM_BRINGUP.md#4-kernel-and-vintf-acceptance-t20)
with the actual generated matrices, `checkvintf` and device tests.
