# dt-compare

Compare two flattened device trees and report what actually changed.

This exists because a 6.1 kernel does not boot on a board whose stock kernel is
4.19, and the device tree is one of the few inputs that changed between those
boots. Doing that comparison with `dtc -I dtb -O dts` and a text diff is slow and
misleading: `dtc` sorts properties, and a property whose value gained or lost a
cell prints as one more or one fewer number in a list, which is exactly the
change a text diff makes hardest to see. This reads the blobs.

## Usage

```sh
dt-compare A.dtb B.dtb                       # full report
dt-compare A.dtb B.dtb --only-power          # power, clock, pinctrl, regulator...
dt-compare A.dtb B.dtb --relevant dmc,opp    # one question, one list
```

`--only-power` filters to the names this project keeps finding behind a board
that loses power: `regulator`, `supply`, `voltage`, `clock`, `pinctrl`, `power`,
`reset`, `io-domain`, `suspend`, `opp`, `dmc`, `vccio`, `pmuio`, `always-on`,
`boot-on`. `--relevant` takes any list instead. A difference is kept when either
the node path or the property name contains a keyword, so a `reg` change inside
`/soc/clock-controller@fdd20000` survives the filter while the same property under
`/chosen` does not. The two flags are mutually exclusive.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | No differences |
| 1 | Differences found |
| 2 | Usage error, unreadable file, or a blob that does not parse |

A blob that fails to parse never returns 0. If a script reads "no differences"
from a truncated file, the file was never actually compared.

A filtered run's status follows what it reported: if every difference was
filtered out, that is a 0, and the `filter:` line says how many entries were
dropped. The status answers "did anything I asked about change".

## Worked example

```sh
dt-compare stock-4.19.dtb nexus-6.1.dtb --only-power
```

```
A: stock-4.19.dtb (509 nodes, 2210 properties)
B: nexus-6.1.dtb (508 nodes, 2198 properties)
filter: 15 keywords, 1 differing entries not matching
nodes only in A (removed): 1
  /soc/pinctrl/flash
properties differing: 2
  /soc/i2c@fe5c0000/pmic@20/regulators/DCDC_REG4: regulator-always-on
    A: (absent)
    B: (empty)
    note: property is present on one side only
  /soc/mmc@fe2b0000: vmmc-supply
    A: 00 00 00 81 (129)
    B: 00 00 00 8f (143)
summary: nodes compared 508, added 0 (only in B), removed 1 (only in A); properties compared 2104, differing 2
```

Read that as: the 6.1 tree dropped a pinctrl group, added `regulator-always-on`
to a buck that had none, and pointed the MMC controller's supply at a different
regulator phandle. The first is a node, the second is a property that appeared,
the third is a value that changed — three shapes that `dtc` output presents very
differently, and all three look the same here.

Values are printed as text when they read as text (`"okay"`, `"a" "b"` for a
string list) and as hex otherwise, with the big-endian number beside 4- and
8-byte values because that is how `regulator-min-microvolt`, `clock-frequency`
and phandles are stored. Values of eight bytes or less that happen to be
printable are printed both ways — a four-byte cell can be printable, and showing
only the text would hide which cell changed. Longer printable values stay as text
alone, since a hex dump of a 120-byte command line buries it. `(empty)` is a
zero-length property, `(absent)` is a missing one.

The summary is the last line, always, including when nothing differs. A filtered
report also prints how many differences it dropped: a small filtered diff must
not be mistaken for a small diff.

## Build and test

Needs Rust 1.75+, no crates, no network.

```sh
cargo test --locked
cargo build --locked --release
cargo fmt --check
cargo clippy --locked --all-targets --all-features -- -D warnings
```

The tests build their own blobs rather than reading a captured DTB, so every case
states the tree it means in code: identical trees, an added node, a removed node,
a changed value, a changed value length, a property present on one side only, the
power filter, argument parsing, and a set of malformed blobs (short, foreign
magic, lying totalsize, unknown token, unterminated name, stray `FDT_END_NODE`,
property outside a node, bad property name offset, unterminated reservation
block). Each malformed case asserts the specific `ParseError`, not just "an error
happened".

## Static aarch64 build

```sh
rustup target add aarch64-unknown-linux-musl
RUSTFLAGS="-C linker=rust-lld -C link-self-contained=yes" \
  cargo build --release --target aarch64-unknown-linux-musl
```

Not needed for this tool's normal use: it runs on a build host, against DTB
copies pulled from the unit, so it never has to be on the device.

## What it does and does not do

- Nodes are matched by absolute path. A node that moved is reported as one
  removal and one addition, because its `phandle` references now resolve
  somewhere else; pretending it is the same node would hide that.
- Property values are compared as bytes. Two properties that mean the same thing
  under different `#address-cells`/`#size-cells` compare as different, and that is
  correct for this purpose: the kernel reads the bytes.
- The memory reservation block is parsed and bounds-checked (a blob whose block
  is unterminated is rejected), but reservations are not part of the diff. This
  reports nodes and properties, and nothing else claims to be a difference.
- It reads two files. It never writes, mounts or opens a device node.

## Language policy

Rust, per decision D22: new userspace components are Rust. No crates from
crates.io, because the build environment is offline. The parser handles untrusted
input and feeds a decision about a machine that may be about to fail to boot, so
it returns a positioned `ParseError` instead of panicking.
