import hashlib
from pathlib import Path
import runpy
import struct
import unittest

verify = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/build/verify-boot-layout.py'))['verify']


class LayoutTests(unittest.TestCase):
    def setUp(self):
        kernel = bytes(56) + b'ARMd'
        ram = b'\x1f\x8btest'
        dt = bytes.fromhex('d00dfeed00000008')
        self.inputs = kernel, ram, dt
        image = self.image = bytearray(10240)
        image[:8] = b'ANDROID!'
        struct.pack_into('<9I', image, 8, 60, 0x10008000, 6, 0x11000000, 1536,
                         0x10f00000, 0x10000100, 2048, 2)
        image[48:57] = b'NEXUS-LAB'
        image[64:76] = b'rdinit=/init'
        struct.pack_into('<IIQ', image, 1644, 1660, 8, 0x11f00000)
        image[2048:2108] = kernel
        image[4096:4102] = ram
        image[6144:6160] = bytes.fromhex('52534345000000000101010001000000')
        image[6656:6673] = b'ENTRrk-kernel.dtb'
        image[6880:6900] = hashlib.sha1(dt).digest()
        struct.pack_into('<III', image, 6912, 20, 2, 8)
        image[7168:7176] = image[8192:8200] = dt
        data = (kernel, ram, image[6144:7680], b'', dt)
        image[576:596] = hashlib.sha1(b''.join(x + len(x).to_bytes(4, 'little') for x in data)).digest()

    def test_layout(self):
        self.assertEqual(verify(self.image, *self.inputs), 10240)

    def test_corruption(self):
        for offset in (0, 40, 576, 2048, 4096, 6144, 6656, 6880, 6912, 7168, 8192, 10239):
            damaged = self.image.copy()
            damaged[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                verify(damaged, *self.inputs)
        for damaged in (self.image[:-1], self.image + bytes(1)):
            with self.assertRaises(ValueError):
                verify(damaged, *self.inputs)
