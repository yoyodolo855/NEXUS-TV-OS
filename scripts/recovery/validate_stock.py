"""Offline, read-only verification of the recorded NEXUS stock backup."""
import argparse
import gzip
import hashlib
from pathlib import Path
import re
import stat
import struct
import sys
import zlib

# docs/recovery/BACKUP_RECORD.md; tests check every pin against the record.
PINS = {
    'head': (8388608, '83886cc29765bc85e8866b0783389e82aa0816dfcda9a28f1aab10221a8b28db'),
    'tail': (16896, '74a5a552b9361edc276b9ec68336280dfccc777d585d506e9834fea8e4993503'),
    'uboot': (4194304, 'b797a2d68ee7b6ba05cde4cc382354e199cf5d9bec2456a32117a7b3f039998c'),
    'trust': (4194304, 'bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8'),
    'security': (4194304, 'eabde7f688d869dafb9abbae12da96850114674e72d72ee3a9cb2441fcdb75bb'),
    'misc': (4194304, 'c2ab93407bfab2e256943f9e3400c7a806e4b63716061d6ee1c9d6d92fd8e1ee'),
    'vbmeta': (1048576, '76ff77959f2451ee3838de5b2d90a0e21017345cac4f7ce56c9da7a630edc752'),
    'dtbo': (4194304, '59b971b4300092de56164904d6a1747276eb569acfc31c09dda6569aa5c8e57d'),
    'boot': (67108864, '23819e21961248597dfd3fe99c48d5b60687dd248ec9289a4fbf16044602c33a'),
    'recovery': (100663296, '9304fc42b95d17d47f10e4dcb3f885d0f876227a6a25916f830397c8d05caa51'),
    'baseparameter': (1048576, '9c2e2602ed3f77245cd000a44fa8f48b8ed20b4fa494c6e472fc0226ee3e0386'),
    'logo': (16777216, '080acf35a507ac9849cfcba47dc2ad83e01b75663a516279c8b9d243b719643e'),
    'metadata': (16777216, 'b51684ecac042da284f92c1eab4275c971a85fa374dc53a4bc9e67e65a47b58c'),
    'mmcblk2boot0': (4194304, 'bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8'),
    'mmcblk2boot1': (4194304, 'bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8'),
    'backup': (402653184, '3201548f7070f0ae5adf2c869b15df99b5f85ca51feda443c1597c130976619a'),
    'cache': (402653184, 'f1f8ac774b8609d869576e6afff72fa4042b74a89e3f0247607f6460d494402d'),
    'super': (3263168512, '0a032f558ffa178cc0de0e311c1da179eae47e95038cddf6ea3478e27c4d7718'),
}
DTB_SHA = 'faeae011c01e42c7e8e0e3b62950015c30dd313ab2fc36c255bb95ff5d1a5d6b'
MIB = 1 << 20


def regular(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f'{path.name}: expected regular file')
    return path.open('rb')


def inventory(root):
    hashes = {}
    with regular(root / 'FILES.sha256') as manifest:
        while line := manifest.readline(512):
            row = re.fullmatch(r'([0-9a-fA-F]{64}) [ *](?:\./)?([\w.-]+\.gz)\r?\n?', line.decode('ascii'))
            if not row or row[2] in hashes:
                raise ValueError(f'malformed or duplicate FILES.sha256 row {len(hashes)+1}')
            hashes[row[2]] = row[1].lower()
            if len(hashes) > len(PINS) + 21:
                raise ValueError('too many manifest entries')
    actual = {p.name for p in root.iterdir() if p.name.lower().endswith('.gz')}
    if actual != hashes.keys():
        raise ValueError(f'manifest/directory mismatch: {sorted(actual ^ hashes.keys())!r}')
    singles = {f'{key}.img.gz' for key in PINS if key != 'super'}
    if missing := singles - actual:
        raise ValueError(f'missing images: {sorted(missing)!r}')
    parts = []
    for name in actual - singles:
        # The capture uses super.0.img.gz, then super.m512.img.gz, etc.
        if piece := re.fullmatch(r'super\.m([0-9]+)\.img\.gz', name):
            parts.append((int(piece[1]), name, True))
            continue
        match = re.fullmatch(r'super(?:\.img)?[._-](?:part[._-]?)?([0-9]+)(M(?:iB)?)?(?:\.img)?\.gz', name)
        if not match:
            raise ValueError(f'unexpected archive: {name!r}')
        parts.append((int(match[1]), name, bool(match[2])))
    if len(parts) != 22:
        raise ValueError(f'expected 22 super pieces, found {len(parts)}')
    return hashes, sorted(parts)


