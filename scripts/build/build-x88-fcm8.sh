#!/usr/bin/env bash
# Incremental compile experiment using a private copy of the reviewed test output.
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/../.." && pwd)
k=$(realpath "${1:?pinned kernel}")
prior=$(realpath "${2:?hardened test output}")
out=$(realpath -m "${3:?new output}")
refs=$(realpath "${4:?directory with base and conditional.xml}")
bash "$root/scripts/build/check-kernel-tree.sh" "$k"
[[ $out != "$prior"/* && ! -e $prior/certs/signing_key.pem && ! -L $prior/certs/signing_key.pem ]]
[[ -f $prior/test-cert.pem && ! -L $prior/test-cert.pem && ! -L $prior/.config ]]
openssl x509 -in "$prior/test-cert.pem" -outform PEM | cmp - "$prior/test-cert.pem"
echo "cc71e27d5bd1629da97c87b0fe0c16c2ad1dffb8385341821940396a18636690  $prior/.config" | sha256sum -c -
mkdir -- "$out"
cp -a --reflink=auto "$prior/." "$out/"
[[ -f $out/arch/arm64/boot/Image && ! -L $out/arch/arm64/boot/Image ]]
mv "$out/arch/arm64/boot/Image" "$out/previous-image"
export ARCH=arm64 LLVM=1 LLVM_IAS=1 KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_USER=nexus KBUILD_BUILD_HOST=x88-test
export KBUILD_BUILD_TIMESTAMP='Thu Dec 24 00:00:00 UTC 2026'
unset KCONFIG_CONFIG KBUILD_OUTPUT MAKEFLAGS
"$k/scripts/config" --file "$out/.config" -e MAGIC_SYSRQ --set-val MAGIC_SYSRQ_DEFAULT_ENABLE 0x0 -d MAGIC_SYSRQ_SERIAL
build() { nice -n 18 make -C "$k" O="$out" LOCALVERSION=-x88-test "$@"; }
build olddefconfig
check() {
  echo "e37f8e73ff5623904512fa7368340336befae6a7fd216c4889c03a0d5d415d2e  $out/.config" | sha256sum -c -
  python3 -I -B "$root/scripts/product/check_kernel_base.py" --base "$refs/base" --conditional "$refs/conditional.xml" "$out/.config"
  [[ ! -e $out/certs/signing_key.pem ]]
}
check
build -j2 CC='ccache clang' Image modules
check
[[ -s $out/arch/arm64/boot/Image ]]
if cmp -s "$out/previous-image" "$out/arch/arm64/boot/Image"; then
  echo 'Unchanged hardened Image; expected a new SysRq build' >&2
  exit 1
fi
grep -Fx '6.1.172-nexus-x88-test' "$out/include/config/kernel.release"
openssl x509 -in "$out/test-cert.pem" -outform DER | cmp - "$out/certs/signing_key.x509"
grep -aFl g29p1-12eac0 "$out/vmlinux"
llvm-nm --defined-only "$out/vmlinux" | grep -E ' [Tt] __handle_sysrq$'
sha256sum "$out/.config" "$out/arch/arm64/boot/Image"
echo FCM8_COMPILE_DONE
