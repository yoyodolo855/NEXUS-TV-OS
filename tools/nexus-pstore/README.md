# nexus-pstore

Classify a pstore capture from an X88 Pro 20 diagnostic boot. One binary, no
dependencies, standard library only.

After a RAM-boot attempt the only evidence may be `/sys/fs/pstore/`, read after
the board returns to Android. Deciding what happened by eye is where this project
has gone wrong: a marker seen is not the same as a sequence completed, and an
empty file is not evidence of anything. This tool encodes the marker contract from
[BOOT_LOG_CAPTURE.md](../../docs/recovery/BOOT_LOG_CAPTURE.md) and prints one
verdict.

## Build and test

Needs Rust 1.75 or newer. No network and no crates are required.

```sh
cargo test --locked
cargo build --locked --release
```

`cargo fmt --check` and `cargo clippy --locked --all-targets -- -D warnings` pass
on 1.75.0; CI runs both.

## Build for ARM64 (Android or any aarch64 Linux)

The classifier is a static binary with no C dependency, so it runs on the phone
itself. Verified on the reference unit: aarch64, statically linked, no
interpreter, verdicts and exit codes identical to the host.

```sh
rustup target add aarch64-unknown-linux-musl
RUSTFLAGS="-C linker=rust-lld -C link-self-contained=yes" \
  cargo build --release --target aarch64-unknown-linux-musl
```

The result is `target/aarch64-unknown-linux-musl/release/nexus-pstore`, ELF
aarch64, static. Push it to `/data/local/tmp` and run it as any executable. No
Android SDK, NDK, Soong or platform checkout is involved — this is a plain
userspace binary, not a system service.

## Inside an Android platform build

`Android.bp` declares the module types Comprehensive Rust describes for platform
integration:

| Module | Purpose |
|---|---|
| `libnexus_pstore` (`rust_library`) | the classifier as a library, so a service can link it instead of spawning a process |
| `nexus_pstore` (`rust_binary`) | the command-line wrapper |

These are candidates for a platform checkout; this repository has no AOSP tree, so
they are not built today. A `rust_test` module is deliberately not declared,
because it would need a device and would look buildable without having been
proven.

For a *system service* (AIDL server, init.rc entry, SELinux policy) the platform
checkout is required; that is what `docs/android/PLATFORM_BRINGUP.md` gates on.

## Use

```sh
nexus-pstore --console console-ramoops-0 [--pmsg pmsg-ramoops-0] [--json]
```

| Verdict | Exit | Meaning |
|---|---|---|
| `DIAGNOSTIC_RAN` | 0 | the 6.1 diagnostic banner and the `NEXUS_DIAG: PID=1` line are both present |
| `STOCK_RAN` | 1 | a stock `Linux version 4.19.172` banner is present and no diagnostic marker is |
| `UNDETERMINED` | 3 | neither. An empty or truncated capture is not evidence of a failed boot |

A read error or bad arguments exit 2 and are not a verdict.

The detail lines report what an operator needs next: whether init reached idle,
whether the proof block completed, **which embedded tree the loader passed**
(`NEXUS_DIAG_TREE present=head|second|absent|unreadable`), whether a panic was
recorded, and whether the pmsg marker survived. A panic counts as expected only
when `NEXUS_DIAG_TRIGGERING_PANIC` was logged first, because the diagnostic init
panics by design after a bounded idle.

## What it does not do

- It does not prove the loader honoured any load address.
- It cannot tell an empty capture from a capture that was never written; both
  read as `UNDETERMINED`.
- `STOCK_RAN` requires a stock banner. No banner and no markers stays
  `UNDETERMINED` rather than guessing stock.

## Why Rust here

This is the first userspace component written in Rust rather than shell or
Python (decision D22). It parses untrusted text, decides an outcome that drives
an operator's next physical action, and must not panic on malformed input. The
crate has no dependencies, so it builds from a bare toolchain with no lockfile
drift.
