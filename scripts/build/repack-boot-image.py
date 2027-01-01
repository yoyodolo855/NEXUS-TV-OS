#!/usr/bin/env python3
"""Repack an Android boot image, optionally replacing one component.

Motivation, from the unit: the stock `recovery` image boots from the partition and
our diagnostic artifact does not, and both are valid v2 images written the same way.
The difference is therefore inside the image. To find which component, the useful
experiment is to change **one** part of a known-good image and see whether it still
boots:

    stock recovery, stock ramdisk, stock DTB, OUR kernel

If that boots, our kernel is fine and the fault is our ramdisk or our device tree.
If it does not, the kernel is the component to work on next.

This tool must be exactly reversible: repacking an image with its own components has
to reproduce it byte for byte, or the "one part changed" claim is not true. That is
what `--verify-roundtrip` checks.

Usage:
  repack-boot-image.py BASE OUT [--kernel FILE] [--ramdisk FILE] [--second FILE]
                                 [--dtb FILE] [--no-dtbo]
                                 [--kernel-addr ADDR] [--pad-to BYTES]
                                 [--append-cmdline TEXT]
                                 [--verify-roundtrip]

`--kernel-addr` exists because an arm64 kernel with `text_offset = 0` must be placed
at a 2 MiB aligned address, while a 4.19 kernel with `text_offset = 2048` need not
be. Overriding the address is how that requirement gets tested.

`--dtb` and `--no-dtbo` exist because a v2 image can carry the device tree in two
places: the `second` section (`resource.img`, which holds an entry named
`rk-kernel.dtb` on this board) and the v2 `dtb` block addressed by `dtb_addr`. On
this unit both hold the same 108,583-byte 4.19 tree, so a test that replaced only
`second` left the v2 `dtb` pointing at the stock tree and could not tell which one
the loader actually used. `--dtb` replaces the v2 block so both can be made ours,
and `--no-dtbo` matches the stock `boot` image, which carries no dtbo at all.

`--append-cmdline` adds parameters after the existing ones, which is how the stock
console and init settings survive while diagnostics are enabled. It exists because
this board's diagnostic image produced no observable output: our device tree has no
`fiq-debugger` node, so `console=ttyFIQ0` goes nowhere, and the Android recovery
ramdisk cannot run on a 6.1 kernel, so adb never appears. netconsole is the only
channel that does not need the screen or a serial cable.
"""
import hashlib
import struct
import sys
from pathlib import Path

MAGIC = b'ANDROID!'

FIELD_NAMES = [
    'kernel_size', 'kernel_addr', 'ramdisk_size', 'ramdisk_addr',
    'second_size', 'second_addr', 'tags_addr', 'page_size',
    'header_version', 'os_version',
]


class Header:
    def __init__(self, data: bytes):
        if data[:8] != MAGIC:
            raise ValueError('not an Android boot image')
        (self.kernel_size, self.kernel_addr, self.ramdisk_size, self.ramdisk_addr,
         self.second_size, self.second_addr, self.tags_addr, self.page_size,
         self.header_version, self.os_version) = struct.unpack('<10I', data[8:48])
        self.product = data[48:64]
        # Android boot image header layout (boot_img_hdr_v2):
        #   name[16] @48, cmdline[512] @64, id[32] @576, extra_cmdline[1024] @608
        # The previous offsets were shifted and left the real id at 576 untouched,
        # so a repacked image carried the stock id and the loader rejected it with
        # "Hash from header" != "Hash real" before executing the kernel.
        self.cmdline = data[64:576]
        self.id = data[576:608]
        self.extra_cmdline = data[608:1632]
        # v1 and v2 fields. The layout is fixed by the boot image format:
        #   v0 header ends at 1632
        #   v1: recovery_dtbo_size @1632, recovery_dtbo_offset @1636, header_size @1644
        #   v2: dtb_size @1648, dtb_addr @1652   -> header is 1660 bytes
        # Getting these wrong is silent: the round-trip reproduced everything except
        # seven header bytes, which is exactly how it was caught.
        (self.recovery_dtbo_size, self.recovery_dtbo_offset,
         self.header_size) = struct.unpack('<IQI', data[1632:1648])
        (self.dtb_size, self.dtb_addr) = struct.unpack('<IQ', data[1648:1660])

    def padded(self, size: int) -> int:
        page = self.page_size
        return (size + page - 1) // page * page


def split(data: bytes):
    """Return (header, kernel, ramdisk, second, v2_area) from a boot image."""
    h = Header(data)
    page = h.page_size
    off = page
    kernel = data[off:off + h.kernel_size]
    off += h.padded(h.kernel_size)
    ramdisk = data[off:off + h.ramdisk_size]
    off += h.padded(h.ramdisk_size)
    second = data[off:off + h.second_size]
    off += h.padded(h.second_size)
    v2 = b''
    if h.header_version >= 2:
        # recovery_dtbo block, then the dtb block, then one page for the header copy
        dtbo_len = h.padded(h.recovery_dtbo_size)
        dtb_len = h.padded(h.dtb_size)
        v2 = data[off:off + dtbo_len + dtb_len + page]
    return h, kernel, ramdisk, second, v2


