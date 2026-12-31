# nexus-boot-verify

Check a built Android boot image against its own header before it is written to a
partition.

This exists because `scripts/build/repack-boot-image.py` copied
`recovery_dtbo_offset` from its base image instead of recomputing it.
`recovery_dtbo_offset` is an absolute file offset to the recovery DTBO, so it is
only correct while every section keeps its original size. Replacing the kernel
with one 3–5 MB larger moved the DTBO and left the header pointing into zero
padding: the loader was handed an empty DTBO, and every artifact built for hours
was silently malformed. It was found by comparing header fields by hand, after
the failures. The tool's own round-trip check could not catch it, because a
round-trip does not move anything.

This performs the same arithmetic the loader does, over the whole image, and
names the offset it objects to. On the stock 96 MiB recovery image the whole run
takes about 0.15 seconds, which is mostly reading the file.

## Usage

```sh
nexus-boot-verify IMAGE
nexus-boot-verify IMAGE --partition-size 100663296
nexus-boot-verify IMAGE --partition-size 0x6000000 --verbose
```

`--partition-size BYTES` takes decimal or `0x` hex (or `--partition-size=BYTES`)
and is the size of the partition the image will be written to. `--verbose` adds
the computed values under each check.

Default output is one line per check plus a result line:

```
image: recovery-stock.img (100663296 bytes)
PASS  header       "ANDROID!" magic, header_version 2, page_size 2048
PASS  sections     kernel 31318024, ramdisk 38342727, second 5641728 bytes
PASS  bounds       every declared component ends inside the 100663296-byte image
PASS  v2-fields    five v2 fields read at their fixed offsets; header_size 1660 matches a version 2 header
PASS  dtbo-offset  recovery_dtbo_offset 75309056 (0x47d2000) equals page_size plus the three padded sections
PASS  dtbo         DTBO at 0x47d2000 begins 0xd7b7ab1e and declares 623 bytes
PASS  dtb          FDT at 0x47d2800 begins 0xd00dfeed and declares totalsize 108583, matching dtb_size
WARN  kernel       text_offset 0x80000 and kernel_addr 0x10008000 imply a base of 0x0ff88000, 0x188000 past a 2 MiB boundary; a 4.19 kernel with a nonzero text offset need not be aligned, so this is reported, not failed
PASS  resource     "RSCE" resource at 0x4270800: 3 entries, every SHA-1 matches
PASS  partition    no --partition-size given; trailing bytes after the image were not measured (the image is 100663296 bytes)
result: PASS (10 checks: 9 pass, 1 warn, 0 fail)
```

And a stale offset — the original defect, reproduced by repacking the stock
image with a different-size kernel while its header kept the stock offset:

```
FAIL  dtbo-offset  recovery_dtbo_offset at 0x664 is 75309056 (0x47d2000) but the sections place the DTBO at 44001280 (0x29f6800): the declared offset is 31307776 bytes greater than the real position, so the loader would be handed bytes past the end of the sections
FAIL  dtbo         the declared DTBO at 0x47d2000 is outside the 44115968-byte image; the declared DTBO spans 0x47d2000..0x47d226f, past the end of the 44115968-byte image
```

## Checks

| # | Check | What it asserts |
|---|---|---|
| 1 | `header` | magic `ANDROID!`; `header_version` 0, 1 or 2; `page_size` a power of two, 512..=65536, and large enough to hold the header itself |
| 2 | `sections` | `kernel_size` and `second_size` are nonzero, else fail; `ramdisk_size` zero is a warning, not a pass |
| — | `bounds` | every declared component lies inside the file; added here because a component that runs past EOF would otherwise only show up as a confusing magic mismatch |
| 3 | `v2-fields` | for version 2: the five fields really are at 1632/1636/1644/1648/1652, and `header_size` is 1660 |
| 4 | `dtbo-offset` | `recovery_dtbo_size != 0` ⇒ `recovery_dtbo_offset == page_size + padded(kernel) + padded(ramdisk) + padded(second)`; `recovery_dtbo_size == 0` ⇒ offset is 0. Reports declared and expected |
| 5 | `dtbo` | at the declared offset the first four bytes are `d7b7ab1e`, and `recovery_dtbo_size` is at least the 64-byte table header |
| 6 | `dtb` | the v2 dtb begins `d00dfeed` and the FDT's big-endian `totalsize` equals `dtb_size` |
| 7 | `kernel` | arm64 `Image` magic `ARM\x64` at kernel+0x38; `text_offset == 0` ⇒ `kernel_addr` on a 2 MiB boundary (fail), otherwise the implied 2 MiB base is reported (warn) |
| 8 | `resource` | `second` begins `RSCE`; every `ENTR` entry's 512-byte-aligned data block matches the 20-byte SHA-1 at entry+224 |
| 9 | `partition` | with `--partition-size`: the image fits, and every byte after the last component is zero |

The report order above is fixed, so two runs can be diffed.

