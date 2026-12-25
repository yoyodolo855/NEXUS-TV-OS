"""Offline RK3566 v2 boot placement screen. No result authorizes device use."""
from itertools import combinations
from pathlib import Path
import struct
import sys

PAGE = 2048
MAX_BOOT = 64 << 20
ALIGN = 2 << 20
GIB = 1 << 30
STOCK_BANKS = ((0x200000, 0x8200000), (0x9400000, 0xe6c00000), (0x100000000, 0x80000000))
# E6 static reg tuples. Bootloader fixups and dynamic reservations remain unknown.
STOCK_RESERVED = {'CMA': (0x10000000, 0x800000), 'ramoops': (0x110000, 0xf0000),
                  'drm-logo': (0xedf00000, 0x547036), 'drm-lut': (0xeff00000, 0x8000)}


def aligned(size):
    return (size + PAGE - 1) // PAGE * PAGE


def copy_overlap(destination, file_size, staging):
    """Hypothetical direct Image copy from the first byte past the v2 header page."""
    source = staging + PAGE
    return max(0, file_size - abs(destination - source))


def conflicts(regions, text_offset):
    issues = []
    for name, (start, size) in regions.items():
        if start < 0 or size <= 0 or start + size > 1 << 64:
            raise ValueError(f'invalid {name} range')
    base = regions['kernel'][0] - text_offset
    if base < 0 or base % ALIGN:
        issues.append('kernel base fails 2 MiB alignment')
    if 'dtb' in regions and regions['dtb'][0] % 8:
        issues.append('DTB fails 8-byte alignment')
    if 'ramdisk' in regions:
        kernel, span = regions['kernel']
        ramdisk, length = regions['ramdisk']
        window = min(kernel, ramdisk) // GIB * GIB
        if max(kernel + span, ramdisk + length) > window + 32 * GIB:
            issues.append('kernel and initrd exceed aligned 32 GiB window')
    for left, right in combinations(regions, 2):
        a, n = regions[left]
        b, m = regions[right]
        overlap = min(a + n, b + m) - max(a, b)
        if overlap > 0:
            issues.append(f'{left}/{right} overlap: {overlap} bytes')
    return issues


def stock_conflicts(regions):
    issues = []
    for name, (start, size) in regions.items():
        end = start + size
        if not any(start >= bank and end <= bank + length for bank, length in STOCK_BANKS):
            issues.append(f'{name} outside a single stock DT bank')
        for label, (base, length) in STOCK_RESERVED.items():
            overlap = min(end, base + length) - max(start, base)
            if overlap > 0:
                issues.append(f'{name}/stock {label} overlap: {overlap} bytes')
    return issues


def screen(data):
    if not PAGE + 64 <= len(data) <= MAX_BOOT or data[:8] != b'ANDROID!':
        raise ValueError('expected Android boot image up to 64 MiB')
    k, ka, r, ra, s, sa, _, page, version = struct.unpack_from('<9I', data, 8)
    recovery, recovery_offset, header, d, da = struct.unpack_from('<IQIIQ', data, 1632)
    if (page, version, header, recovery, recovery_offset) != (PAGE, 2, 1660, 0, 0):
        raise ValueError('unsupported v2 geometry')
    if k < 64 or not r or s < 1024 or d < 8 or d > ALIGN:
        raise ValueError('invalid component sizes')
    second = PAGE + aligned(k) + aligned(r)
    dt = second + aligned(s)
    if dt + aligned(d) > len(data) or data[second:second+4] != b'RSCE':
        raise ValueError('truncated image or missing RSCE')
    if data[dt:dt+8] != struct.pack('>II', 0xd00dfeed, d):
        raise ValueError('unexpected DTB')
    if data[PAGE+56:PAGE+60] != b'ARMd':
        raise ValueError('only uncompressed ARM64 Image supported')
    text, effective, flags = struct.unpack_from('<QQQ', data, PAGE+8)
    if not effective or flags != 0xa:
        raise ValueError('unknown size or unsupported ARM64 flags')
    span = max(k, effective)
    # Compare two hypotheses separately. Stored defaults are not live measurements.
    literal = {'kernel': (ka, span), 'second': (sa, s), 'ramdisk': (ra, r), 'dtb': (da, d)}
    reference = {'kernel': (0xa80000, span), 'staged image': (0xc00800, len(data)),
                 'ramdisk': (0xa200000, r), 'dtb': (0xa100000, d)}
    copied = copy_overlap(reference['kernel'][0], k, reference['staged image'][0])
    return [f'ARM64 file={k} effective={effective} text_offset={text:#x}',
            f'reference: kernel file copy overlap: {copied} bytes',
            *('literal: ' + issue for issue in conflicts(literal, text)),
            *('literal: ' + issue for issue in stock_conflicts(literal)),
            *('reference: ' + issue for issue in conflicts(reference, text)),
            *('reference: ' + issue for issue in stock_conflicts(reference))]


def main(path):
    try:
        with path.open('rb') as stream:
            report = screen(stream.read(MAX_BOOT + 1))
    except (OSError, ValueError) as error:
        print(f'INVALID: {error}', file=sys.stderr)
        return 2
    print(*report, sep='\n')
    # The literal hypothesis is what the packed header declares. If it is clean,
    # report that honestly; the reference (U-Boot default) hypothesis only
    # applies when the header keeps the stock addresses.
    literal_issues = [line for line in report
                      if line.startswith('literal:') and 'issue' not in line]
    if literal_issues:
        print('BLOCKED: declared placement conflicts with a live reservation or alignment')
        return 1
    print('PACKED PLACEMENT CLEAN: declared ranges are aligned and clear of the '
          'modeled stock reservations; hardware handoff and relocation still unproven')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('usage: check-boot-memory.py layout.img', file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1])))
