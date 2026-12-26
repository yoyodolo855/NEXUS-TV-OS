#!/usr/bin/env python3
"""Extract and verify the unit's own Rockchip loader from the recorded backup.

The backup's `head` region begins with an MBR at sector 0, a GPT header at
sector 1, and a Rockchip `RKNS` idblock at sector 64 (offset `0x8000`). That
idblock is the DDR-init loader a MaskROM recovery step would hand to
`rkdeveloptool db`.

This tool reads the verified backup, validates the structure, and writes the
loader to an output path only when every check passes. It never contacts a
device and never writes to the backup.

    python3 scripts/recovery/extract_loader.py --backup /path/to/emmc-backup \
        --out /path/to/miniloader.img [--expect SHA256]

Exit status: 0 on a verified extraction, 1 when the structure or the expected
digest does not match, 2 for a usage or read error.
"""
import argparse
import gzip
import hashlib
import struct
import sys
from pathlib import Path

HEAD_NAME = 'head.img.gz'
HEAD_SHA256 = '83886cc29765bc85e8866b0783389e82aa0816dfcda9a28f1aab10221a8b28db'
SECTOR = 512
IDBLOCK_SECTOR = 64
EXPECTED_SHA256 = 'b23b1e62263cd0cd39eb36fbfe2927a766af7277b61be689083263b09fca3234'
MIN_LOADER = 4096
MAX_LOADER = 4 << 20


def read_head(backup):
    path = Path(backup) / HEAD_NAME
    data = gzip.decompress(path.read_bytes())
    # MANIFEST.txt records the digest of the decompressed region, not the .gz file.
    digest = hashlib.sha256(data).hexdigest()
    if digest != HEAD_SHA256:
        raise ValueError(f'{path}: decompressed region {digest} does not match the '
                         f'recorded backup')
    if len(data) != 8 << 20:
        raise ValueError(f'{path}: head region is {len(data)} bytes, expected 8388608')
    return data


def loader_span(data):
    """Return the idblock's declared byte span as (offset, length)."""
    base = IDBLOCK_SECTOR * SECTOR
    if data[base:base + 4] != b'RKNS':
        raise ValueError(f'no RKNS idblock at sector {IDBLOCK_SECTOR}')
    version, total = struct.unpack_from('<II', data, base + 4)[0], struct.unpack_from('<I', data, base + 8)[0]
    entries = struct.unpack_from('<I', data, base + 12)[0]
    if entries != 1:
        raise ValueError(f'idblock declares {entries} entries, expected 1')
    if not MIN_LOADER <= total <= MAX_LOADER:
        raise ValueError(f'idblock length {total} is outside {MIN_LOADER}..{MAX_LOADER}')
    if base + total > len(data):
        raise ValueError('idblock length runs past the recorded region')
    image = data[base:base + total]
    last = max(i for i, byte in enumerate(image) if byte)
    if last + 1 != total:
        raise ValueError(f'loader has {total - (last + 1)} trailing zero bytes, expected none')
    if image.find(b'RKNS', 4) != -1:
        raise ValueError('a second RKNS header is inside the declared span')
    if version != 0:
        raise ValueError(f'unexpected idblock version {version}')
    return base, image


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--backup', required=True, help='directory holding head.img.gz')
    parser.add_argument('--out', required=True, help='where to write the loader image')
    parser.add_argument('--expect', default=EXPECTED_SHA256,
                        help='required SHA-256 of the extracted loader')
    args = parser.parse_args(argv)
    try:
        data = read_head(args.backup)
        base, image = loader_span(data)
    except (OSError, ValueError) as error:
        print(f'INVALID: {error}', file=sys.stderr)
        return 2
    digest = hashlib.sha256(image).hexdigest()
    if digest != args.expect:
        print(f'INVALID: extracted loader {digest} != expected {args.expect}', file=sys.stderr)
        return 1
    out = Path(args.out)
    out.write_bytes(image)
    banner = b'DDR Version V1.06 20210326' in image
    print(f'LOADER OK: {out} {len(image)} bytes from offset {base:#x}, sha256 {digest}')
    print(f'  DDR banner present: {banner}')
    print('  This image has not been used. Writing it to a device is a persistent '
          'operation outside the recovery procedure.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
