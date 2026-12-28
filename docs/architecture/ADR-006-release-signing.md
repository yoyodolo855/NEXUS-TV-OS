# ADR-006: Automated VM release signing

**Revised 2026-12-24 (D20).** The VM is the intended release-signing client without a phone. Only the synthetic AVB rehearsal is implemented. Production is blocked. [ADR-007](ADR-007-rust-artifact-guard.md) adds a planned Rust input-integrity guard; it does not provide key custody or authorization.

The shared builder has privileged administration paths, no usable TPM was found, and `main` lacked branch protection at review. A compromised administrator can replace local policy, read process memory or request signatures. A second Unix user, disk encryption and systemd isolation alone cannot protect release authority here.

## Production acceptance gates

1. Protect release refs and workflow changes with independent review. Require successful checks on the exact commit and matching independently rebuilt artifacts. Keep untrusted pull requests away from release credentials and runners.
2. An independent policy service must authenticate short-lived workload identity, issuer, audience, repository, protected ref and pinned workflow. Bind a single-use, expiring authorization to the exact commit, device, variant, artifact hashes, key roles and increasing rollback index. Reject replay, mismatched or stale inputs and unavailable policy. The builder cannot authorize its own output.
3. Use an isolated signing worker and non-exportable HSM or managed signing keys outside the shared host. The VM submits immutable artifacts. The worker recomputes hashes, validates partition layout and AVB flags, constructs the signing inputs with pinned tools and verifies each output against pinned public keys. No arbitrary digest endpoint. Test device-specific recovery OTA signatures, APK and APEX signing separately; this unit is non-A/B.
4. Record authorization, input and output digests, key versions and verification results in an independent append-only log. Rehearse revocation, recovery and key rotation before provisioning trust on a device. Publishing is a separate gate.

See [VM rehearsal](../../scripts/signing/README.md). No external provider, paid resource, production trust root or persistent signing daemon was provisioned.

## Historical phone proposal (superseded in full; do not execute)
- Deciders: NEXUS TV OS maintainers.
- Related: ADR-002 (update channel), `docs/security/KEY_MANAGEMENT.md`, RISKS.md R18.

## Context

Every NEXUS TV OS release has to be signed. The box installs an update only if it carries the project signature, and Verified Boot (AVB) checks the boot images against the project key. Whoever holds the private keys can push software onto every installed box. Protecting these keys is therefore the most important security task of the project.

Development uses two machines and no desktop PC:

| Machine | Role | Trust |
|---|---|---|
| Remote Linux build server | Builds kernel, Android and apps (ADR-005) | Internet-facing, always on, runs other services. **Treated as untrusted for keys** |
| Maintainer's Android phone (Linux userspace with a terminal) | Writes code, drives builds over SSH | Personal device, mostly offline from the build network, protected by screen lock and Android file-based encryption |

Cloud CI (GitHub Actions) is excluded for keys. GitHub secrets are usable by any workflow that a compromised account or a malicious pull request can trigger.

## Keys involved

| Key | Signs | Size of data that must be signed |
|---|---|---|
| AVB key | `vbmeta` (covers boot, vendor_boot, system, vendor, …) | One SHA-256 digest per image |
| OTA key | The update payload and its metadata | One digest per payload |
| Platform / shared / media / networkstack / releasekey | System APKs | APK signing block per APK |

The first two decide what the box will boot and install. The APK keys mostly matter for app isolation.

## Decision

**Detached signing: the private keys stay on the phone; the build server never receives them.**

1. **Key generation on the phone.** Keys are created with OpenSSL (RSA-4096 for AVB, RSA-2048/4096 for OTA and APK keys, as AOSP expects) inside the phone's private app storage. They are stored only as **passphrase-encrypted** PKCS#8 files (`openssl pkcs8 -topk8 -v2 aes-256-cbc`, scrypt or PBKDF2 with a high iteration count). The passphrase is never written down in the repository or on either machine.
2. **Hash-only signing.** The build server produces unsigned images and payloads, then sends only the **digests that need signatures** to the phone. The phone signs them and sends back signatures:
   - AVB: `avbtool` supports `--signing_helper` / `--signing_helper_with_files`. The helper receives the data to sign and returns the signature. On the build server the helper is a small script that forwards the data over SSH to the phone and waits for the signature.
   - OTA: `ota_from_target_files` supports `--payload_signer` and `--payload_signer_args`. That works the same way for update_engine payloads.
   - APKs: `apksigner` works on the APK file. The APK signing step can run through the same remote-signer helper, or locally against the APK. A disposable-key rehearsal on 2026-12-25 signed and verified the launcher APK and rejected a one-byte tampered copy (see `scripts/signing/README.md`).
   - The phone runs a **signing helper script** that shows what it is about to sign (image name, digest, build ID) and asks for the passphrase each time.
3. **Direction of connections.** The phone connects to the build server (the existing SSH link). The build server cannot log in to the phone. Signing requests are pulled by the phone, never pushed.
4. **Public keys in the repository.** The AVB public key and the OTA certificate are committed and baked into the image. That lets anyone verify a release.
5. **Backups of the keys.** An encrypted copy of the key files is kept on the build server (`chmod 600`, private folder). It is useless without the passphrase. A second encrypted copy goes to offline storage such as a USB stick or SD card. Losing all copies means no further updates can be installed on existing boxes without a reflash. Losing the passphrase has the same effect.
6. **Development builds** use the public AOSP test keys and are labelled as test builds. They are never published as releases.

## Why not the alternatives

| Option | Problem |
|---|---|
| Keys on the build server | One server compromise lets an attacker sign malicious updates for every box |
| Keys in GitHub Actions secrets | Exposed to every workflow run, every collaborator with write access, and any account compromise |
| Hardware security key (YubiKey PIV / OpenPGP) on the phone over USB/NFC | Strongest option (key cannot be copied). Adds hardware cost and setup. **Recommended upgrade later**; the same signing-helper design works with it, only the signing command changes |
| Android Keystore (TEE-backed key) | Key cannot be exported, so it cannot be backed up. Losing the phone would mean losing the ability to sign updates. Rejected for release keys |

## Security properties and limits

- A compromised build server can ask the phone to sign a malicious build. The phone-side helper therefore shows the build ID and digests and requires the passphrase per signing session. Releases are also built twice (reproducibility check) before signing once the build is stable. **That defence is only as good as the person checking.**
- A stolen phone gives an attacker the encrypted key files only. The passphrase protects them.
- Key rotation: AVB and OTA keys can be rotated by shipping one update signed with the old key that carries the new public keys. A leaked key must be rotated immediately (RISKS.md R18).

## Implementation steps

1. **Done 2026-12-22:** `scripts/signing/` helpers (see `scripts/signing/README.md`), tested end-to-end with throw-away keys by `tests/signing/test_detached_signing.sh`: **PASS** (key generation, AVB `add_hash_footer` + `verify_image`, OTA digest signature, refusal of a malformed request, refusal with a wrong passphrase).
2. Pending: generate the real keys on the phone, make both encrypted backups, commit the public halves.
3. Pending: sign the first test build end-to-end, verify it with `avbtool verify_image` and an OTA install on the box (the partition restore path was tested on `misc` 2026-12-22).
