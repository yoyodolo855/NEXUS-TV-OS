#!/bin/sh
# End-to-end test of detached signing (ADR-006) with throw-away keys.
#
# Simulates both sides on one machine in a temporary HOME:
#   1. nexus-keygen.sh creates encrypted test keys.
#   2. avbtool add_hash_footer signs a test image through
#      nexus-avb-signing-helper (build-server side, public key only);
#      nexus-sign.sh (signing-device side) answers the request.
#   3. avbtool verify_image checks the result against the public key.
#   4. The same for an OTA payload digest (nexus-payload-signer).
#   5. Negative tests: malformed AVB request, wrong passphrase.
#
# Needs: sh, openssl, python3, sha256sum, hexdump. avbtool is fetched at a
# pinned commit and checked by SHA-256 (or set AVBTOOL=/path/to/avbtool.py).
set -eu
R=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); trap 'kill $bg 2>/dev/null || true; rm -rf "$T"' EXIT INT TERM
bg=
fail() { echo "FAIL: $*"; exit 1; }

AVB_COMMIT=761178607206f4cb2af79ed9eec52d8cbd814adb
AVB_SHA256=e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b
if [ -z "${AVBTOOL:-}" ]; then
  AVBTOOL=${XDG_CACHE_HOME:-$HOME/.cache}/nexus/avbtool-$AVB_COMMIT.py
  if [ ! -f "$AVBTOOL" ]; then
    mkdir -p "$(dirname "$AVBTOOL")"
    wget -q -O- "https://android.googlesource.com/platform/external/avb/+/$AVB_COMMIT/avbtool.py?format=TEXT" |
      base64 -d > "$AVBTOOL.tmp" || fail "cannot download avbtool"
    mv "$AVBTOOL.tmp" "$AVBTOOL"
  fi
fi
echo "$AVB_SHA256  $AVBTOOL" | sha256sum -c - >/dev/null || fail "avbtool checksum mismatch"

export HOME=$T/home NEXUS_KEY_DIR=$T/home/.nexus-keys NEXUS_SIGN_QUEUE=$T/home/.nexus-sign-queue
export NEXUS_KEY_PASSPHRASE='test-only-passphrase-0123' NEXUS_SIGN_YES=1 NEXUS_SIGN_TIMEOUT=120
export NEXUS_SCRYPT_N=16384 NEXUS_BUILD_ID=test-build-1
mkdir -p "$HOME" "$T/bin"
cp "$R/scripts/signing/server/nexus-sign-request.sh" "$T/bin/nexus-avb-signing-helper"
cp "$R/scripts/signing/server/nexus-sign-request.sh" "$T/bin/nexus-payload-signer"
chmod +x "$T/bin/"*
SIGN() { sh "$R/scripts/signing/phone/nexus-sign.sh" local .nexus-sign-queue; }

