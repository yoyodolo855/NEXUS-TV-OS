"""Rebuild an RK3566 Android v2 fixture's header from its components.

The declared load addresses are read from the header, not assumed: the stock
lab profile keeps the mkbootimg defaults (`0x10008000` etc.), while the
relocated profile places components in the live main bank. Either set is echoed
so the memory screen can be run against them.
"""
import hashlib
import struct
import sys
from pathlib import Path

PAGE = 2048
LIMIT = 64 << 20
# Stock lab-profile defaults (mkbootimg). Not measured live destinations.
DEFAULT_ADDRESSES = (0x10008000, 0x11000000, 0x10f00000, 0x10000100, 0x11f00000)


def pad(data, boundary):
    return data + bytes(-len(data) % boundary)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(image, kernel, ramdisk, dtb):
    require(PAGE <= len(image) < LIMIT, 'boot partition size')
    require(kernel[56:60] == b'ARMd' and ramdisk[:2] == b'\x1f\x8b', 'kernel/ramdisk magic')
    require(dtb[:8] == struct.pack('>II', 0xd00dfeed, len(dtb)), 'DTB magic/size')
    # The Rockchip packer emits a one-entry resource with a legacy SHA-1 field.
    resource = bytearray(1024)
    struct.pack_into('<4sHHBBBxI', resource, 0, b'RSCE', 0, 0, 1, 1, 1, 1)
    struct.pack_into('<4s220s32sIII', resource, 512, b'ENTR', b'rk-kernel.dtb',
                     hashlib.sha1(dtb).digest(), 20, 2, len(dtb))
    resource.extend(pad(dtb, 512))
    fields = struct.unpack_from('<9I', image, 8)
    kernel_addr, ramdisk_addr, second_addr = fields[1], fields[3], fields[5]
    tags_addr = fields[6]
    # Boot image header v2 is declared __attribute__((packed)) in AOSP bootimg.h, so its
    # extended block has no interior padding: recovery_dtbo_size(I)@1632,
    # recovery_dtbo_offset(Q)@1636, header_size(I)@1644, dtb_size(I)@1648, dtb_addr(Q)@1652.
    # '<IQIIQ' from 1632 lays those five fields out with no padding, which is the packed
    # form. A native-aligned C struct would instead put dtb_addr at 1656 and header_size at
    # 1648; such an image fails the header_size==1660 geometry check downstream rather than
    # being misread.
    _, _, _, _, dtb_addr = struct.unpack_from('<IQIIQ', image, 1632)
    header = bytearray(PAGE)
    struct.pack_into('<8s10I', header, 0, b'ANDROID!', len(kernel), kernel_addr,
                     len(ramdisk), ramdisk_addr, len(resource), second_addr,
                     tags_addr, PAGE, 2, 0)
    struct.pack_into('<16s512s', header, 48, b'NEXUS-LAB', b'rdinit=/init')
    struct.pack_into('<IQIIQ', header, 1632, 0, 0, 1660, len(dtb), dtb_addr)
    legacy = hashlib.sha1()
    offset = PAGE
    for name, payload in [('kernel', kernel), ('ramdisk', ramdisk), ('RSCE', resource),
                          ('recovery_dtbo', b''), ('DTB', dtb)]:
        legacy.update(payload)
        legacy.update(struct.pack('<I', len(payload)))
        end = offset + len(payload)
        require(memoryview(image)[offset:end] == payload, f'{name} bytes at {offset}')
        offset = (end + PAGE - 1) // PAGE * PAGE
        require(not any(image[end:offset]), f'{name} padding')
    header[576:596] = legacy.digest()
    require(image[:PAGE] == header, 'v2 header or image ID')
    require(len(image) == offset, 'trailing data or truncation')
    return offset, (kernel_addr, ramdisk_addr, second_addr, tags_addr, dtb_addr)


def describe(addresses):
    labels = ('kernel', 'ramdisk', 'second', 'tags', 'dtb')
    found = ', '.join(f'{name} {value:#010x}' for name, value in zip(labels, addresses))
    kind = 'stock lab defaults' if addresses == DEFAULT_ADDRESSES else 'declared'
    return f'{kind}: {found}'


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit('expected fixture, Image, ramdisk.cpio.gz, DTB')
    try:
        paths = list(map(Path, sys.argv[1:]))
        require(all(p.is_file() and 0 < p.stat().st_size < LIMIT for p in paths), 'input size')
        size, addresses = verify(*(p.read_bytes() for p in paths))
        print('Verified layout bytes:', size)
        print(describe(addresses))
        print('HOST ONLY: nominal load ranges may overlap; loader placement unverified')
    except (ValueError, OSError) as error:
        sys.exit(str(error))
