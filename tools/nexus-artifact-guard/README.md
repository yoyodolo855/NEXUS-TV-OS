# NEXUS artifact guard

This small Rust command is a fail-closed pre-signing boundary. It validates a
manifest of release artifacts before a future VM signing workflow can submit
anything to AVB, OTA or APK signing.

```text
nexus-artifact-guard RELEASE_ROOT RELEASE_ROOT/manifest.tsv
```

Each non-comment line is tab-separated:

```text
boot.img<TAB>67108864<TAB>0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

The guard requires relative paths, regular files, exact decimal sizes and
lowercase or uppercase 64-digit SHA-256 values. It rejects duplicate entries,
symlink artifacts, paths outside the root, and filenames that look like private
signing material. Public certificate files such as `avb.pub.pem` remain usable.
It prints one JSON PASS result and returns zero only when all
records match. It never signs, publishes or modifies inputs. Supply the manifest
directly under the root (1 MiB maximum). Use a trusted parent and an immutable
staging tree throughout verification and consumption. Component checks reject
static symlinks but cannot prevent concurrent replacements or hard-link aliases.
Only listed files are checked. Filename filtering cannot identify renamed keys.

The implementation uses only the Rust standard library. There is no network,
JSON dependency or crypto crate to fetch in the signing boundary. The included
SHA-256 implementation is tested against the empty string and `abc` vectors.

This is an input-integrity guard. It does not replace `avbtool`, AVB verification,
an HSM, independent authorization, a reproducible build or the Android release
toolchain. To repeat the Linux VM checks from this directory:

```sh
cargo fmt --check
cargo test --frozen
cargo clippy --frozen --all-targets --all-features -- -D warnings
cargo build --release --frozen
python3 -I -B ../../tests/signing/test_artifact_guard.py target/release/nexus-artifact-guard
```
