# Offline stock backup validation

From the repository root, use Python 3.8+ (standard library only). Set
`BACKUP_DIR` to the private directory containing `FILES.sha256` and the archives:

```sh
python3 -I -B scripts/recovery/validate_stock.py "${BACKUP_DIR:?set BACKUP_DIR to the backup directory}"
```

The script is self-contained. It opens inputs for reading only, streams gzip
data in 1 MiB blocks, and prints results to the terminal. It never extracts
images, creates temporary files, connects to a device or performs a restore.
Exit 0 ends with `PASS: 39 archives, 18 images, 22 super pieces`. Exit 1
indicates the first validation or I/O failure; exit 2 indicates bad CLI usage.

## Input and checks

- Check the protective MBR and RKNS marker, both GPT header and table CRCs,
  matching disk IDs and entries, and the exact names and sector extents of
  all 15 stock partitions. The userdata extent is checked from metadata;
  userdata itself is excluded. No GUIDs are printed.

- Use a trusted, stationary, flat directory. The manifest must have one GNU
  `sha256sum` line per `.gz` file (basename or `./basename`, text or binary
  marker). Duplicate, missing and unexpected entries fail. Inputs must be
  regular files; symlink entries fail. Other non-gzip files, including the
  capture log `MANIFEST.txt`, are ignored. Subdirectories are not scanned.
- Expect 17 `ITEM.img.gz` files and 22 split `super` archives. The VM uses
  `super.0.img.gz`, then `super.m512.img.gz` and later MiB offsets.
  Other examples supported: `super_0000.img.gz`,
  `super.0128.gz`, `super-part-256MiB.gz`, `super.img.384.gz`. A single
  decimal number denotes a **start offset**, in bytes or MiB (optional `M`
  or `MiB` forces MiB). Offsets must start at zero and match cumulative raw
  bytes using one unit throughout. Piece numbers alone are unsupported.
  Numeric ordering and measured lengths allow unequal pieces. If naming
  differs, check the naming convention before interpreting a failure as loss.
- Each nonempty archive must read through gzip EOF (including CRC and length
  checks) and match its compressed manifest digest. Python gzip accepts
  concatenated members and zero padding. The manifest is unsigned. Independent
  size and SHA-256 pins for all raw images, including the joined `super`, come
  from [BACKUP_RECORD.md](../../docs/recovery/BACKUP_RECORD.md).
- For `boot`, verify the Android v2 header, page-aligned component layout,
  gzip and RSCE markers, `rk-kernel.dtb` name, and byte-identical FDTs at
  offsets 32,147,456 and 37,787,648 against the [recorded DTB digest](../../docs/hardware/BOOT_CHAIN_ANALYSIS.md#stock-boot-image-layout-2026-12-24-offline).
  This checks fixed stock ranges; it does not unpack arbitrary RSCE images,
  determine the active DTB, verify bootability or prove restore safety.
  `userdata` and RPMB are outside this backup.

## Local tests

```sh
python3 -B -m unittest discover -s tests/recovery -v
```

Tests create temporary synthetic fixtures and compare the embedded pins to
the repository record. They need no stock data. To check only the published
backup plan, inventory, raw sizes and partition boundaries against the validator
pins and hardware table, run:

```sh
python3 -B -m unittest discover -s tests/recovery -p test_recovery_metadata.py -v
```

These checks cover metadata consistency only. Full restore remains untested.
