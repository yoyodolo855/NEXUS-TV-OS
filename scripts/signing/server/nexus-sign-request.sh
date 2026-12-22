#!/bin/sh
# NEXUS TV OS: build-server side of detached signing (ADR-006).
#
# The build server holds only public keys. When a build step needs a
# signature, this script puts the data to be signed into a queue folder and
# waits until the signing device (scripts/signing/phone/nexus-sign.sh) has
# uploaded the signature.
#
# It is installed under two names and picks its mode from the name:
#
#   nexus-avb-signing-helper ALGORITHM KEY_PATH FILE
#     avbtool --signing_helper_with_files interface. FILE holds the padded
#     digest; the signature is written back into FILE (same inode, as
#     avbtool reads it from its open handle). Pass the AVB *public* key as
#     --key to avbtool.
#
#   nexus-payload-signer -in IN -out OUT
#     ota_from_target_files --payload_signer interface. IN holds a 32-byte
#     SHA-256 digest; the signature goes to OUT. Use together with
#     --payload_signer_maximum_signature_size 512 (RSA-4096).
#
# Environment:
#   NEXUS_SIGN_QUEUE    queue folder (default: $HOME/.nexus-sign-queue)
#   NEXUS_SIGN_TIMEOUT  seconds to wait for a signature (default: 3600)
#   NEXUS_BUILD_ID      build label shown on the signing device
set -eu
umask 077
Q=${NEXUS_SIGN_QUEUE:-$HOME/.nexus-sign-queue}
T=${NEXUS_SIGN_TIMEOUT:-3600}
mkdir -p "$Q"; chmod 700 "$Q"

mode=$(basename "$0")
case $mode in
  *avb*)
    [ $# -eq 3 ] || { echo "usage: $mode ALGORITHM KEY_PATH FILE" >&2; exit 2; }
    type=avb alg=$1 in=$3 out=$3 ;;
  *payload*)
    in='' out=''
    while [ $# -gt 0 ]; do
      case $1 in -in) in=$2; shift 2 ;; -out) out=$2; shift 2 ;; *) shift ;; esac
    done
    [ -n "$in" ] && [ -n "$out" ] || { echo "usage: $mode -in IN -out OUT" >&2; exit 2; }
    type=ota alg=SHA256_RSA4096 ;;
  *) echo "install this script as nexus-avb-signing-helper or nexus-payload-signer" >&2; exit 2 ;;
esac

id=$(date -u +%Y%m%dT%H%M%SZ)-$type-$$
cp "$in" "$Q/$id.req.tmp"
{
  echo "type=$type"
  echo "algorithm=$alg"
  echo "build=${NEXUS_BUILD_ID:-unlabelled}"
  echo "what=$(basename "$PWD") pid $$"
  echo "sha256=$(sha256sum "$in" | cut -d' ' -f1)"
} > "$Q/$id.meta"
mv "$Q/$id.req.tmp" "$Q/$id.req"
echo "signing request $id queued in $Q; waiting up to ${T}s for the signing device" >&2

waited=0
while [ ! -f "$Q/$id.sig" ]; do
  [ "$waited" -lt "$T" ] || { echo "timeout waiting for signature $id" >&2; rm -f "$Q/$id".*; exit 1; }
  sleep 2; waited=$((waited + 2))
done
cat "$Q/$id.sig" > "$out"
rm -f "$Q/$id.req" "$Q/$id.meta" "$Q/$id.sig"
echo "signature $id received" >&2
