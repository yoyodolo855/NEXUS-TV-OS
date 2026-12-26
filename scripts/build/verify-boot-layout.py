"""Rebuild an RK3566 Android v2 fixture's header from its components.

The declared load addresses are read from the header, not assumed: the stock
lab profile keeps the mkbootimg defaults (`0x10008000` etc.), the relocated
profile places components in the live main bank, and the loader profile declares
the addresses `boot_android` actually uses. Each set is echoed so the memory
screen can be run against it.
"""
import hashlib
import struct
import sys
from pathlib import Path

PAGE = 2048
LIMIT = 64 << 20
# Stock lab-profile defaults (mkbootimg). Not measured live destinations.
DEFAULT_ADDRESSES = (0x10008000, 0x11000000, 0x10f00000, 0x10000100, 0x11f00000)
# The loader profile declares the kernel destination as the environment value
# (kernel_addr_r=0x00a80000 rounded down to 0x00a00000), and repeats the
# ramdisk_addr_r/fdt_addr_r environment values the stock loader overwrites the
# other two fields with. None of these fields is applied by any path found in
# the stored loader, so matching the environment changes nothing at boot.
ENV_DESTINATIONS = {0: 'android_addr_r', 1: 'ramdisk_addr_r', 4: 'fdt_addr_r'}
LOADER_ADDRESSES = (0x00a00000, 0x0a200000, 0x0af00000, 0x00a00100, 0x0a100000)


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
    if addresses == DEFAULT_ADDRESSES:
        return f'stock lab defaults: {found}'
    note = f'declared: {found}'
    # Every address being the environment destination is a match to name; a
    # single coincidental address (a fixture with kernel 0x00a00000 alone) is not.
    repeats = [ENV_DESTINATIONS[index] for index in sorted(ENV_DESTINATIONS)
               if addresses[index] == LOADER_ADDRESSES[index]]
    if len(repeats) == len(ENV_DESTINATIONS):
        note += (' (kernel/ramdisk/dtb fields repeat the boot_android environment'
                 ' destinations android_addr_r/ramdisk_addr_r/fdt_addr_r;'
                 ' the stored loader applies none of these fields, it writes those'
                 ' destinations itself)')
    return note


def blob(data):
    """Return the structure and strings blocks of an FDT, or None.

    ``fdtget`` reports an offset, never a length.  The structure block carries
    an FDT_END and the strings block is sized from ``size_dt_strings``, so both
    are bounded even when the payload is a boot image rather than a bare blob.
    """
    if len(data) < 40:
        return None
    # (magic, totalsize, off_dt_struct, off_dt_strings, off_mem_rsvmap,
    #  version, last_comp_version, boot_cpuid_phys, size_dt_strings)
    magic, total, off_struct, off_strings, _, _, _, _, size_strings = struct.unpack_from(
        '>9I', data, 0)
    if magic != 0xd00dfeed or not 40 <= total <= len(data):
        return None
    if min(off_struct, off_strings) < 40 or max(off_struct, off_strings) >= total:
        return None
    if not 0 < size_strings <= total - off_strings:
        return None
    return {'struct': data[off_struct:off_strings],
            'strings': data[off_strings:off_strings + size_strings]}


def get_prop(parts, path, name):
    """Return ``name`` of ``path`` as bytes, or None when the property is absent.

    Raises when the blob is not FDT shaped or one blob carries the property
    twice, because then one tree would hold two answers.
    """
    if parts is None:
        raise ValueError('not an FDT')
    struct_block, strings = parts['struct'], parts['strings']

    def string_at(offset):
        if not 0 <= offset < len(strings):
            raise ValueError(f'property name offset {offset} outside the strings block')
        return strings[offset:strings.index(b'\0', offset)]

    want = [component for component in path.split('/') if component]
    # A path never names the root, so '/model' and '/chosen/env' share one rule:
    # the last component must be the node's own name and the components before
    # it the end of its ancestor chain.
    want = want or ['']
    found, stack, token_at = [], [], 0
    while True:
        if token_at + 4 > len(struct_block):
            raise ValueError('truncated FDT structure block')
        token = struct.unpack_from('>I', struct_block, token_at)[0]
        if token == 4:                      # FDT_END; what follows is 0 padding
            break
        token_at += 4
        if token == 1:                      # FDT_BEGIN_NODE
            end = struct_block.index(b'\0', token_at)
            stack.append(struct_block[token_at:end].decode('latin-1'))
            token_at = (end + 1 + 3) & ~3   # name and NUL, padded to 4 bytes
        elif token == 2:                    # FDT_END_NODE
            if not stack:
                raise ValueError('FDT_END_NODE before any node')
            stack.pop()
        elif token == 3:                    # FDT_PROP
            length, name_off = struct.unpack_from('>II', struct_block, token_at)
            token_at += 8
            if token_at + length > len(struct_block):
                raise ValueError('truncated FDT property')
            value = struct_block[token_at:token_at + length]
            token_at += length + (-length % 4)
            if not stack:
                raise ValueError('FDT property outside any node')
            found.append((stack.copy(), string_at(name_off), value))
        elif token != 9:                    # FDT_NOP
            raise ValueError(f'unexpected FDT structure token {token}')
    # Children keep their file order, so a path is matched against the tail of
    # the ancestor chain; the root's own name (usually empty) is not a path one.
    ancestors_wanted = want[:-1]

    def ancestors_match(at):
        ancestors = [level for level in at[:-1] if level]
        if len(ancestors_wanted) > len(ancestors):
            return False
        return all(level == wanted for level, wanted
                   in zip(ancestors[-len(ancestors_wanted):], ancestors_wanted))

    matches = [value for at, prop, value in found
               if at[-1] == want[-1] and prop == name.encode('latin-1')
               and ancestors_match(at)]
    if len(matches) > 1:
        raise ValueError(f'{path}/{name} appears {len(matches)} times in one tree')
    return matches[0] if matches else None


def marker_parts(data):
    """Return the reg and nexus,present bytes of the lab tree's marker node.

    Both are None when the node or the property is absent, which is the shape
    of an unmarked tree.  Raises when the blob itself is not an FDT, or when
    one compressed copy carries the tag twice.
    """
    parts = blob(data)
    if parts is None:
        raise ValueError('not an FDT')
    node = '/reserved-memory/nexus-ramboot-marker'
    property_ = get_prop(parts, node, 'nexus,present')
    if property_ is None:
        return None, None
    tags = [item for item in property_.split(b'\0') if item]
    if len(tags) != 1:
        raise ValueError(f'{node}/nexus,present carries {len(tags)} values')
    reg = get_prop(parts, node, 'reg')
    return (reg, tags[0]) if reg is not None else (None, tags[0])


def compare_copies(first, second):
    """Return the distinguishing line for the two embedded DTB copies.

    Both copies live in-band: the header DTB and the one Rockchip resource
    entry.  ``first``/``second`` are (reg bytes, tag) pairs or None for an
    unmarked tree.  A tree that carries no marker at all is the stock tree.
    """
    if first is None and second is None:
        return 'DTB check: one unmarked tree in both copies (stock)'
    if first is None or second is None:
        raise ValueError('one copy carries the marker and the other does not')
    if first[0] is None or second[0] is None:
        raise ValueError('a marker node has no reg property')
    if first[1] == second[1]:
        raise ValueError('both embedded copies carry the same tag')
    return (f'DTB marker: header={first[1].decode()}={first[0].hex()} '
            f'second={second[1].decode()}={second[0].hex()} differ')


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
