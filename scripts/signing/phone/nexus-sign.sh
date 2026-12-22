#!/bin/sh
# NEXUS TV OS: sign pending requests from the build server (ADR-006).
#
# Runs on the signing device (the maintainer's phone). The build server
# never connects to this device: this script connects to the build server,
# pulls the pending requests, checks them, signs them locally and uploads
# only the signatures.
#
# Usage: nexus-sign.sh <ssh-host> [remote-queue-dir]
#   <ssh-host>  SSH host or alias of the build server ("local" = this machine, for tests)
#   queue dir   default: .nexus-sign-queue (relative to the remote home)
#
# Request types (written by scripts/signing/server/*):
#   avb  avbtool --signing_helper_with_files: a PKCS#1 v1.5 padded digest,
#        signed with raw RSA. The script checks the padding byte by byte, so
#        it can only ever sign a well-formed digest, never arbitrary data.
#   ota  ota_from_target_files --payload_signer: a 32-byte SHA-256 digest,
#        signed as PKCS#1 v1.5 with SHA-256 DigestInfo.
#
# Test-only: NEXUS_KEY_PASSPHRASE and NEXUS_SIGN_YES=1 make it non-interactive.
set -eu
umask 077

HOST=${1:?usage: nexus-sign.sh <ssh-host> [remote-queue-dir]}
Q=${2:-.nexus-sign-queue}
DIR=${NEXUS_KEY_DIR:-$HOME/.nexus-keys}
LOG=$DIR/signing.log
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT INT TERM

remote() {
  if [ "$HOST" = local ]; then (cd && sh -c "$1"); else ssh -o BatchMode=yes "$HOST" "$1"; fi
}
hex() { hexdump -v -e '/1 "%02x"' "$1"; }
rep() { i=0; s=; while [ $i -lt "$2" ]; do s=$s$1; i=$((i + 1)); done; printf %s "$s"; }

DI_SHA256=3031300d060960864801650304020105000420
DI_SHA512=3051300d060960864801650304020305000440

# Expected padding for an avbtool algorithm name: prints "<bytes> <hex prefix>".
avb_layout() {
  case $1 in
    SHA256_RSA2048) n=256 di=$DI_SHA256 h=32 ;;
    SHA256_RSA4096) n=512 di=$DI_SHA256 h=32 ;;
    SHA256_RSA8192) n=1024 di=$DI_SHA256 h=32 ;;
    SHA512_RSA2048) n=256 di=$DI_SHA512 h=64 ;;
    SHA512_RSA4096) n=512 di=$DI_SHA512 h=64 ;;
    SHA512_RSA8192) n=1024 di=$DI_SHA512 h=64 ;;
    *) return 1 ;;
  esac
  ff=$((n - 3 - ${#di} / 2 - h))
  printf '%s 0001%s00%s' "$n" "$(rep ff $ff)" "$di"
}

meta() { sed -n "s/^$2=//p" "$1" | head -n 1; }

ids=$(remote "ls -1 '$Q' 2>/dev/null | sed -n 's/\\.req\$//p'" || true)
[ -n "$ids" ] || { echo "no pending signing requests"; exit 0; }

PW=${NEXUS_KEY_PASSPHRASE:-}
if [ -z "$PW" ]; then
  printf 'Signing key passphrase: ' >&2
  stty -echo; IFS= read -r PW; stty echo; echo >&2
fi
export NEXUS_PW_INTERNAL="$PW"; unset PW

rc=0
for id in $ids; do
  case $id in *[!A-Za-z0-9._-]*) echo "skip: bad request id"; rc=1; continue ;; esac
  remote "cat '$Q/$id.req'" > "$W/req"
  remote "cat '$Q/$id.meta'" > "$W/meta"
  type=$(meta "$W/meta" type); alg=$(meta "$W/meta" algorithm)
  size=$(wc -c < "$W/req" | tr -d ' '); h=$(hex "$W/req")
  echo "----"; echo "request : $id"
  echo "type    : $type ${alg:+($alg)}"
  echo "build   : $(meta "$W/meta" build)"
  echo "what    : $(meta "$W/meta" what)"
  case $type in
    avb)
      lay=$(avb_layout "$alg") || { echo "REFUSED: unknown AVB algorithm"; rc=1; continue; }
      n=${lay%% *}; prefix=${lay#* }
      key=$DIR/avb.key.pem; pub=$DIR/avb.pub.pem
      if [ "$size" != "$n" ] || [ "${h#"$prefix"}" = "$h" ]; then
        echo "REFUSED: data is not a well-formed $alg digest"; rc=1; continue
      fi
      digest=${h#"$prefix"} ;;
    ota)
      key=$DIR/ota.key.pem; pub=$DIR/ota.pub.pem
      [ "$size" = 32 ] || { echo "REFUSED: OTA request must be a 32-byte SHA-256 digest"; rc=1; continue; }
      digest=$h ;;
    *) echo "REFUSED: unknown request type"; rc=1; continue ;;
  esac
  echo "digest  : $digest"
  if [ "${NEXUS_SIGN_YES:-}" != 1 ]; then
    printf 'Sign this request? [y/N] ' >&2; read -r ans < /dev/tty
    [ "$ans" = y ] || [ "$ans" = Y ] || { echo "skipped"; continue; }
  fi
  if [ "$type" = avb ]; then
    # Raw RSA over the already padded digest, exactly as avbtool does itself
    # (openssl pkeyutl refuses raw input that is longer than a hash).
    openssl rsautl -sign -raw -inkey "$key" -passin env:NEXUS_PW_INTERNAL \
      -in "$W/req" -out "$W/sig" 2>"$W/err" ||
      { echo "FAILED: signing error (wrong passphrase?)"; rc=1; continue; }
    # Check: raw-verifying the signature must give back the request bytes.
    openssl pkeyutl -verifyrecover -pubin -inkey "$pub" -pkeyopt rsa_padding_mode:none \
      -in "$W/sig" -out "$W/chk" 2>/dev/null && cmp -s "$W/chk" "$W/req" ||
      { echo "FAILED: self-check"; rc=1; continue; }
  else
    openssl pkeyutl -sign -inkey "$key" -passin env:NEXUS_PW_INTERNAL \
      -pkeyopt digest:sha256 -in "$W/req" -out "$W/sig" 2>"$W/err" ||
      { echo "FAILED: signing error (wrong passphrase?)"; rc=1; continue; }
    openssl pkeyutl -verify -pubin -inkey "$pub" -pkeyopt digest:sha256 \
      -in "$W/req" -sigfile "$W/sig" >/dev/null 2>&1 || { echo "FAILED: self-check"; rc=1; continue; }
  fi
  remote "cat > '$Q/$id.sig.tmp' && mv '$Q/$id.sig.tmp' '$Q/$id.sig'" < "$W/sig"
  printf '%s %s %s %s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$id" "$type" "$digest" \
    "$(meta "$W/meta" build)" >> "$LOG"
  echo "signed"
done
unset NEXUS_PW_INTERNAL
exit $rc
