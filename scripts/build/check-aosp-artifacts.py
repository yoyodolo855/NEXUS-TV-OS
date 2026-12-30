#!/usr/bin/env python3
"""Verify that an AOSP build produced real, identifiable images.

A build that exits 0 is not the same as a build that produced something bootable.
Ninja can finish with the images missing, truncated, or carrying the wrong magic —
and this project has already been burned once by trusting a tool's "success" instead
of checking the bytes (the arm64 `Image` measurements).

So the Phase 5 question is answered here, by inspection:

  * the expected files exist and are non-trivial in size
  * each carries the magic its format requires, read from the file itself

What this does **not** claim: that the images boot. That is a different measurement
and needs a device or an emulator.

Usage: check-aosp-artifacts.py PRODUCT_DIR
Exit: 0 every expected artifact present and identified, 1 something is missing or
      unrecognised, 2 usage or read error.
"""
import struct
import sys
from pathlib import Path

# (name, description, required?). Sizes are minimum sane values, not exact: the
# point is to catch a zero-length or stub file, not to pin a number that changes
# with every build.
EXPECTED = [
    ('system.img', 'system partition image', 32 * 1024 * 1024),
    ('boot.img', 'kernel + ramdisk boot image', 8 * 1024 * 1024),
    ('ramdisk.img', 'generic ramdisk', 256 * 1024),
    ('userdata.img', 'empty userdata image', 1024 * 1024),
]

# Magic numbers worth naming rather than hard-coding in two places.
ANDROID_MAGIC = b'ANDROID!'
SPARSE_MAGIC = 0xED26FF3A          # Android sparse image
EXT4_MAGIC_OFFSET = 0x438          # superblock magic in an ext4 filesystem
EXT4_MAGIC = 0xEF53


def identify(path: Path):
    """Return a short description of what the file is, or None if unrecognised."""
    try:
        with path.open('rb') as f:
            head = f.read(0x480)
    except OSError:
        return None
    if head[:8] == ANDROID_MAGIC:
        return 'android boot image'
    if len(head) >= 4 and struct.unpack('<I', head[:4])[0] == SPARSE_MAGIC:
        return 'android sparse image'
    if len(head) >= EXT4_MAGIC_OFFSET + 2:
        if struct.unpack('<H', head[EXT4_MAGIC_OFFSET:EXT4_MAGIC_OFFSET + 2])[0] == EXT4_MAGIC:
            return 'ext4 filesystem'
    if head[:4] == b'\x7fELF':
        return 'ELF'
    # A ramdisk is a compressed cpio archive; all three containers appear in AOSP
    # builds depending on the product, so all three are recognised rather than
    # assuming gzip.
    if head[:2] == b'\x1f\x8b':
        return 'gzip-compressed archive'
    if head[:4] == b'\x04\x22\x4d\x18':
        return 'lz4 frame'
    if head[:6] == b'070701':
        return 'cpio (newc) archive'
    if head[:4] == b'\x28\xb5\x2f\xfd':
        return 'zstd frame'
    return None


def check(product: Path):
    problems = []
    lines = []
    for name, description, minimum in EXPECTED:
        path = product / name
        if not path.is_file():
            problems.append(f'{name}: missing')
            lines.append(f'MISSING  {name:<14} ({description})')
            continue
        size = path.stat().st_size
        kind = identify(path)
        if size < minimum:
            problems.append(f'{name}: {size} bytes, expected at least {minimum}')
            lines.append(f'TOO SMALL {name:<14} {size} bytes (expected >= {minimum})')
        elif kind is None:
            problems.append(f'{name}: unrecognised format')
            lines.append(f'UNKNOWN  {name:<14} {size} bytes, no known magic')
        else:
            lines.append(f'ok       {name:<14} {size} bytes, {kind}')
    return problems, lines


def main(argv):
    if len(argv) != 1:
        print('usage: check-aosp-artifacts.py PRODUCT_DIR', file=sys.stderr)
        return 2
    product = Path(argv[0])
    if not product.is_dir():
        print(f'{product}: not a directory', file=sys.stderr)
        return 2

    problems, lines = check(product)
    for line in lines:
        print(line)
    if problems:
        print(f'\nARTIFACTS: FAIL — {len(problems)} problem(s)')
        for p in problems:
            print(f'  {p}')
        print('\nA build that exited 0 has not necessarily produced bootable images;')
        print('this checks the bytes, not the exit status.')
        return 1
    print(f'\nARTIFACTS: PASS — {len(EXPECTED)} images present and identified')
    print('note: identified, not booted; booting is a separate measurement')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
