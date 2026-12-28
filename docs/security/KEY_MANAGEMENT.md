# Key management

No keys exist yet. The design is ADR-006 (`docs/architecture/ADR-006-release-signing.md`). Release signing starts in Phase 7.

## Keys

- AVB key (vbmeta).
- OTA key (update payload and metadata).
- APEX/platform/shared/media/networkstack/releasekey for system APKs (`development/tools/make_key`).

## Where keys live

- Production keys must be generated inside an independent signing service with non-exportable keys and separate roles. The VM automates requests under [ADR-006](../architecture/ADR-006-release-signing.md). No production private key or reusable signing credential belongs on the VM, phone or CI.
- Require provider-supported secure replication or wrapped HSM backups with separate custodians. Restore in isolation and compare public fingerprints before relying on a key. Loss of the trust root can require physical recovery.

## What the repository holds

- Public keys only: the AVB public key and the OTA certificate are committed once generated and baked into the image.
- Private keys are never committed. `.gitignore` blocks `*.pk8`, `*.pem`, `*.key`, `*.p12`, `*.jks`, and `tests/build/run_static_checks.sh` scans tracked files for private-key headers and tokens.
- AOSP test keys (`build/make/target/product/security/`) are public. They are used only for development builds that are labelled as test builds and never published as releases.
- `tools/nexus-artifact-guard` may validate release inputs on the VM, but it never accepts, stores or derives private keys. Its presence cannot turn the shared VM into a production trust root.

## Rotation and revocation

On suspected compromise suspend releases, revoke access and review the independent audit log. Test recovery OTA certificate transitions, APK signing lineage and APEX key changes separately. AVB root replacement depends on bootloader support; an OTA alone may be insufficient. No rotation path has been proven on this box.

## Repository access keys

Repository access keys (SSH) are separate from signing keys and never stored in the repository.
