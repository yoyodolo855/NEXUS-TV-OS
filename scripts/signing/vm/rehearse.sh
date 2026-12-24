#!/usr/bin/env bash
# Ubuntu 24.04: one transient sandbox, one synthetic boot image, no persistent key.
set -euo pipefail
tool=${1:?path to pinned avbtool.py}
pin=e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b
encoded=$(base64 < "$tool")
[[ $(base64 -d <<< "$encoded" | sha256sum) == "$pin  -" ]] || { echo 'Unexpected avbtool' >&2; exit 1; }
{
  echo 'set -euo pipefail'
  echo 'cd /run/nexus-test; export TMPDIR=/run/nexus-test; umask 077'
  echo "base64 -d > avbtool.py <<'AVB_TOOL'"
  printf '%s\n' "$encoded"
  echo AVB_TOOL
  echo "echo '$pin  avbtool.py' | sha256sum -c -"
  cat <<'SANDBOX'
[[ $(id -u) != 0 ]]
[[ $(stat -f -c %T .) == tmpfs ]]
avb() { python3 -I -B avbtool.py "$@"; }
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out test.key 2> keygen.log
openssl pkey -in test.key -pubout -out public.pem
printf 'NEXUS disposable AVB test only\n' > boot.img
truncate -s 4096 boot.img
sha256sum boot.img public.pem
avb add_hash_footer --image boot.img --partition_name boot --partition_size 67108864 \
  --algorithm SHA256_RSA4096 --key test.key --rollback_index 1
rm test.key
avb verify_image --image boot.img --key public.pem
sha256sum boot.img
printf X | dd of=boot.img bs=1 count=1 conv=notrunc status=none
if avb verify_image --image boot.img --key public.pem >negative.log 2>&1; then
  echo 'Modified image accepted' >&2; exit 1
fi
grep -i 'digest.*does not match\|digest.*mismatch' negative.log
echo 'PASS: disposable VM AVB rehearsal; modified image rejected'
SANDBOX
} | sudo -n systemd-run --quiet --wait --collect --pipe \
  -p DynamicUser=yes -p PrivateNetwork=yes -p PrivateDevices=yes \
  -p ProtectSystem=strict -p ProtectHome=yes -p NoNewPrivileges=yes \
  -p ProtectKernelTunables=yes -p ProtectKernelModules=yes -p ProtectControlGroups=yes \
  -p RestrictSUIDSGID=yes -p RestrictNamespaces=yes -p RestrictAddressFamilies=AF_UNIX \
  -p CapabilityBoundingSet= -p LimitCORE=0 -p MemoryMax=512M -p MemorySwapMax=0 \
  -p RuntimeMaxSec=150 -p 'TemporaryFileSystem=/run/nexus-test:rw,nosuid,nodev,noexec,size=160M,mode=1777' \
  /bin/bash --noprofile --norc -s
