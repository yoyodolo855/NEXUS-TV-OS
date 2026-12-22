#!/bin/sh
# NEXUS TV OS: generate release signing keys on the signing device (ADR-006).
#
# Runs on the signing device only (the maintainer's phone). Never run it on
# the build server or in CI.
#
# Creates in $NEXUS_KEY_DIR (default: $HOME/.nexus-keys, mode 700):
#   avb.key.pem       AVB private key, RSA-4096, PKCS#8 encrypted (AES-256-CBC, scrypt)
#   avb.pub.pem       AVB public key (goes into the repository / build)
#   ota.key.pem       OTA private key, RSA-4096, PKCS#8 encrypted
#   ota.x509.pem      OTA certificate (goes into the image as the update key)
#   FINGERPRINTS.txt  SHA-256 of the public halves
#
# Private keys are never written to disk unencrypted: openssl genpkey output
# is piped straight into the PKCS#8 encryption step.
#
# Test-only: NEXUS_KEY_PASSPHRASE may hold the passphrase (used by
# tests/signing). For real keys, leave it unset and type the passphrase.
set -eu
umask 077

DIR=${NEXUS_KEY_DIR:-$HOME/.nexus-keys}
BITS=4096
# scrypt work factor: N=2^18, r=8 (256 MiB of memory per attempt).
SCRYPT_N=${NEXUS_SCRYPT_N:-262144}

command -v openssl >/dev/null || { echo "openssl is required" >&2; exit 1; }
mkdir -p "$DIR"; chmod 700 "$DIR"
for f in avb.key.pem ota.key.pem; do
  if [ -e "$DIR/$f" ]; then
    echo "refusing to overwrite existing $DIR/$f" >&2; exit 1
  fi
done

if [ -n "${NEXUS_KEY_PASSPHRASE:-}" ]; then
  PW=$NEXUS_KEY_PASSPHRASE
else
  printf 'New passphrase (at least 16 characters): ' >&2
  stty -echo; IFS= read -r PW; stty echo; echo >&2
  printf 'Repeat passphrase: ' >&2
  stty -echo; IFS= read -r PW2; stty echo; echo >&2
  [ "$PW" = "$PW2" ] || { echo "passphrases differ" >&2; exit 1; }
  unset PW2
fi
[ ${#PW} -ge 16 ] || { echo "passphrase too short (minimum 16 characters)" >&2; exit 1; }
export NEXUS_PW_INTERNAL="$PW"; unset PW

gen() { # $1 = output file
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:$BITS 2>/dev/null |
    openssl pkcs8 -topk8 -v2 aes-256-cbc -scrypt -scrypt_N "$SCRYPT_N" -scrypt_r 8 -scrypt_p 1 \
      -passout env:NEXUS_PW_INTERNAL -out "$1"
  chmod 600 "$1"
}

echo "generating AVB key (RSA-$BITS)..." >&2
gen "$DIR/avb.key.pem"
openssl pkey -in "$DIR/avb.key.pem" -passin env:NEXUS_PW_INTERNAL -pubout -out "$DIR/avb.pub.pem"

echo "generating OTA key (RSA-$BITS)..." >&2
gen "$DIR/ota.key.pem"
openssl req -new -x509 -sha256 -days 10950 -key "$DIR/ota.key.pem" -passin env:NEXUS_PW_INTERNAL \
  -subj "/O=NEXUS TV OS/CN=NEXUS TV OS release" -out "$DIR/ota.x509.pem"
openssl x509 -in "$DIR/ota.x509.pem" -pubkey -noout > "$DIR/ota.pub.pem"
unset NEXUS_PW_INTERNAL
chmod 644 "$DIR/avb.pub.pem" "$DIR/ota.pub.pem" "$DIR/ota.x509.pem"

{
  echo "created: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "avb.pub.pem  sha256 $(openssl pkey -pubin -in "$DIR/avb.pub.pem" -outform DER | sha256sum | cut -d' ' -f1)"
  echo "ota.x509.pem sha256 $(openssl x509 -in "$DIR/ota.x509.pem" -outform DER | sha256sum | cut -d' ' -f1)"
} > "$DIR/FINGERPRINTS.txt"
cat "$DIR/FINGERPRINTS.txt"
echo "done. Back up $DIR/*.key.pem (encrypted) to two places; see docs/security/KEY_MANAGEMENT.md" >&2
