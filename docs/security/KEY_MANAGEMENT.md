# Key management

No keys exist yet. The design is ADR-006 (`docs/architecture/ADR-006-release-signing.md`). Release signing starts in Phase 7.

## Keys

- AVB key (vbmeta).
- OTA key (update payload and metadata).
- APEX/platform/shared/media/networkstack/releasekey for system APKs (`development/tools/make_key`).

## Where keys live

- Release keys are generated and stored **only on the maintainer's Android phone**, as passphrase-encrypted PKCS#8 files. The passphrase is never written to the repository or to any machine.
- Private keys are **never** placed on the build server or in CI (GitHub Actions secrets included). The build server sends only the digests to be signed; the phone returns signatures (ADR-006, hash-only signing).
- Backups: one encrypted copy on the build server (`chmod 600`, private folder) and one on offline media (USB stick or SD card). Both are useless without the passphrase. Losing all copies, or the passphrase, means existing boxes can no longer be updated without a reflash.

## What the repository holds

- Public keys only: the AVB public key and the OTA certificate are committed once generated and baked into the image.
- Private keys are never committed. `.gitignore` blocks `*.pk8`, `*.pem`, `*.key`, `*.p12`, `*.jks`, and `tests/build/run_static_checks.sh` scans tracked files for private-key headers and tokens.
- AOSP test keys (`build/make/target/product/security/`) are public. They are used only for development builds that are labelled as test builds and never published as releases.

## Rotation and revocation

AVB and OTA keys are rotated by shipping one update signed with the old key that carries the new public keys. A leaked key must be rotated immediately (RISKS.md R18). The detailed procedure is written together with the signing helpers (ADR-006, implementation steps).

## Repository access keys

Repository access keys (SSH) are separate from signing keys and never stored in the repository.
