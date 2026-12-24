#!/usr/bin/env bash
# Compile only. Embed a disposable public certificate; retain no private key.
set -euo pipefail
umask 077
ulimit -c 0
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel tree}")
out=$(realpath -m "${2:?new output directory}")
export ARCH=arm64 LLVM=1 LLVM_IAS=1 KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_USER=nexus KBUILD_BUILD_HOST=x88-test
export KBUILD_BUILD_TIMESTAMP='Thu Dec 24 00:00:00 UTC 2026'
unset KCONFIG_CONFIG
bash "$root/scripts/build/configure-x88.sh" "$kernel" "$out"
# Discard the test private key immediately. Never auto-create certs/signing_key.pem.
openssl req -x509 -newkey rsa:3072 -sha256 -days 2 -nodes -subj /CN=NEXUS-compile-only \
  -keyout /dev/null -out "$out/test-cert.pem" 2> "$out/cert.log"
"$kernel/scripts/config" --file "$out/.config" --set-str MODULE_SIG_KEY test-cert.pem
make -C "$kernel" O="$out" olddefconfig
check() {
  grep -Fx 'CONFIG_MODULE_SIG_KEY="test-cert.pem"' "$out/.config"
  [[ ! -e $out/certs/signing_key.pem ]]
  python3 -I -B "$root/scripts/build/check-x88-config.py" "$out/.config" \
    "$root/kernel/configs/"{nexus_x88pro,g52,x88-hardening}.config
}
check
nice -n 18 make -C "$kernel" O="$out" LOCALVERSION=-x88-test -j2 CC='ccache clang' Image modules
check
grep -Fx '6.1.172-nexus-x88-test' "$out/include/config/kernel.release"
openssl x509 -in "$out/test-cert.pem" -outform DER | cmp - "$out/certs/signing_key.x509"
grep -aFl g29p1-12eac0 "$out/vmlinux"
sha256sum "$out/.config" "$out/arch/arm64/boot/Image"
echo X88_TEST_COMPILE_DONE
