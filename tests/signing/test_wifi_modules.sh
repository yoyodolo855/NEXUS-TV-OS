#!/usr/bin/env bash
# Offline, disposable certificate. Never loads or changes the original modules.
set -euo pipefail
umask 077
ulimit -c 0
root=$(cd "$(dirname "$0")/../.." && pwd)
kernel=$(realpath "${1:?Hardkernel checkout}")
modules=$(realpath "${2:?directory of four unsigned rtw88 modules}")
bash "$root/scripts/build/check-kernel-tree.sh" "$kernel"
[[ $(stat -f -c %T /dev/shm) == tmpfs ]] || exit 1
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cc -O2 -Wall -Werror -Wno-deprecated-declarations "$kernel/scripts/sign-file.c" -o "$work/sign-file" -lcrypto
keydir=$(mktemp -d /dev/shm/nexus-test.XXXXXXXX)
trap 'rm -rf -- "$work" "$keydir"' EXIT
cd "$work"
openssl req -new -x509 -newkey rsa:3072 -nodes -days 1 -sha256 -subj /CN=NEXUS-disposable \
  -keyout "$keydir/test.key" -out test.crt 2>keygen.log
for m in rtw_core rtw_sdio rtw_8821c rtw_8821cs; do
  src=$modules/$m.ko
  signer=$(modinfo -F signer "$src")
  [[ -z $signer ]] || { echo "Already signed: $m" >&2; exit 1; }
  cp -- "$src" "$m.ko"
  ./sign-file sha256 "$keydir/test.key" test.crt "$m.ko"
  [[ $(modinfo -F signer "$m.ko") == NEXUS-disposable ]]
  perl "$kernel/scripts/extract-module-sig.pl" -0 "$m.ko" > unsigned
  cmp "$src" unsigned
  perl "$kernel/scripts/extract-module-sig.pl" -s "$m.ko" > signature.der
  verify=(openssl cms -verify -binary -inform DER -in signature.der -content unsigned
          -nointern -certfile test.crt -CAfile test.crt -purpose any -out /dev/null)
  "${verify[@]}"
  printf X >> unsigned
  if "${verify[@]}" 2>negative.log; then echo 'Altered content accepted' >&2; exit 1; fi
  grep -q 'CMS Verification failure' negative.log
  echo "$m: verified and rejected altered content"
done
echo 'PASS: disposable module signatures only; kernel loading untested'
