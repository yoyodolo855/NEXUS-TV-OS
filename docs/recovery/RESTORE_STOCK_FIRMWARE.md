# Restore stock firmware

**Status: DRAFT, but the foundation is now verified.** The backup was re-verified
on 2026-12-28 against both manifests and every image matched. Loader mode is
**CONFIRMED reachable** on this unit with the reset button and a USB cable, and the
loader reports `DirectLBA: Enable`. What has never been done is a restore of a
boot-critical partition, so **do not write `uboot`, `trust`, `boot`, `vbmeta` or
`dtbo` without an explicit decision to accept that risk**.

## What exists

- A full image of every partition except `userdata`, plus the GPT/idblock start
  area (`head`) and the backup GPT area (`tail`), in a private folder on the build
  server.
- Two manifests: `FILES.sha256` holds the digest of each `.gz` file, and
  `MANIFEST.txt` holds the digest and length of each **decompressed** image. Both
  must be checked; checking only one is how a corrupt copy passes.

### Verification result, 2026-12-28

| Check | Result |
|---|---|
| `.gz` digests against `FILES.sha256` | **39 / 39 match** |
| decompressed digests **and** sizes against `MANIFEST.txt` | **39 / 39 match** |
| `super`, reconstructed from its 22 chunks at their megabyte offsets | **match**, 3,263,168,512 bytes, `0a032f55…` |

`super` is stored as chunks because it is a dynamic partition image far larger
than the write granularity; reconstructing it at the recorded offsets and matching
the digest proves the chunks are complete and correctly placed.

## Restore paths

| Situation | Path | Status |
|---|---|---|
| Android boots, one partition is damaged | `adb` shell, then `dd` the saved image back to `/dev/block/by-name/<name>`, verify with `sha256sum` | **PASS on `misc` (2026-12-22)**; other partitions NOT TESTED |
| Android does not boot, Loader mode reachable | hold reset + connect USB, RKDevTool or `rkdeveloptool`, write at the sector below | **Loader reachable CONFIRMED (2026-12-28)**; the write itself NOT TESTED |
| Nothing boots | MaskROM (`2207:350a`): `rkdeveloptool db <loader>`, then the same writes | MaskROM NOT TESTED; the key method measured so far yields Loader, not MaskROM |

## Sector map for a write

Start sectors below were read from the live GPT on 2026-12-28 and agree exactly
with `PARTITION_ANALYSIS.md` and the backup. Sectors are 512 bytes.

| Image | Start sector | Notes |
|---|---|---|
| `head` | 0 | 8 MiB: MBR, GPT, and the `RKNS` idblock at sector 64 |
| `uboot` | `0x4000` | boot-critical |
| `trust` | `0x6000` | boot-critical |
| `misc` | `0x8000` | BCB lives at sector 32 of this partition |
| `dtbo` | `0xa000` | |
| `vbmeta` | `0xc000` | boot-critical |
| `boot` | `0xc800` | boot-critical |
| `security` | `0x2c800` | |
| `recovery` | `0x2e800` | |
| `backup` | `0x5e800` | |
| `cache` | `0x11e800` | |
| `metadata` | `0x1de800` | |
| `baseparameter` | `0x1e6800` | |
| `logo` | `0x1e7000` | |
| `super` | `0x1ef000` | write the **reconstructed** image, not a chunk |
| `tail` | after `userdata` | backup GPT area; see `PARTITION_ANALYSIS.md` |

`userdata` is not in the backup and cannot be restored.

## Pre-flight, before the first byte is written

1. Re-verify the two images you are about to write, not the whole backup:
   `gunzip -c boot.img.gz | sha256sum` must equal the `boot` line in
   `MANIFEST.txt`, and the `.gz` itself must match `FILES.sha256`.
2. Confirm the device is the right one. In Loader mode it reports
   `Flash size 119276MB` and `Total Sector 0xE8F6000`; a different figure means a
   different unit.
3. Confirm the loader permits direct access: capability must show
   `DirectLBA: Enable`.
4. Write the **least critical partition first** if any pilot write is done at all.
   `logo` or `baseparameter` are the only candidates that cannot stop the box
   booting; `misc` is already proven by the 2026-12-22 test.

## Write, one partition at a time

```sh
# rkdeveloptool form; RKDevTool in Loader mode does the same through its UI.
rkdeveloptool wlx <partition-name> <image>
# or by sector, using the table above
rkdeveloptool wl <start-sector> <image>
```

Then read it back and compare — a write that is not read back is not verified:

```sh
rkdeveloptool rl <start-sector> <sector-count> <readback-file>
sha256sum <readback-file>     # must equal the MANIFEST digest and length
```

The same rule the rest of this project follows applies here: **a write is not done
when the tool says OKAY, it is done when the read-back digest matches.** The
arm64 `Image` measurements showed exactly why a tool can report success while the
bytes differ.

## What is still missing before this can close Phase 2

- One restored partition that is **not** `misc`, written and read back with a
  matching digest.
- A decision on which partition: `logo` is the least dangerous, but restoring
  `boot` is the one that would actually prove the recovery story.
- Secure-boot fuse state, which the loader will not report, so an unexpected
  refusal cannot be predicted in advance.

## Writing one partition with RKDevTool 3.37 in Loader mode

This is the fallback when U-Boot's fastboot refuses `flash`. It is the same
mechanism the loader exposes through `DirectLBA: Enable`, reached through the
tool's UI instead of a command line. It has **not been exercised on this unit**;
the reads below have.

### Why this tool and not `fastboot flash`

Measured 2026-12-29: this U-Boot accepts `boot` and `reboot` over fastboot — a
36 MB and a 37 MB transfer both completed — but `getvar all` fails, so the loader
does not implement the full fastboot command set. Whether it implements `flash` is
**unknown** until tried. If it returns `FAILED (remote: …)`, nothing was written
and this section applies.

### Steps

1. Power the unit off. Hold the reset button, connect USB to the port next to it,
   release. RKDevTool should report a **LOADER** device.
2. Do **not** open the MaskROM or erase functions.
3. Open the **Download Image** (下载镜像) page. It lists partitions with a
   checkbox, a name and an address per row.
4. Put the image path in the row for the partition you intend to write, and set
   that row's address to the value in the sector map above. For `recovery` that is
   **`0x2e800`**.
5. **Tick only that one row.** Every other row must stay unticked.
6. Read the address back before running. A row that defaults to `0x00000000` is
   not the partition you think it is.
7. Press **Run** (执行) and watch the log for `Downloading` then `Reset Device`.

### Verify, do not trust

A write is not finished when the tool says success. Read it back:

1. Note the partition's start sector and length in sectors from the table above.
2. Use the read function to dump the same range to a file.
3. `sha256sum` that file and compare with the `MANIFEST.txt` digest for the image
   you wrote.

If the digests differ, the write did not land and the partition must be restored
from the backup before anything else is attempted.

### The one row that must never be ticked

`uboot` at `0x4000`. A bad write there leaves the unit unable to boot anything but
MaskROM. `boot` at `0xc800` is the next most dangerous. Nothing in this project's
current work needs either.