# Runs the signing device side once a request is queued.
answer() {
  i=0; while ! ls "$NEXUS_SIGN_QUEUE"/*.req >/dev/null 2>&1; do
    i=$((i + 1)); [ $i -lt 300 ] || return 1; sleep 0.2; done
  SIGN
}

echo "== key generation"
sh "$R/scripts/signing/phone/nexus-keygen.sh" > "$T/fp.txt"
for f in avb.key.pem avb.pub.pem ota.key.pem ota.x509.pem; do [ -s "$NEXUS_KEY_DIR/$f" ] || fail "missing $f"; done
grep -q "BEGIN ENCRYPTED PRIVATE KEY" "$NEXUS_KEY_DIR/avb.key.pem" || fail "AVB key not encrypted"
grep -q "BEGIN ENCRYPTED PRIVATE KEY" "$NEXUS_KEY_DIR/ota.key.pem" || fail "OTA key not encrypted"
[ "$(stat -c %a "$NEXUS_KEY_DIR/avb.key.pem")" = 600 ] || fail "key file mode"
openssl pkey -in "$NEXUS_KEY_DIR/avb.key.pem" -passin pass:wrong-passphrase-xxxx -noout 2>/dev/null &&
  fail "key opens with a wrong passphrase"
echo "keys: PASS"

echo "== AVB: sign a test boot image through the helper"
head -c 1048576 /dev/urandom > "$T/boot.img"
answer > "$T/sign-avb.log" 2>&1 &
bg=$!
python3 "$AVBTOOL" add_hash_footer --image "$T/boot.img" --partition_name boot \
  --partition_size 4194304 --algorithm SHA256_RSA4096 --key "$NEXUS_KEY_DIR/avb.pub.pem" \
  --signing_helper_with_files "$T/bin/nexus-avb-signing-helper" --rollback_index 1 2> "$T/avb.err" ||
  { cat "$T/avb.err" "$T/sign-avb.log"; fail "add_hash_footer"; }
wait $bg || { cat "$T/sign-avb.log"; fail "signing device side (AVB)"; }
python3 "$AVBTOOL" verify_image --image "$T/boot.img" --key "$NEXUS_KEY_DIR/avb.pub.pem" > "$T/verify.txt" 2>&1 ||
  { cat "$T/verify.txt"; fail "verify_image"; }
grep -q "Verifying image" "$T/verify.txt" || fail "verify output"
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 2>/dev/null | openssl pkey -pubout > "$T/other.pub.pem"
python3 "$AVBTOOL" verify_image --image "$T/boot.img" --key "$T/other.pub.pem" >/dev/null 2>&1 &&
  fail "image verified with an unrelated key"
echo "avb: PASS"

echo "== OTA: sign a payload digest through the helper"
head -c 4096 /dev/urandom | openssl dgst -sha256 -binary > "$T/payload.hash"
answer > "$T/sign-ota.log" 2>&1 &
bg=$!
"$T/bin/nexus-payload-signer" -in "$T/payload.hash" -out "$T/payload.sig" 2> "$T/ota.err" ||
  { cat "$T/ota.err"; fail "payload signer"; }
wait $bg || { cat "$T/sign-ota.log"; fail "signing device side (OTA)"; }
[ "$(wc -c < "$T/payload.sig" | tr -d ' ')" = 512 ] || fail "OTA signature size"
openssl pkeyutl -verify -pubin -inkey "$NEXUS_KEY_DIR/ota.pub.pem" -pkeyopt digest:sha256 \
  -in "$T/payload.hash" -sigfile "$T/payload.sig" >/dev/null || fail "OTA signature does not verify"
echo "ota: PASS"

echo "== negative: malformed AVB request is refused"
mkdir -p "$NEXUS_SIGN_QUEUE"
head -c 512 /dev/urandom > "$NEXUS_SIGN_QUEUE/bad1.req"
printf 'type=avb\nalgorithm=SHA256_RSA4096\nbuild=x\nwhat=x\n' > "$NEXUS_SIGN_QUEUE/bad1.meta"
SIGN > "$T/neg1.log" 2>&1 && fail "malformed request was accepted"
grep -q REFUSED "$T/neg1.log" || fail "no REFUSED message"
[ ! -f "$NEXUS_SIGN_QUEUE/bad1.sig" ] || fail "signature written for malformed request"
rm -f "$NEXUS_SIGN_QUEUE"/bad1.*
echo "malformed: PASS"

echo "== negative: wrong passphrase"
head -c 32 /dev/urandom > "$NEXUS_SIGN_QUEUE/bad2.req"
printf 'type=ota\nalgorithm=SHA256_RSA4096\nbuild=x\nwhat=x\n' > "$NEXUS_SIGN_QUEUE/bad2.meta"
( export NEXUS_KEY_PASSPHRASE=wrong-passphrase-xxxx; SIGN ) > "$T/neg2.log" 2>&1 && fail "wrong passphrase accepted"
[ ! -f "$NEXUS_SIGN_QUEUE/bad2.sig" ] || fail "signature written with wrong passphrase"
echo "passphrase: PASS"

grep -q test-build-1 "$NEXUS_KEY_DIR/signing.log" || fail "signing log"
echo "DETACHED SIGNING TEST: PASS"
