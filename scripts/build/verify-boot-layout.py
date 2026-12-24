"""Validate a host-only v2/RSCE layout fixture against its exact source bytes."""
import hashlib
from pathlib import Path
import struct
import sys

PAGE = 2048
LIMIT = 64 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pad(data, size):
    return data + bytes(-len(data) % size)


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
    header = bytearray(PAGE)
    struct.pack_into('<8s10I', header, 0, b'ANDROID!', len(kernel), 0x10008000,
                     len(ramdisk), 0x11000000, len(resource), 0x10f00000,
                     0x10000100, PAGE, 2, 0)
    struct.pack_into('<16s512s', header, 48, b'NEXUS-LAB', b'rdinit=/init')
    struct.pack_into('<IQIIQ', header, 1632, 0, 0, 1660, len(dtb), 0x11f00000)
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
    return offset


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit('expected fixture, Image, ramdisk.cpio.gz, DTB')
    try:
        paths = list(map(Path, sys.argv[1:]))
        require(all(p.is_file() and 0 < p.stat().st_size < LIMIT for p in paths), 'input size')
        print('Verified layout bytes:', verify(*(p.read_bytes() for p in paths)))
        print('HOST ONLY: nominal load ranges may overlap; loader placement unverified')
    except (ValueError, OSError) as error:
        sys.exit(str(error))