class BootLayout:
    """Capture only the stock ranges in docs/hardware/BOOT_CHAIN_ANALYSIS.md."""
    def __init__(self):
        self.ranges = [(0, 1660), (31322112, 2), (32145408, 2048),
                       (32147456, 108583), (37787648, 108583)]
        self.buffers = [bytearray() for _ in self.ranges]

    def feed(self, pos, data):
        for (start, size), buf in zip(self.ranges, self.buffers):
            lo, hi = max(pos, start), min(pos + len(data), start + size)
            if lo < hi:
                buf.extend(data[lo-pos:hi-pos])

    def check(self):
        header, ramdisk, resource, embedded, dtb = self.buffers
        def field(offset):
            return struct.unpack_from('<I', header, offset)[0]

        page = field(36)
        if header[:8] != b'ANDROID!' or (page, field(40), field(1632), field(1644)) != (2048, 2, 0, 1660):
            raise ValueError('boot: unexpected Android v2 header')
        sizes = [field(i) for i in (8, 16, 24, 1648)]
        pos = page
        offsets = []
        for size in sizes:
            offsets.append(pos)
            pos += (size + page - 1) // page * page
        if sizes != [31318024, 822484, 5641728, 108583] or offsets != [2048, 31322112, 32145408, 37787648]:
            raise ValueError('boot: unexpected component sizes or offsets')
        if ramdisk != b'\x1f\x8b' or resource[:4] != b'RSCE' or b'rk-kernel.dtb\0' not in resource:
            raise ValueError('boot: missing gzip ramdisk or Rockchip resource')
        if embedded != dtb or dtb[:8] != struct.pack('>II', 0xd00dfeed, sizes[-1]) or hashlib.sha256(dtb).hexdigest() != DTB_SHA:
            raise ValueError('boot: duplicate DTBs differ or fail stock DTB check')


GPT_NAMES = ('uboot trust misc dtbo vbmeta boot security recovery backup cache metadata '
             'baseparameter logo super userdata').split()


def verify_gpt(head, tail):
    """Compare both GPTs to E5 without logging partition GUIDs or user data."""
    if head[510:512] != b'\x55\xaa' or head[450] != 0xee or head[32768:32772] != b'RKNS':
        raise ValueError('unexpected protective MBR or idblock')
    last = 244277247
    tables = []
    for header, entries, here, other, start in (
            (head[512:1024], head[1024:17408], 1, last, 2),
            (tail[-512:], tail[:-512], last, 1, last-32)):
        if len(header) != 512 or len(entries) != 16384:
            raise ValueError('truncated GPT')
        magic, rev, size, checksum, reserved = struct.unpack_from('<8s4I', header)
        if (magic, rev, size, reserved) != (b'EFI PART', 65536, 92, 0):
            raise ValueError('unexpected GPT header')
        if zlib.crc32(header[:16] + bytes(4) + header[20:size]) != checksum:
            raise ValueError('GPT header CRC mismatch')
        if struct.unpack_from('<4Q16xQIII', header, 24) != (
                here, other, 34, last-33, start, 128, 128, zlib.crc32(entries)):
            raise ValueError('GPT geometry or entry CRC mismatch')
        tables.append((header[56:72], entries))
    if tables[0] != tables[1]:
        raise ValueError('GPT copies disagree')
    entries = tables[0][1]
    sector = 16384
    for i, name in enumerate(GPT_NAMES):
        row = entries[i*128:(i+1)*128]
        count = 235876319 if name == 'userdata' else PINS[name][0] // 512
        if (not any(row[:16]) or row[56:] != name.encode('utf-16-le').ljust(72, b'\0')
                or struct.unpack_from('<QQ', row, 32) != (sector, sector + count - 1)):
            raise ValueError(f'GPT partition mismatch: {name}')
        sector += count
    if sector != last-32 or any(entries[len(GPT_NAMES)*128:]):
        raise ValueError('unexpected GPT extent or extra entries')


class HashedReader:
    def __init__(self, source):
        self.source = source
        self.sha = hashlib.sha256()

    def read(self, size=-1):
        data = self.source.read(size)
        self.sha.update(data)
        return data


def validate(root):
    hashes, parts = inventory(root)
    gpt = {'head': bytearray(), 'tail': bytearray()}
    for key, (size, digest) in PINS.items():
        raw = hashlib.sha256()
        boot = BootLayout() if key == 'boot' else None
        pos = 0
        units = {1, MIB}
        for offset, name, mib in (parts if key == 'super' else [(0, key + '.img.gz', False)]):
            units = {u for u in units if offset*u == pos and (not mib or u == MIB)}
            if not units:
                raise ValueError(f'{name}: expected contiguous offset {pos} bytes')
            start = pos
            try:
                with regular(root / name) as source:
                    reader = HashedReader(source)
                    with gzip.GzipFile(fileobj=reader, mode='rb') as stream:
                        while chunk := stream.read(MIB):
                            if pos + len(chunk) > size:
                                raise ValueError(f'{name}: exceeds pinned size')
                            if boot:
                                boot.feed(pos, chunk)
                            if key in gpt and pos == 0:
                                gpt[key].extend(chunk[:32772])
                            raw.update(chunk)
                            pos += len(chunk)
            except (OSError, EOFError, zlib.error) as exc:
                raise ValueError(f'{name}: gzip/read failure: {exc}') from exc
            if pos == start or reader.sha.hexdigest() != hashes[name]:
                raise ValueError(f'{name}: empty image or compressed SHA-256 mismatch')
        if pos != size or raw.hexdigest() != digest:
            raise ValueError(f'{key}: raw size or SHA-256 mismatch ({pos} bytes)')
        if boot:
            boot.check()
            print('OK boot v2: matching stock DTBs at 32147456 and 37787648')
        print(f'OK {key}: {pos} bytes {digest}')
    if 'tail' in PINS:
        verify_gpt(gpt['head'], gpt['tail'])
        print('OK GPT: both headers, entry CRCs and 15 partition extents')
    print(f'PASS: {len(hashes)} archives, {len(PINS)} images, {len(parts)} super pieces')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    try:
        validate(parser.parse_args(argv).directory)
    except (ValueError, OSError) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
