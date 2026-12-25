# Automated VM signing rehearsal (ADR-006)

On Ubuntu 24.04 with systemd, Python 3, OpenSSL and administrative `sudo -n`, run from a reviewed checkout:

```sh
bash scripts/signing/vm/rehearse.sh /path/to/avbtool.py
```

Use AOSP external/avb commit `761178607206f4cb2af79ed9eec52d8cbd814adb` (same SHA-256 pin as the detached test). The script checks the tool before and inside a transient network-isolated service. It creates a disposable RSA-4096 key and synthetic boot fixture on tmpfs, removes the key, verifies AVB, then requires a digest failure after a one-byte edit. Expect `PASS: disposable VM AVB rehearsal; modified image rejected`. On failure inspect the first error and service restrictions; never substitute production inputs. Do not grant the builder `sudo systemd-run`.

No real release inputs are accepted. [Production gates](../../docs/architecture/ADR-006-release-signing.md) remain open.

## Historical phone test only (superseded; no release use)

Detached signing: private keys live only on the signing device (the maintainer's phone). The build server holds public keys and asks for signatures through a queue folder. The signing device connects to the build server, checks each request and sends back only the signature. Design: [ADR-006](../../docs/architecture/ADR-006-release-signing.md). Key handling: [KEY_MANAGEMENT](../../docs/security/KEY_MANAGEMENT.md).

| Script | Runs on | Purpose |
|---|---|---|
| `phone/nexus-keygen.sh` | Signing device | Creates AVB and OTA keys (RSA-4096). Private keys are encrypted at creation (PKCS#8, AES-256-CBC, scrypt) and never touch the disk in clear |
| `phone/nexus-sign.sh <ssh-host>` | Signing device | Pulls pending requests, shows build ID, type and digest, asks for confirmation, signs, uploads the signature. Keeps a local log `signing.log` |
| `server/nexus-sign-request.sh` | Build server | Install as `nexus-avb-signing-helper` (for `avbtool --signing_helper_with_files`) and as `nexus-payload-signer` (for `ota_from_target_files --payload_signer`). Queues the request and waits for the signature |

## Safety checks in `nexus-sign.sh`

- An AVB request must be exactly a PKCS#1 v1.5 padded SHA-256/SHA-512 digest for the named algorithm. Anything else is refused, so the key cannot be used to sign arbitrary data.
- An OTA request must be a 32-byte SHA-256 digest.
- Each signature is verified with the public key before it is uploaded.
- The passphrase is read without echo and passed to OpenSSL through the environment of the child process only, never on a command line.

## Use with the Android build tools

```sh
# Build server: AVB (public key only on this machine)
avbtool add_hash_footer --image boot.img --partition_name boot --partition_size <size> \
  --algorithm SHA256_RSA4096 --key avb.pub.pem \
  --signing_helper_with_files nexus-avb-signing-helper

# Build server: OTA payload
ota_from_target_files --payload_signer nexus-payload-signer \
  --payload_signer_maximum_signature_size 512 ...

# Signing device, while the build waits:
nexus-sign.sh <build-server>
```

## Test

`tests/signing/test_detached_signing.sh` runs both sides on one machine with throw-away keys: key generation, AVB sign + `avbtool verify_image`, OTA digest signature, a malformed request (must be refused) and a wrong passphrase (must fail). Result 2026-12-22: **PASS**.

Not yet covered: a full `ota_from_target_files` run (needs an Android build).

## APK signing rehearsal

APK signing was rehearsed offline on 2026-12-25 with a throw-away RSA-4096 key:
the Leanback launcher APK was built, signed with `apksigner` (v3 scheme,
`--min-sdk-version 30`), verified, and a one-byte edit inside the DEX was
rejected. Recorded result: sign exit 0, `verify` reports the disposable
certificate, tampered APK `TAMPER_REJECTED_OK`. This exercises the signing
path only; it provisions no release key and installs nothing on a device.
