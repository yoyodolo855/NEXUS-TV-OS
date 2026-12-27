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


# Tokens the diagnostic command line must carry. `reboot=panic_warm` keeps the
# panic reset warm so the pstore record survives; see BOOT_LOG_CAPTURE.md.
REQUIRED_CMDLINE = ('console=', 'rdinit=/init', 'panic=', 'reboot=panic_warm')


def _cmdline(image):
    """Return the NUL-terminated command line stored at header offset 64."""
    end = image.find(b'\0', 64, 608)
    return image[64:end if end != -1 else 608]


def verify(image, kernel, ramdisk, dtb, second_dtb=None):
    """Rebuild the v2 fixture from its components and compare byte for byte.

    ``second_dtb`` is the tree the packer embedded in the Rockchip resource
    entry.  It is the same file as ``dtb`` in every profile except ``marker``,
    where the two copies are deliberately different trees so a boot can say
    which one the loader passed.
    """
    require(PAGE <= len(image) < LIMIT, 'boot partition size')
    require(kernel[56:60] == b'ARMd' and ramdisk[:2] == b'\x1f\x8b', 'kernel/ramdisk magic')
    require(dtb[:8] == struct.pack('>II', 0xd00dfeed, len(dtb)), 'DTB magic/size')
    second_dtb = dtb if second_dtb is None else second_dtb
    require(second_dtb[:8] == struct.pack('>II', 0xd00dfeed, len(second_dtb)),
            'second DTB magic/size')
    # The Rockchip packer emits a one-entry resource with a legacy SHA-1 field.
    resource = bytearray(1024)
    struct.pack_into('<4sHHBBBxI', resource, 0, b'RSCE', 0, 0, 1, 1, 1, 1)
    struct.pack_into('<4s220s32sIII', resource, 512, b'ENTR', b'rk-kernel.dtb',
                     hashlib.sha1(second_dtb).digest(), 20, 2, len(second_dtb))
    resource.extend(pad(second_dtb, 512))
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
    cmdline = _cmdline(image)
    struct.pack_into('<16s', header, 48, b'NEXUS-LAB')
    struct.pack_into(f'<{len(cmdline)}s', header, 64, cmdline)
    struct.pack_into('<IQIIQ', header, 1632, 0, 0, 1660, len(dtb), dtb_addr)
    text = cmdline.decode('ascii', 'replace')
    for token in REQUIRED_CMDLINE:
        require(token in text, f'command line is missing {token}')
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
    while token_at + 4 <= len(struct_block):
        token = struct.unpack_from('>I', struct_block, token_at)[0]
        if token == 4:                      # FDT_END ends the stream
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
    """Return the tag the lab packer wrote, or None for an unmarked tree.

    The packer (scripts/build/lab-tree-marker.sh) writes the tag into
    /reserved-memory/nexus-ramboot-marker/nexus,present.  A tree without that
    node is unmarked.  Raises when the payload is not an FDT or one tree carries
    the tag more than once, because then one copy would hold two answers.
    """
    parts = blob(data)
    if parts is None:
        raise ValueError('not an FDT')
    present = get_prop(parts, '/reserved-memory/nexus-ramboot-marker', 'nexus,present')
    if present is None:
        return None
    tags = [item for item in present.split(b'\0') if item]
    if len(tags) != 1:
        raise ValueError('nexus-ramboot-marker/nexus,present carries '
                         f'{len(tags)} values')
    return tags[0]


def compare_copies(first, second):
    """Return the line that says whether the two embedded copies differ.

    ``first`` and ``second`` are the tags from marker_parts(), or None for an
    unmarked tree.  The header DTB and the one Rockchip resource entry are both
    in-band copies, so comparing the two trees the packer wrote answers "which
    copy is which" without assuming anything about the boot.
    """
    if first is None and second is None:
        return 'DTB marker: neither copy is marked (stock tree)'
    if first is None or second is None:
        raise ValueError('one embedded copy carries the marker and the other does not')
    if first == second:
        raise ValueError(f'both embedded copies carry the same marker tag {first!r}')
    return f'DTB marker: header={first.decode()} second={second.decode()}'


if __name__ == '__main__':
    arguments = sys.argv[1:]
    second_path = None
    if '--second-dtb' in arguments:
        at = arguments.index('--second-dtb')
        second_path = arguments[at + 1]
        del arguments[at:at + 2]
    if len(arguments) != 4:
        sys.exit('expected fixture, Image, ramdisk.cpio.gz, DTB [--second-dtb DTB]')
    try:
        fixture, image, ramdisk, dtb = map(Path, arguments)
        second = None if second_path is None else Path(second_path)
        data = [p.read_bytes() for p in (fixture, image, ramdisk, dtb)]
        if second is not None:
            require(second.is_file() and 0 < second.stat().st_size < LIMIT, 'second DTB size')
            data.append(second.read_bytes())
            size, addresses = verify(*data)
        else:
            size, addresses = verify(*data)
        print('Verified layout bytes:', size)
        print(describe(addresses))
        if second is not None:
            header_tree = marker_parts(data[3])
            second_tree = marker_parts(data[4])
        else:
            # Both copies are the same file, so the marker answer is identical.
            header_tree = second_tree = marker_parts(data[3])
        print(compare_copies(header_tree, second_tree))
        print('HOST ONLY: nominal load ranges may overlap; loader placement unverified')
    except (ValueError, OSError) as error:
        sys.exit(str(error))
