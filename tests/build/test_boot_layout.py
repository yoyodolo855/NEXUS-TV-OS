import hashlib
from pathlib import Path
import runpy
import struct
import unittest

verify = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/build/verify-boot-layout.py'))['verify']
memory = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/build/check-boot-memory.py'))


class LayoutTests(unittest.TestCase):
    def setUp(self):
        kernel = bytes(56) + b'ARMd' + bytes(4)
        ram = b'\x1f\x8btest'
        dt = bytes.fromhex('d00dfeed00000008')
        self.inputs = kernel, ram, dt
        image = self.image = bytearray(10240)
        image[:8] = b'ANDROID!'
        struct.pack_into('<9I', image, 8, 64, 0x10008000, 6, 0x11000000, 1536,
                         0x10f00000, 0x10000100, 2048, 2)
        image[48:57] = b'NEXUS-LAB'
        image[64:76] = b'rdinit=/init'
        struct.pack_into('<IIQ', image, 1644, 1660, 8, 0x11f00000)
        image[2048:2112] = kernel
        image[4096:4102] = ram
        image[6144:6160] = bytes.fromhex('52534345000000000101010001000000')
        image[6656:6673] = b'ENTRrk-kernel.dtb'
        image[6880:6900] = hashlib.sha1(dt).digest()
        struct.pack_into('<III', image, 6912, 20, 2, 8)
        image[7168:7176] = image[8192:8200] = dt
        data = (kernel, ram, image[6144:7680], b'', dt)
        image[576:596] = hashlib.sha1(b''.join(x + len(x).to_bytes(4, 'little') for x in data)).digest()

    def test_layout(self):
        size, addresses = verify(self.image, *self.inputs)
        self.assertEqual(size, 10240)
        self.assertEqual(addresses, (0x10008000, 0x11000000, 0x10f00000, 0x10000100, 0x11f00000))

    def test_relocated_addresses_are_declared_not_assumed(self):
        relocated = (0x14000000, 0x1a000000, 0x1b000000, 0x1c000000)
        image = self.image.copy()
        struct.pack_into('<I', image, 12, relocated[0])
        struct.pack_into('<I', image, 20, relocated[1])
        struct.pack_into('<I', image, 28, relocated[2])
        image[48:57] = b'NEXUS-LAB'
        data = (self.inputs[0], self.inputs[1], image[6144:7680], b'', self.inputs[2])
        image[576:596] = hashlib.sha1(
            b''.join(x + len(x).to_bytes(4, 'little') for x in data)).digest()
        # dtb_addr lives in the native-aligned extended block at 1652.
        struct.pack_into('<Q', image, 1652, relocated[3])
        size, addresses = verify(image, *self.inputs)
        self.assertEqual(size, 10240)
        self.assertEqual(addresses, (relocated[0], relocated[1], relocated[2], 0x10000100, relocated[3]))
        struct.pack_into('<QQQ', image, 2056, 0, 36831232, 10)
        self.assertEqual(memory['screen'](image)[0],
                         'ARM64 file=64 effective=36831232 text_offset=0x0')

    def test_effective_memory(self):
        struct.pack_into('<QQQ', self.image, 2056, 0, 36962304, 10)
        report = memory['screen'](self.image)
        self.assertIn('reference: kernel base fails 2 MiB alignment', report)
        self.assertIn('reference: kernel/staged image overlap: 10240 bytes', report)
        self.assertIn('literal: kernel/ramdisk overlap: 6 bytes', report)
        struct.pack_into('<Q', self.image, 2056, 0x80000)
        self.assertNotIn('reference: kernel base fails 2 MiB alignment', memory['screen'](self.image))

    def test_memory_rejects_unknowns(self):
        for offset, value in ((2056+8, 0), (2056+16, 1), (40, 3), (6144, 0), (8192, 0)):
            image = self.image.copy()
            struct.pack_into('<QQQ', image, 2056, 0, 36962304, 10)
            struct.pack_into('<I', image, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                memory['screen'](image)

    def test_copy_overlap_excludes_header_and_runtime_tail(self):
        check = memory['copy_overlap']
        self.assertEqual(check(0, 4096, 2048), 0)
        self.assertEqual(check(0, 4097, 2048), 1)
        self.assertEqual(check(8192, 8192, 2048), 4096)
        struct.pack_into('<QQQ', self.image, 2056, 0, 36962304, 10)
        self.assertIn('reference: kernel file copy overlap: 0 bytes', memory['screen'](self.image))

    def test_arm64_placement_limits(self):
        check = memory['conflicts']
        gib = 1 << 30
        regions = {'kernel': (gib + 2097152, 64), 'ramdisk': (33*gib - 1, 1)}
        self.assertEqual(check(regions, 0), [])
        regions['ramdisk'] = (33*gib - 1, 2)
        self.assertIn('kernel and initrd exceed aligned 32 GiB window', check(regions, 0))
        self.assertIn('DTB fails 8-byte alignment', check({'kernel': (0, 64), 'dtb': (65, 8)}, 0))

    def test_touching_ranges(self):
        check = memory['conflicts']
        self.assertEqual(check({'kernel': (0, 32), 'dtb': (32, 8)}, 0), [])
        with self.assertRaises(ValueError):
            check({'kernel': (0, 32), 'dtb': (2**64 - 1, 8)}, 0)

    def test_relocated_literal_is_clean_and_stock_is_blocked(self):
        def relocated(base):
            image = self.image.copy()
            struct.pack_into('<I', image, 12, base)
            struct.pack_into('<I', image, 20, 0x1a000000)
            struct.pack_into('<I', image, 28, 0x1b000000)
            struct.pack_into('<Q', image, 1652, 0x1c000000)
            struct.pack_into('<QQQ', image, 2056, 0, 36831232, 10)
            return image
        clean = memory['screen'](relocated(0x14000000))
        self.assertEqual([line for line in clean if line.startswith('literal:')], [])
        blocked = memory['screen'](relocated(0x10008000))
        self.assertIn('literal: kernel/stock CMA overlap: 8355840 bytes', blocked)

    def test_stock_memory_evidence(self):
        compare = memory['stock_conflicts']
        self.assertEqual(compare({'x': (0x200000, 0x8200000)}), [])
        self.assertEqual(compare({'x': (0x180000000 - 1, 1)}), [])
        for start, size in [(0x83fffff, 2), (0x8400000, 4096), (0xefffffff, 2),
                            (0x180000000, 1), (0x8000000, 0x2000000)]:
            with self.subTest(start=start):
                self.assertIn('x outside a single stock DT bank', compare({'x': (start, size)}))
        self.assertEqual(compare({'x': (0xfffffff, 1)}), [])
        self.assertEqual(compare({'x': (0xfffffff, 2)}), ['x/stock CMA overlap: 1 bytes'])
        struct.pack_into('<QQQ', self.image, 2056, 0, 36831232, 10)
        self.assertIn('literal: kernel/stock CMA overlap: 8355840 bytes', memory['screen'](self.image))

    def test_corruption(self):
        for offset in (0, 40, 576, 2048, 4096, 6144, 6656, 6880, 6912, 7168, 8192, 10239):
            damaged = self.image.copy()
            damaged[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                verify(damaged, *self.inputs)
        for damaged in (self.image[:-1], self.image + bytes(1)):
            with self.assertRaises(ValueError):
                verify(damaged, *self.inputs)
