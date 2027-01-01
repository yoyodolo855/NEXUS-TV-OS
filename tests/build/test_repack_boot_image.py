"""Tests for the boot-image repacker.

The repacker exists so that one component of a known-good image can be swapped and
the rest left provably untouched. That claim is only worth anything if the tool
reproduces an image exactly when nothing is swapped — which is what `--verify-roundtrip`
checks, and what these tests exercise on synthetic images.

The first version of the tool had the v1/v2 header fields at the wrong offsets and
produced a subtly wrong image; the round-trip caught seven differing bytes. The
offset tests below pin those fields so the mistake cannot come back.
"""
import hashlib
import importlib.util
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    'repack', ROOT / 'scripts/build/repack-boot-image.py')
repack = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(repack)

PAGE = 2048


def pad(n):
    return (n + PAGE - 1) // PAGE * PAGE


DTBO = b'\x1e\xab\xb7\xd7' + b'DTBO' * 40


def make_image(kernel=b'KERNEL' * 200, ramdisk=b'RAMDISK' * 150,
               second=b'SECOND' * 100, dtb=b'DTB' * 90, dtb_addr=0x10f00000,
               dtbo=b''):
    """A minimal but structurally faithful v2 boot image.

    ``dtbo`` defaults to empty because most fixtures do not need one. That default is
    what let a real bug live: with no dtbo the ``recovery_dtbo_offset`` field is zero
    and a repacker that copies it verbatim is never contradicted. Pass a dtbo to
    exercise the field, which is what ``DtboOffset`` below does.
    """
    header = bytearray(1660)
    header[0:8] = b'ANDROID!'
    struct.pack_into('<10I', header, 8,
                     len(kernel), 0x10008000,
                     len(ramdisk), 0x11000000,
                     len(second), 0x10f00000,
                     0x10000100, PAGE, 2, 0)
    header[48:64] = b'test-product'.ljust(16, b'\0')
    cmd = b'console=ttyFIQ0 rdinit=/init'
    header[64:64 + len(cmd)] = cmd
    sha = hashlib.sha1()
    for part in (kernel, ramdisk, second, dtbo, dtb):
        sha.update(part)
        sha.update(struct.pack('<I', len(part)))
    header[576:608] = sha.digest().ljust(32, b'\0')
    # Absolute file offset to the dtbo block, after the padded sections.
    dtbo_off = PAGE + pad(len(kernel)) + pad(len(ramdisk)) + pad(len(second))
    struct.pack_into('<IQI', header, 1632,
                     len(dtbo), dtbo_off if dtbo else 0, 1660)  # v1
    struct.pack_into('<IQ', header, 1648, len(dtb), dtb_addr)  # v2

    out = bytearray()
    out += bytes(header) + bytes(PAGE - len(header))
    for part in (kernel, ramdisk, second):
        out += part + bytes(pad(len(part)) - len(part))
    if dtbo:
        out += dtbo + bytes(pad(len(dtbo)) - len(dtbo))
    out += dtb + bytes(pad(len(dtb)) - len(dtb))
    out += bytes(PAGE)  # the trailing header copy page
    return bytes(out)


