# nexus-diag

Print the facts that decide whether this unit can boot something, in one pass.

Every line this tool prints has cost this project real time to establish by hand —
the kernel release, the command line the loader actually passed, the DRAM map
**including its holes**, the SoC identity, thermal headroom, and whether a pstore
record is waiting. Gathering those across several tools and a chat window is how a
wrong conclusion gets drawn from a stale file.

```
kernel: 6.1.172-nexus-diagnostic
soc: rockchip,rk3566-box-demo-v10
model: Rockchip RK3566 BOX DEMO V10 ANDROID Board
soc_family: rockchip,rk3566
memory_regions: 3
memory_region_0: 0x200000-0x8400000 (130 MiB)
memory_region_1: 0x9400000-0xf6000000 (3692 MiB)
memory_region_2: 0x100000000-0x180000000 (2048 MiB)
memory_from_dt: 5870 MiB
memory_memtotal: 5519 MiB
memory_memtotal_minus_dt_mib: -351
console: console=ttyFIQ0,1500000n8
earlycon: earlycon=uart8250,mmio32,0xfe660000
panic: panic=5
reboot: reboot=panic_warm
rdinit: rdinit=/init
cmdline_tokens: 24
pstore_entries: 0
pstore_console: no
pstore_pmsg: no
pstore_note: empty is not evidence of a failed boot; it is the absence of a record
thermal_c: 45.1
proc_mounted: yes
sysfs_mounted: no
partitions: 19
```

## Why these fields, and not a generic `dmesg` dump

- **`memory_regions` and `memory_memtotal` together.** The unit has three DRAM
  banks with two holes between them. `MemTotal` alone has twice produced a wrong
  conclusion here — it read 7.9 GiB on one kernel and 7.7 GiB on another for the
  same physical map. Printing both, plus the difference, makes the comparison
  visible instead of inviting either number to be trusted alone.
- **`console` and `earlycon` separately.** Both come from the loader and both are
  merged into whatever the artifact declares, so seeing what actually arrived is
  the only way to know what was honoured.
- **`pstore_note` when the store is empty.** An empty pstore is the absence of a
  record, not proof that a boot failed. The tool says so out loud, because the
  opposite mistake has been made.

## Usage

```sh
nexus-diag                 # the running system
nexus-diag --root /mnt/box # a captured tree or a fixture
```

`--root` exists so the whole tool runs against fixtures on a build host, which is
how it is tested without a device. A missing root is a usage error (exit 2), never
an empty report — printing `unknown` for every field would look like a real run.

It reads files and formats them. It never writes, mounts, or opens a device node,
so it is safe as an unprivileged user on a live Android system.

## Build and test

Needs Rust 1.75+, no crates, no network.

```sh
cargo test --locked
cargo build --locked --release
```

`cargo fmt --check` and `cargo clippy --locked --all-targets -- -D warnings` pass
on 1.75.0; CI runs both. 15 tests cover every parser against captured text,
including the shapes that have misled this project: a one-cell device-tree `reg`
parse, a `MemTotal` that disagrees with the map, a `/proc/version` field taken one
place too far, and a missing tree that must degrade to `unknown` rather than fail.

## Static aarch64 build

```sh
rustup target add aarch64-unknown-linux-musl
RUSTFLAGS="-C linker=rust-lld -C link-self-contained=yes" \
  cargo build --release --target aarch64-unknown-linux-musl
```

No NDK, no C toolchain. Runs on the unit from `/data/local/tmp`.

## Language policy

Rust, per decision D22: new userspace components are Rust. This one parses
untrusted text and decides what an operator is told about a machine that may be
about to fail to boot, so a parser that panics on malformed input would be a
defect with consequences.