The stock recovery image reports one WARN under `kernel`: it is a 4.19 kernel
with `text_offset` 0x80000 placed at `0x10008000`, whose implied 2 MiB base is
not aligned. The stock image boots, so that placement is fine in practice; the
check says what it computed rather than claim a defect. WARNs never change the
exit code.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Every check passed or warned |
| 1 | At least one check failed |
| 2 | The file could not be read, or is too short to hold the header it declares |

A file that cannot be read never returns 0. If a script reads "the image is
fine" from an unreadable path, the image was never checked.

A header whose magic or `header_version` is unusable stops after the `header`
check (and `bounds` when `page_size` is unusable), because every later offset
would be computed from a value that does not mean anything. Those are exit 1,
not exit 2: the header was readable, and it was wrong.

## What the resource check reads, and why

`second` on this board is a Rockchip resource container:

| offset | content |
|---|---|
| 0x000 | `RSCE` + version/header flags, 512 bytes |
| 0x200 | `ENTR` + 220-byte name, 32-byte hash field (SHA-1 in the first 20), then three `u32`s; the last, at +264, is the data size. One 512-byte block per entry |
| table end | data blocks, in table order, each padded to 512 bytes |

The stock image holds three entries (`rk-kernel.dtb`, `logo.bmp`,
`logo_kernel.bmp`) and its FDT starts at 0x800 of the container, which is
0x200 + 3 × 512. That agrees with `docs/recovery/EVIDENCE_LOG.md`, and running
this tool on the stock file reproduces the SHA-1 the log records for
`rk-kernel.dtb` (`c5f1ea38…`).

The entry count is found by scanning consecutive `ENTR` blocks from 0x200, not
by trusting the header's count field: the meaning of that field is not
established for the stock header, and guessing it would let a table this tool
cannot parse look like a table with nothing to check. Data begins immediately
after the scanned table, which is where the stock file puts it.

SHA-1 is implemented in this crate (no dependencies) and tested against the
empty string, `"abc"`, the 56-byte two-block padding case, the quick-brown-fox
vector and one million `a`s.

## Deliberate choices

- **The dtb is located by section arithmetic, not by the declared DTBO offset.**
  In a consistent image `end of padded second + padded(recovery_dtbo_size)` is
  the same address, and check 4 proves they agree. When they do not, reporting
  the dtb check at the section-computed address isolates the offset as the one
  fault; pointing it at a stale address would fail two checks over one defect.
- **`bounds` is an extra check.** Without it, a `dtbo_size` that runs past EOF
  reads as "wrong magic".
- **The DTBO offset and content checks also run for `header_version` 1.** A v1
  image can carry a recovery DTBO, and the same formula applies. The fixed
  `v2-fields` check stays version 2 only, as the format defines it.
- **Content checks require the whole declared extent to be present**, not just
  the magic bytes they read.
- **`dtb_size == 0` is a warning.** A v2 image with no dtb block has nothing at
  that position to verify, and that is a configuration, not a defect.
- **`header_size` other than 1660 is a warning.** The five fields are read at
  their fixed offsets; a header that claims another size is still checked the
  same way, and the warning says so.

## Build and test

Needs Rust 1.75+, no crates, no network.

```sh
cargo build --offline --locked
cargo test --offline --locked
cargo clippy --offline --locked --all-targets -- -D warnings
cargo fmt --check
```

The 34 tests build their own images in code: a fully valid v2 image, the stale
DTBO offset above (asserting the message names declared and expected), a DTBO
offset past the sections, `recovery_dtbo_size` 0 with a nonzero offset, a DTBO
with the wrong magic and one below 64 bytes, a dtb `totalsize` that disagrees
with `dtb_size`, a dtb with the wrong magic, a kernel without `ARM\x64`, a
kernel too small for its header, a misaligned kernel address with a zero text
offset, a nonzero text offset both consistent and not, a resource image with a
corrupted SHA-1, one with two entries, one without `RSCE` and one with no
entries, truncation at the header and inside a component, a partition smaller
than the image, trailing garbage, zero padding, a zero ramdisk, zero kernel or
second, header versions 0/1/3, page sizes 256/300/512/2048/65536/131072, a wrong
`header_size`, a bad magic, and the command line. The SHA-1 known vectors are
tested separately.

## Limits

- It reads one file. It never writes, mounts or opens a device node, so it can
  be run against a copy before the copy is flashed.
- It does not validate the whole flattened device tree, only its header and
  `totalsize`; `dt-compare` is the tool that parses a tree.
- It does not check the legacy boot image ID (the SHA-1 over the components at
  offset 576). A wrong ID changes nothing the loader reads.
- A ramdisk that is present is not checked for a gzip or lz4 header.
- It assumes the bootloader reads the header the way AOSP packs it: `boot_img_hdr`
  is `__attribute__((packed))`, so `dtb_addr` sits at 1652, not at a
  naturally-aligned 1656.

## Language policy

Rust, per decision D22: new userspace components are Rust. No crates from
crates.io, because the build environment is offline. The input is a file that is
about to be written to a boot partition, so every failure is a positioned
message, not a panic: nothing here indexes or converts an offset without
checking that it lies inside the buffer first.