class DtboOffset(unittest.TestCase):
    """The dtbo is addressed by an absolute offset, so resizing a section moves it.

    Copying ``recovery_dtbo_offset`` from the base image is correct only when every
    replacement part is the same size. Every artifact the project actually flashed
    violated that: a 6.1 kernel is 3-5 MB larger than the stock 4.19 one, so the
    header kept naming the stock position, which by then contained zero padding. The
    loader was being handed an empty dtbo, and the round-trip check could not catch
    it because a round-trip does not move anything.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.base = self.dir / 'base.img'
        self.base.write_bytes(make_image(dtbo=DTBO))

    def test_the_offset_points_at_the_dtbo_in_the_untouched_image(self):
        h, _, _, _, v2 = repack.split(self.base.read_bytes())
        self.assertEqual(h.recovery_dtbo_size, len(DTBO))
        self.assertEqual(self.base.read_bytes()[h.recovery_dtbo_offset:
                                                h.recovery_dtbo_offset + 4], DTBO[:4])

    def test_a_larger_kernel_moves_the_offset_with_it(self):
        big = b'BIG' * 1000          # crosses several pages, like a real kernel swap
        kfile = self.dir / 'kernel.bin'
        kfile.write_bytes(big)
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--kernel', str(kfile)]), 0)

        data = out.read_bytes()
        h, _, _, _, _ = repack.split(data)
        expected = PAGE + pad(len(big)) + pad(len(b'RAMDISK' * 150)) \
            + pad(len(b'SECOND' * 100))
        self.assertEqual(h.recovery_dtbo_offset, expected,
                         'offset must be recomputed, not copied')
        self.assertEqual(data[h.recovery_dtbo_offset:
                              h.recovery_dtbo_offset + 4], DTBO[:4],
                         'the offset must name the real dtbo, not padding')
        self.assertNotEqual(data[h.recovery_dtbo_offset:
                                 h.recovery_dtbo_offset + 4], b'\0\0\0\0')

    def test_a_shrinking_kernel_also_moves_the_offset(self):
        small = b'k'
        kfile = self.dir / 'kernel.bin'
        kfile.write_bytes(small)
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--kernel', str(kfile)]), 0)
        data = out.read_bytes()
        h, _, _, _, _ = repack.split(data)
        self.assertEqual(h.recovery_dtbo_offset, PAGE + PAGE + pad(len(b'RAMDISK' * 150))
                         + pad(len(b'SECOND' * 100)))
        self.assertEqual(data[h.recovery_dtbo_offset:
                              h.recovery_dtbo_offset + 4], DTBO[:4])


class BootImageId(unittest.TestCase):
    """The header carries a SHA-1 id that the loader checks before booting.

    A real unit log showed U-Boot printing "Hash from header" (the stock id) and
    "Hash real" (the new payloads' digest), then "Failed to load android image".
    The repacker had the cmdline/id offsets shifted and never touched offset 576,
    so every image with a replaced kernel/ramdisk/DTB was rejected before the
    kernel ran. These tests pin the layout and the digest.
    """

    def expected_id(self, kernel, ramdisk, second, dtbo, dtb):
        sha = hashlib.sha1()
        for part in (kernel, ramdisk, second, dtbo, dtb):
            sha.update(part)
            sha.update(struct.pack('<I', len(part)))
        return sha.digest().ljust(32, b'\0')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.base = self.dir / 'base.img'
        self.base.write_bytes(make_image(dtbo=DTBO))

    def test_header_offsets_match_the_android_boot_image_header(self):
        h = repack.Header(self.base.read_bytes())
        self.assertEqual(len(h.cmdline), 512)
        self.assertEqual(len(h.id), 32)
        self.assertEqual(len(h.extra_cmdline), 1024)
        self.assertEqual(h.cmdline[:22], b'console=ttyFIQ0 rdinit')
        self.assertEqual(h.id[:20], self.expected_id(
            b'KERNEL' * 200, b'RAMDISK' * 150, b'SECOND' * 100, DTBO, b'DTB' * 90)[:20])
        self.assertEqual(h.id[20:], bytes(12))

    def test_swapping_the_kernel_updates_the_header_id(self):
        new_kernel = b'NEWKERNEL' * 250
        kfile = self.dir / 'kernel.bin'
        kfile.write_bytes(new_kernel)
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--kernel', str(kfile)]), 0)
        data = out.read_bytes()
        h, _, _, _, _ = repack.split(data)
        expected = self.expected_id(new_kernel, b'RAMDISK' * 150, b'SECOND' * 100,
                                    DTBO, b'DTB' * 90)
        self.assertEqual(data[576:608], expected)
        self.assertNotEqual(h.id, repack.Header(self.base.read_bytes()).id)

    def test_swapping_the_dtb_and_dropping_dtbo_updates_the_id(self):
        new_dtb = b'\xd0\x0d\xfe\xed' + b'N' * 5000
        f = self.dir / 'dtb.bin'
        f.write_bytes(new_dtb)
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--dtb', str(f), '--no-dtbo']), 0)
        data = out.read_bytes()
        expected = self.expected_id(b'KERNEL' * 200, b'RAMDISK' * 150,
                                    b'SECOND' * 100, b'', new_dtb)
        self.assertEqual(data[576:608], expected)


class DeviceTreeSections(unittest.TestCase):
    """The tree can live in `second` and in the v2 dtb block, and they must agree.

    On the unit both places held the same stock 4.19 tree, so an experiment that
    replaced only `second` could not prove which one the loader reads. ``--dtb``
    replaces the v2 block; ``--no-dtbo`` drops the overlay entirely, matching the
    stock `boot` image, which carries none.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.base = self.dir / 'base.img'
        self.base.write_bytes(make_image(dtbo=DTBO))

    def test_roundtrip_with_a_dtbo_is_still_byte_identical(self):
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--verify-roundtrip']), 0)
        self.assertEqual(out.read_bytes(), self.base.read_bytes())

    def test_replacing_the_dtb_updates_the_size_and_the_bytes(self):
        new_dtb = b'\xd0\x0d\xfe\xed' + b'N' * 5000
        f = self.dir / 'dtb.bin'
        f.write_bytes(new_dtb)
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--dtb', str(f)]), 0)
        data = out.read_bytes()
        h, _, _, _, _ = repack.split(data)
        self.assertEqual(h.dtb_size, len(new_dtb), 'dtb_size must follow the new tree')
        self.assertEqual(h.recovery_dtbo_offset,
                         PAGE + pad(len(b'KERNEL' * 200)) + pad(len(b'RAMDISK' * 150))
                         + pad(len(b'SECOND' * 100)))
        start = h.recovery_dtbo_offset + pad(len(DTBO))
        self.assertEqual(data[start:start + len(new_dtb)], new_dtb,
                         'the new tree must be where the header now points')

    def test_dropping_the_dtbo_zeroes_the_field_and_removes_the_block(self):
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out), '--no-dtbo']), 0)
        data = out.read_bytes()
        h, _, _, _, _ = repack.split(data)
        self.assertEqual(h.recovery_dtbo_size, 0)
        self.assertEqual(h.recovery_dtbo_offset, 0,
                         'a zero size must come with a zero offset')
        self.assertNotIn(DTBO[:8], data, 'the overlay must not survive')
        self.assertEqual(len(data), len(self.base.read_bytes()) - pad(len(DTBO)))