def build(h: Header, kernel, ramdisk, second, v2, dtb=None,
          drop_dtbo=False) -> bytes:
    page = h.page_size
    # A v2 image may carry a recovery dtbo and a dtb after the third section.
    # Separate them here so either can be replaced independently of the other.
    if h.header_version >= 2:
        dtbo_len = h.padded(h.recovery_dtbo_size)
        dtb_len = h.padded(h.dtb_size)
        dtbo_part = v2[:dtbo_len]
        dtb_part = v2[dtbo_len:dtbo_len + dtb_len]
        tail = v2[dtbo_len + dtb_len:]
    else:
        dtbo_part = dtb_part = b''
        tail = v2

    if drop_dtbo:
        dtbo_part = b''
    dtbo_size = 0 if (drop_dtbo or not dtbo_part) else h.recovery_dtbo_size
    dtb_size = h.dtb_size if dtb is None else len(dtb)
    if dtb is not None:
        dtb_part = dtb

    # 1660 for v2, 1648 for v1, 1632 for v0; the rest of the first page is padding.
    header_len = 1660 if h.header_version >= 2 else (1648 if h.header_version == 1 else 1632)
    header = bytearray(header_len)
    header[0:8] = MAGIC
    struct.pack_into('<10I', header, 8,
                     len(kernel), h.kernel_addr,
                     len(ramdisk), h.ramdisk_addr,
                     len(second), h.second_addr,
                     h.tags_addr, page, h.header_version, h.os_version)
    header[48:64] = h.product
    header[64:576] = h.cmdline
    header[608:1632] = h.extra_cmdline
    # Recompute the boot image id exactly as mkbootimg does: SHA-1 over each
    # section followed by its 32-bit length, in v2 order. The loader compares this
    # id with the real digest before booting, so a stale id makes every modified
    # image unloadable even when the header is otherwise valid.
    sha = hashlib.sha1()
    def add_section(part):
        sha.update(part)
        sha.update(struct.pack('<I', len(part)))
    add_section(kernel)
    add_section(ramdisk)
    add_section(second)
    if h.header_version > 0:
        add_section(dtbo_part[:dtbo_size] if dtbo_size else b'')
    if h.header_version > 1:
        add_section(dtb_part[:dtb_size])
    header[576:608] = sha.digest().ljust(32, b'\0')
    v2_offset = (page + h.padded(len(kernel)) + h.padded(len(ramdisk))
                 + h.padded(len(second)))
    if h.header_version >= 1:
        # recovery_dtbo_offset is an ABSOLUTE file offset to the dtbo block, which
        # sits after the header page and the three padded sections. It must be
        # recomputed: copying it from the base image is only correct when the
        # replacement parts are exactly the same size as the originals, which is
        # true for a round-trip and false for every real edit. A stale offset
        # hands the loader whatever happens to live at the stock position - with a
        # larger kernel that is zero padding, i.e. an empty dtbo.
        struct.pack_into('<IQI', header, 1632, dtbo_size,
                         v2_offset if dtbo_size else 0, h.header_size)
    if h.header_version >= 2:
        struct.pack_into('<IQ', header, 1648, dtb_size, h.dtb_addr)

    out = bytearray()
    out += bytes(header) + bytes(page - len(header))   # first page
    for part in (kernel, ramdisk, second, dtbo_part, dtb_part):
        out += part
        out += bytes(page - len(part) % page if len(part) % page else 0)
    out += tail
    return bytes(out)


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    base_path, out_path = Path(argv[0]), Path(argv[1])
    args = argv[2:]
    kernel = ramdisk = second = dtb = None
    kernel_addr = None
    pad_to = None
    verify = False
    drop_dtbo = False
    append_cmdline = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--kernel':
            kernel = Path(args[i + 1]).read_bytes(); i += 2
        elif a == '--ramdisk':
            ramdisk = Path(args[i + 1]).read_bytes(); i += 2
        elif a == '--second':
            second = Path(args[i + 1]).read_bytes(); i += 2
        elif a == '--dtb':
            dtb = Path(args[i + 1]).read_bytes(); i += 2
        elif a == '--kernel-addr':
            kernel_addr = int(args[i + 1], 0); i += 2
        elif a == '--pad-to':
            pad_to = int(args[i + 1]); i += 2
        elif a == '--append-cmdline':
            append_cmdline = args[i + 1]; i += 2
        elif a == '--verify-roundtrip':
            verify = True; i += 1
        elif a == '--no-dtbo':
            drop_dtbo = True; i += 1
        else:
            sys.exit(f'unexpected argument {a}')

    base = base_path.read_bytes()
    h, k0, r0, s0, v2 = split(base)

    if append_cmdline:
        # The kernel command line field is 512 bytes at offset 64. Appending is used
        # for diagnostics such as netconsole, where the original stock parameters
        # must be kept and only console settings added.
        current = h.cmdline[:512].rstrip(b'\0')
        token = append_cmdline.encode()
        merged = (current + b' ' + token) if current else token
        if len(merged) > 511:
            sys.exit(f'cmdline would be {len(merged)} bytes, limit is 511')
        h.cmdline = merged.ljust(len(h.cmdline), b'\0')

    if verify:
        rebuilt = build(h, k0, r0, s0, v2)
        if rebuilt != base[:len(rebuilt)]:
            print('ROUNDTRIP: FAIL — rebuild differs from the original', file=sys.stderr)
            return 1
        print(f'ROUNDTRIP: PASS — {len(rebuilt)} bytes identical')

    if kernel_addr is not None:
        h.kernel_addr = kernel_addr
    out = build(h, kernel if kernel is not None else k0,
                ramdisk if ramdisk is not None else r0,
                second if second is not None else s0, v2,
                dtb=dtb, drop_dtbo=drop_dtbo)
    if pad_to is not None:
        if len(out) > pad_to:
            sys.exit(f'image is {len(out)} bytes, cannot fit in {pad_to}')
        out += bytes(pad_to - len(out))
    out_path.write_bytes(out)
    print(f'wrote {len(out)} bytes to {out_path}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
