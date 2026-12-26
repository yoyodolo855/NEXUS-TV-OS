"""Read back the header fields a `loader`-placement pack declared.

The pinned mkbootimg builds every address as base plus offsets and truncates the
sum for all but the DTB, so the `loader` placement's fields are derived
arithmetic, not literals. This re-parses them from the packed header and
requires the documented values, so a change to the offsets or to mkbootimg's
summing cannot pass silently.

Not a placement screen: docs/recovery/UBOOT_LOAD_PATH_AUDIT.md shows the stored
loader reads only sizes from this header. Use check-boot-memory.py for the
placement question.

Exit status: 0 = fields match, 1 = mismatch, 2 = invalid header.
"""
import struct
import sys

PAGE = 2048
# kernel, ramdisk, second, tags, dtb. The ramdisk and dtb values are
# ramdisk_addr_r and fdt_addr_r, the destinations the loader itself writes. The
# second value is what mkbootimg produces without a --second_offset (it
# accumulates the ramdisk and tags offsets and stays well below 2^32); the
# loader mallocs that component instead of using the field.
EXPECTED = (0x00a00000, 0x0a200000, 0x01900000, 0x00a00100, 0x0a100000)
KERNEL_ADDR_R = 0x00a80000
LABELS = ('kernel', 'ramdisk', 'second', 'tags', 'dtb')


def read(path):
    data = open(path, 'rb').read(PAGE)
    return fields(data)


def fields(data):
    if len(data) != PAGE or data[:8] != b'ANDROID!' or data[40:44] != struct.pack('<I', 2):
        raise ValueError('expected a v2 ANDROID! header page')
    # Header v2: kernel_size(8) kernel_addr(12) ramdisk_size(16) ramdisk_addr(20)
    # second_size(24) second_addr(28) tags_addr(32) page_size(36) version(40).
    # Note ramdisk_size sits between the two addresses.
    _, kernel_addr, _, ramdisk_addr, _, second_addr, tags_addr = \
        struct.unpack_from('<7I', data, 8)
    # The v2 extended block is packed (bootimg.h): dtb_addr(Q) at 1652.
    dtb_addr = struct.unpack_from('<Q', data, 1652)[0]
    return kernel_addr, ramdisk_addr, second_addr, tags_addr, dtb_addr


def main(path):
    try:
        declared = read(path)
    except (OSError, ValueError) as error:
        print(f'INVALID: {error}', file=sys.stderr)
        return 2
    for name, got, want in zip(LABELS, declared, EXPECTED):
        print(f'loader placement: {name} declared {got:#010x} expected {want:#010x}')
    if declared != EXPECTED:
        print('MISMATCH: the packed header does not carry the documented addresses',
              file=sys.stderr)
        return 1
    if declared[0] != KERNEL_ADDR_R & ~0x1fffff:
        print('MISMATCH: the kernel field is not round_down(kernel_addr_r, 2 MiB)',
              file=sys.stderr)
        return 1
    print('LOADER_HEADER_MATCH')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('expected layout.img')
    sys.exit(main(sys.argv[1]))