class HeaderOffsets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'base.img'
        self.path.write_bytes(make_image())

    def test_v1_and_v2_fields_are_read_from_the_right_offsets(self):
        h = repack.Header(self.path.read_bytes())
        self.assertEqual(h.page_size, PAGE)
        self.assertEqual(h.header_version, 2)
        self.assertEqual(h.header_size, 1660, 'header_size is at offset 1644')
        self.assertEqual(h.dtb_size, len(b'DTB' * 90), 'dtb_size is at offset 1648')
        self.assertEqual(h.dtb_addr, 0x10f00000, 'dtb_addr is at offset 1652')

    def test_a_boot_image_that_is_not_one_is_rejected(self):
        with self.assertRaises(ValueError):
            repack.Header(b'not an android image' * 100)


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.base = self.dir / 'base.img'
        self.base.write_bytes(make_image())

    def test_repacking_with_no_changes_is_byte_identical(self):
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out), '--verify-roundtrip']), 0)
        self.assertEqual(out.read_bytes(), self.base.read_bytes())

    def test_a_nonzero_padding_byte_is_caught(self):
        # The rebuild zeroes the unused space in the header page. If the source has
        # anything there, the rebuild cannot be identical and the tool must say so
        # rather than silently dropping it.
        tampered = bytearray(self.base.read_bytes())
        tampered[1700] = 0xFF          # inside the header page, past the header
        self.base.write_bytes(bytes(tampered))
        out = self.dir / 'out.img'
        self.assertNotEqual(repack.main([str(self.base), str(out), '--verify-roundtrip']), 0)

    def test_swapping_the_kernel_changes_only_the_kernel(self):
        new_kernel = b'NEWKERNEL' * 250
        kfile = self.dir / 'kernel.bin'
        kfile.write_bytes(new_kernel)
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out), '--kernel', str(kfile)]), 0)

        h0, k0, r0, s0, v2 = repack.split(self.base.read_bytes())
        h1, k1, r1, s1, v2b = repack.split(out.read_bytes())
        self.assertEqual(k1, new_kernel)
        self.assertEqual(h1.kernel_size, len(new_kernel))
        # Everything else must be untouched.
        self.assertEqual(r1, r0)
        self.assertEqual(s1, s0)
        self.assertEqual(v2b, v2)
        self.assertEqual(h1.ramdisk_addr, h0.ramdisk_addr)
        self.assertEqual(h1.second_addr, h0.second_addr)

    def test_padding_to_a_partition_size_is_zero_filled(self):
        out = self.dir / 'out.img'
        total = len(self.base.read_bytes()) + 3 * PAGE
        self.assertEqual(repack.main([str(self.base), str(out), '--pad-to', str(total)]), 0)
        data = out.read_bytes()
        self.assertEqual(len(data), total)
        self.assertEqual(data[len(self.base.read_bytes()):], bytes(3 * PAGE))

    def test_refusing_to_pad_smaller_than_the_image(self):
        out = self.dir / 'out.img'
        with self.assertRaises(SystemExit):
            repack.main([str(self.base), str(out), '--pad-to', '1024'])


