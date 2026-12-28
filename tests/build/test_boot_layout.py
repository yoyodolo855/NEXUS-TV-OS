import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import struct
import tempfile
import unittest

CMDLINE = b'console=ttyFIQ0,1500000n8 rdinit=/init panic=5 reboot=panic_warm'
verify = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/build/verify-boot-layout.py'))['verify']
memory = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/build/check-boot-memory.py'))
loader = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'scripts/build/verify-loader-placement.py'))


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
        image[64:64 + len(CMDLINE)] = CMDLINE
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

    def test_the_command_line_must_request_a_warm_panic_reset(self):
        # Without reboot=panic_warm an arm64 panic resets cold and the pstore
        # record of the run can be lost, which defeats the diagnostic init.
        for missing in (b'reboot=panic_warm', b'panic=5', b'rdinit=/init'):
            with self.subTest(missing=missing):
                image = bytearray(self.image)
                shortened = CMDLINE.replace(missing, b'').replace(b'  ', b' ').strip()
                image[64:608] = bytes(544)
                image[64:64 + len(shortened)] = shortened
                data = (self.inputs[0], self.inputs[1], image[6144:7680], b'', self.inputs[2])
                image[576:596] = hashlib.sha1(
                    b''.join(x + len(x).to_bytes(4, 'little') for x in data)).digest()
                with self.assertRaisesRegex(ValueError, 'command line is missing'):
                    verify(bytes(image), *self.inputs)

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
        # dtb_addr@1652 in the packed v2 extended block (bootimg.h is __attribute__((packed))).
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

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = memory['cli'](argv)
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def write_image(self, directory):
        """The fixture with a valid ARM64 header (36831232-byte effective image)."""
        image = self.image.copy()
        struct.pack_into('<QQQ', image, 2056, 0, 36831232, 10)
        path = Path(directory) / 'layout.img'
        path.write_bytes(image)
        return str(path)

    def screenshot(self, env=None):
        image = bytearray(self.image)
        struct.pack_into('<QQQ', image, 2056, 0, 36831232, 10)
        return memory['screen'](image, env)

    def test_env_hypothesis_is_clean_for_a_functioning_environment(self):
        # 2 MiB aligned kernel base, ramdisk and DTB in the live main bank.
        report = self.screenshot(['android_addr_r=0x03000000',
                                  'ramdisk_addr_r=0x0a200000',
                                  'fdt_addr_r=0x0a100000'])
        self.assertEqual(memory['env_issues'](report), [])
        self.assertIn('env: android_addr_r=0x03000000, ramdisk_addr_r=0x0a200000, '
                      'fdt_addr_r=0x0a100000', report)
        env = ['android_addr_r=0x03000000', 'ramdisk_addr_r=0x0a200000',
               'fdt_addr_r=0x0a100000']
        with tempfile.TemporaryDirectory() as directory:
            code, out, err = self.run_cli([self.write_image(directory),
                                           *sum((['--env-addr', item] for item in env), [])])
        self.assertEqual((code, err), (0, ''))
        self.assertIn('ENV PLACEMENT CLEAN', out)
        self.assertIn('information only, not placement', out)
        # The literal header addresses are still reported, demoted to information.
        self.assertIn('literal: kernel/stock CMA overlap: 8355840 bytes', out)

    def test_env_hypothesis_reports_overlaps(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_image(directory)
            code, out, _ = self.run_cli([path, '--env-addr', 'android_addr_r=0x10000000'])
            self.assertEqual(code, 1)
            self.assertIn('env: kernel/stock CMA overlap: 8388608 bytes', out)
            self.assertIn('BLOCKED', out)
            # A kernel placed over the loader's own DTB staging buffer is clobbered before
            # it runs; the env screen must reject it even though no STOCK_RESERVED tuple
            # and no bank edge is crossed.
            code, out, _ = self.run_cli([path, '--env-addr', 'android_addr_r=0x0a000000'])
            self.assertEqual(code, 1)
            self.assertIn('env: kernel/stock DTB staging overlap: 18432 bytes', out)
            code, out, _ = self.run_cli([path, '--env-addr', 'android_addr_r=0x0a200000'])
            self.assertEqual(code, 1)
            self.assertIn('env: kernel/stock ramdisk staging overlap: 823296 bytes', out)
            # Misaligned base and a ramdisk in the bank hole.
            code, out, _ = self.run_cli([path, '--env-addr', 'android_addr_r=0x20080000',
                                         '--env-addr', 'ramdisk_addr_r=0x8400000'])
            self.assertEqual(code, 1)
            self.assertIn('env: kernel base fails 2 MiB alignment', out)
            self.assertIn('env: ramdisk outside a single stock DT bank', out)
            code, out, _ = self.run_cli([path, '--env-addr', 'android_addr_r=0x3000000',
                                         '--env-addr', 'fdt_addr_r=0x0a100001'])
            self.assertEqual(code, 1)
            self.assertIn('env: DTB fails 8-byte alignment', out)
            # An overlapping ramdisk is the same helper, so it must match literal rules.
            code, out, _ = self.run_cli([path, '--env-addr', 'android_addr_r=0x3000000',
                                         '--env-addr', 'ramdisk_addr_r=0x2fffffe'])
            self.assertEqual(code, 1)
            self.assertIn('env: kernel/ramdisk overlap: 4 bytes', out)

    def test_env_hypothesis_requires_android_addr_r(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_image(directory)
            # No environment at all: the screen cannot answer for this board.
            code, out, err = self.run_cli([path])
            self.assertEqual(code, 1)
            self.assertIn('UNDETERMINED', out)
            self.assertIn('android_addr_r', out)
            self.assertNotIn('env:', out)
            self.assertNotIn('BLOCKED', out)
            # Supply without android_addr_r is invalid input, not a screen.
            code, out, err = self.run_cli([path, '--env-addr', 'ramdisk_addr_r=0x0a200000'])
            self.assertEqual((code, out), (2, ''))
            self.assertEqual(err, 'INVALID: missing required environment address: '
                                  'android_addr_r\n')
            # screen() enforces the same rule when called directly.
            with self.assertRaises(ValueError):
                self.screenshot(['fdt_addr_r=0x0a100000'])
            with self.assertRaises(ValueError):
                memory['check_env'](['ramdisk_addr_r=0x0a200000'])

    def test_env_malformed_values(self):
        cases = {
            'android_addr_r': 'not KEY=VALUE',
            'android_addr_r=': 'not a number',
            'android_addr_r=0x': 'not a number',
            'android_addr_r=0x1g': 'is not a valid hexadecimal number',
            'android_addr_r=1x0': 'is not a valid decimal number',
            'android_addr_r=0x1_4000_000': 'is not a number',
            'android_addr_r=1_0': 'is not a number',
            'android_addr_r=-1': 'unsigned address',
            'android_addr_r=0x100000000': 'outside',
            'android_addr_r=0': 'outside',
            'kernel_addr_r=0x03000000': 'unknown environment variable',
            'android_addr_r 0x03000000': 'not KEY=VALUE',
            'android_addr_r="0x03000000"': 'not a valid',
        }
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_image(directory)
            for item, message in cases.items():
                with self.subTest(item=item):
                    code, out, err = self.run_cli([path, '--env-addr', item])
                    self.assertEqual((code, out), (2, ''))
                    self.assertIn('INVALID', err)
                    self.assertIn(message, err)
            code, _, err = self.run_cli([path, '--env-addr', 'android_addr_r=0x03000000',
                                         '--env-addr', 'android_addr_r=0x04000000'])
            self.assertEqual(code, 2)
            self.assertIn('android_addr_r given more than once', err)
            code, _, err = self.run_cli([path, '--env-addr'])
            self.assertEqual(code, 2)
            self.assertIn('needs a value', err)

    def test_env_key_value_and_json_file_forms(self):
        env = {'android_addr_r': '0x03000000', 'ramdisk_addr_r': '0x0a200000',
               'fdt_addr_r': '0x0a100000'}
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_image(directory)
            spaced = [f'{name} =0x{int(value, 16):08x}' for name, value in env.items()]
            flag = self.run_cli([path, *sum((['--env-addr', x] for x in spaced), [])])
            comma = self.run_cli([path, '--env-addr', ','.join(f'{k}={v}' for k, v in env.items())])
            file = Path(directory) / 'env.json'
            file.write_text(json.dumps(env), encoding='utf-8')
            loaded = self.run_cli([path, '--env-file', str(file)])
            self.assertEqual(flag[0], 0)
            self.assertEqual(comma, flag)
            self.assertEqual(loaded, flag)
            # File and flags combine, and a repeated key is rejected, not silently won.
            self.assertEqual(self.run_cli([path, '--env-file', str(file),
                                           '--env-addr', 'android_addr_r=0x4000000'])[0], 2)
            # Decimal is accepted too.
            decimal = self.run_cli([path, '--env-addr', f'android_addr_r={0x3000000}'])
            self.assertEqual(decimal, self.run_cli([path, '--env-addr', 'android_addr_r=0x3000000']))
            for payload in ('[1, 2]', '{', '{"android_addr_r": 50331648}',
                            '{"android_addr_r": "0x03000000", "bogus": "0x1"}'):
                with self.subTest(payload=payload):
                    file.write_text(payload, encoding='utf-8')
                    code, _, err = self.run_cli([path, '--env-file', str(file)])
                    self.assertEqual(code, 2)
                    self.assertIn('INVALID', err)
            code, _, err = self.run_cli([path, '--env-file', str(Path(directory) / 'gone.json')])
            self.assertEqual(code, 2)
            self.assertIn('cannot read', err)

    def test_env_kernel_avoids_loader_staging_but_ramdisk_may_use_it(self):
        # The loader stages its DTB and ramdisk at 0x0a100000/0x0a200000; a kernel
        # over either buffer is clobbered, while the ramdisk may keep its address.
        report = self.screenshot(['android_addr_r=0x0a000000'])
        self.assertEqual(memory['env_issues'](report),
                         ['kernel/stock DTB staging overlap: 18432 bytes',
                          'kernel/stock ramdisk staging overlap: 823296 bytes'])
        report = self.screenshot(['android_addr_r=0x03000000',
                                  'ramdisk_addr_r=0x0a200000',
                                  'fdt_addr_r=0x0a100000'])
        self.assertEqual(memory['env_issues'](report), [])

    def test_env_regions_reuse_the_shared_helpers(self):
        # env_regions feeds conflicts()/stock_conflicts(); sizes come from the image.
        regions = memory['env_regions']({'android_addr_r': 0x3000000,
                                         'fdt_addr_r': 0x0a100000},
                                        {'kernel': 36962304, 'ramdisk': 6, 'dtb': 8})
        self.assertEqual(regions, {'kernel': (0x3000000, 36962304), 'dtb': (0x0a100000, 8)})
        self.assertEqual(memory['conflicts'](regions, 0), [])
        self.assertEqual(memory['stock_conflicts'](regions), [])
        parse = memory['parse_address']
        self.assertEqual(parse('a', '0x0a200000'), 0x0a200000)
        self.assertEqual(parse('a', '0X0A200000'), 0x0a200000)
        self.assertEqual(parse('a', str(0x3000000)), 0x3000000)
        self.assertEqual(parse('a', '0x3000000'), 0x3000000)

    def test_corruption(self):
        for offset in (0, 40, 576, 2048, 4096, 6144, 6656, 6880, 6912, 7168, 8192, 10239):
            damaged = self.image.copy()
            damaged[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                verify(damaged, *self.inputs)
        for damaged in (self.image[:-1], self.image + bytes(1)):
            with self.assertRaises(ValueError):
                verify(damaged, *self.inputs)


class LoaderPlacementTests(unittest.TestCase):
    """The header readback must fail closed on the fields it documents."""

    def image(self, fields=None, dtb=None):
        image = bytearray(2048)
        image[:8] = b'ANDROID!'
        fields = fields or loader['EXPECTED']
        struct.pack_into('<I', image, 12, fields[0])          # kernel_addr
        struct.pack_into('<I', image, 20, fields[1])          # ramdisk_addr (size at 16)
        struct.pack_into('<I', image, 28, fields[2])          # second_addr (size at 24)
        struct.pack_into('<I', image, 32, fields[3])          # tags_addr
        struct.pack_into('<I', image, 36, 2048)               # page_size
        struct.pack_into('<I', image, 40, 2)                  # header_version
        struct.pack_into('<IQIIQ', image, 1632, 0, 0, 1660, 8,
                         fields[4] if dtb is None else dtb)
        return bytes(image)

    def test_documented_fields_match(self):
        self.assertEqual(loader['fields'](self.image()), loader['EXPECTED'])
        # The ramdisk address sits between the sizes. A reader that assumes the
        # four addresses are adjacent misreads every field but the kernel, so
        # these positions are pinned: the ramdisk and DTB repeat the environment
        # destinations, and second keeps the mkbootimg default rather than the
        # requested 0x09f00000, which no base+offset sum here can express.
        self.assertEqual(loader['EXPECTED'][1], 0x0a200000)
        self.assertEqual(loader['EXPECTED'][4], 0x0a100000)
        self.assertNotEqual(loader['EXPECTED'][2], 0x09f00000)

    def test_kernel_field_is_the_rounded_environment_address(self):
        self.assertEqual(loader['EXPECTED'][0], loader['KERNEL_ADDR_R'] & ~0x1fffff)

    def test_component_addresses_are_read_in_place(self):
        for index in (1, 2, 3):
            image = self.image(fields=self.shifted(index))
            self.assertEqual(loader['fields'](image)[index], loader['EXPECTED'][index] ^ 0x1000)
        image = self.image(dtb=loader['EXPECTED'][4] ^ 0x1000)
        self.assertEqual(loader['fields'](image)[4], loader['EXPECTED'][4] ^ 0x1000)

    def shifted(self, index):
        fields = list(loader['EXPECTED'])
        fields[index] ^= 0x1000
        return fields

    def test_main_rejects_every_single_field_change(self):
        for index in range(5):
            fields = list(loader['EXPECTED'])
            fields[index] ^= 0x1000
            image = self.image(fields)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'layout.img'
                path.write_bytes(image)
                self.assertEqual(loader['main'](str(path)), 1, index)

    def test_main_rejects_an_invalid_header(self):
        for broken in (bytes(2048), self.image()[:2047], b'NOPE' + self.image()[4:]):
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'layout.img'
                path.write_bytes(broken)
                self.assertEqual(loader['main'](str(path)), 2)