class CommandLine(unittest.TestCase):
    def test_cli_reports_the_roundtrip_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'b.img'
            base.write_bytes(make_image())
            out = Path(tmp) / 'o.img'
            result = subprocess.run(
                [sys.executable, '-I', '-B',
                 str(ROOT / 'scripts/build/repack-boot-image.py'),
                 str(base), str(out), '--verify-roundtrip'],
                capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('ROUNDTRIP: PASS', result.stdout)


if __name__ == '__main__':
    unittest.main()


class CommandLineField(unittest.TestCase):
    """Appending keeps the stock parameters and is how diagnostics are enabled.

    netconsole is the case that motivated this: the stock recovery command line
    carries the console and init settings that must not be lost, so the diagnostic
    options have to be added after them rather than replacing them.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.base = self.dir / 'base.img'
        self.base.write_bytes(make_image())

    def test_appending_keeps_the_original_parameters(self):
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--append-cmdline', 'netconsole=6666@192.0.2.2/eth0,'
                                                          '6666@192.0.2.1/']), 0)
        h, _, _, _, _ = repack.split(out.read_bytes())
        line = h.cmdline.split(b'\0')[0]
        self.assertTrue(line.startswith(b'console=ttyFIQ0 rdinit=/init'),
                        'the original must survive intact')
        self.assertIn(b'netconsole=6666@192.0.2.2/eth0', line)
        self.assertLess(len(line), 512)

    def test_appending_leaves_everything_else_untouched(self):
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--append-cmdline', 'loglevel=8']), 0)
        h0, k0, r0, s0, v2 = repack.split(self.base.read_bytes())
        h1, k1, r1, s1, v2b = repack.split(out.read_bytes())
        self.assertEqual((k1, r1, s1, v2b), (k0, r0, s0, v2))
        self.assertEqual(h1.dtb_size, h0.dtb_size)
        self.assertEqual(h1.kernel_addr, h0.kernel_addr)

    def test_appending_recomputes_the_header_id(self):
        import hashlib
        out = self.dir / 'out.img'
        self.assertEqual(repack.main([str(self.base), str(out),
                                      '--append-cmdline', 'loglevel=8']), 0)
        data = out.read_bytes()
        sha = hashlib.sha1()
        for part in (b'KERNEL' * 200, b'RAMDISK' * 150, b'SECOND' * 100, b'', b'DTB' * 90):
            sha.update(part)
            sha.update(struct.pack('<I', len(part)))
        self.assertEqual(data[576:608], sha.digest().ljust(32, b'\0'))

    def test_a_line_that_would_overflow_is_refused(self):
        out = self.dir / 'out.img'
        with self.assertRaises(SystemExit):
            repack.main([str(self.base), str(out),
                         '--append-cmdline', 'x' * 500])
