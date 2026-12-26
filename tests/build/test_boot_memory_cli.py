"""Argument and environment contract of scripts/build/check-boot-memory.py.

tests/build/test_boot_layout.py builds v2 fixtures and checks the screen
arithmetic. This file drives the command surface that decides whether a
placement is UNDETERMINED, CLEAN or BLOCKED:

  * the exit status and the one-word verdict for each outcome;
  * that a missing ``android_addr_r`` is UNDETERMINED, never CLEAN;
  * that ``--env-file`` values and ``--env-addr`` flags must agree, so a stale
    file cannot silently decide the kernel address (that disagreement is what
    made the loader question expensive in the first place);
  * that undecidable input (bad image, bad environment, bad arguments) is
    exit 2 with an INVALID line and no traceback.

Plain ``unittest``, temporary directories only, no device.
"""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/build/check-boot-memory.py'
memory = runpy.run_path(str(SCRIPT))

PAGE = 2048
SPAN = 2 << 20
# Main bank, clear of every modelled reservation (CMA 0x10000000, ramoops
# 0x110000, drm-logo 0xedf00000, drm-lut 0xeff00000), of the loader's DTB and
# ramdisk staging buffers at 0x0a100000 and 0x0a200000, and of the next bank
# boundary at 0x0a100000.
CLEAN = {'android_addr_r': '0x03000000', 'ramdisk_addr_r': '0x0a200000',
         'fdt_addr_r': '0x0a100000'}


def image(kernel_size=64, ramdisk_size=6, span=SPAN):
    """A minimal valid v2 fixture: ARM64 Image, gzip ramdisk, one RSCE, DTB.

    ``span`` is the declared effective Image size, so a small file can still
    place the kernel over a reservation when the screen runs.
    """
    kernel = bytes(56) + b'ARMd' + bytes(kernel_size - 60)
    ramdisk = b'\x1f\x8b' + bytes(ramdisk_size - 2)
    dtb = struct.pack('>II', 0xd00dfeed, 8)
    data = bytearray(5 * PAGE)
    data[:8] = b'ANDROID!'
    struct.pack_into('<9I', data, 8, kernel_size, 0x10008000, ramdisk_size, 0x11000000,
                     1024, 0x10f00000, 0x10000100, PAGE, 2)
    data[48:57] = b'NEXUS-LAB'
    struct.pack_into('<IQIIQ', data, 1632, 0, 0, 1660, len(dtb), 0x11f00000)
    data[PAGE:PAGE + kernel_size] = kernel
    struct.pack_into('<QQQ', data, PAGE + 8, 0, span, 10)
    data[2 * PAGE:2 * PAGE + ramdisk_size] = ramdisk
    data[3 * PAGE:3 * PAGE + 4] = b'RSCE'
    data[4 * PAGE:4 * PAGE + len(dtb)] = dtb
    return bytes(data)


def verdict(lines):
    for word in ('UNDETERMINED', 'BLOCKED', 'ENV PLACEMENT CLEAN'):
        if any(line.startswith(word) for line in lines):
            return word
    return None


class MemoryCliTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='nexus-memory-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.image = self.root / 'layout.img'
        self.image.write_bytes(image())

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = memory['cli']([str(a) for a in args])
        return status, out.getvalue(), err.getvalue()

    def env_file(self, name, document):
        path = self.root / name
        path.write_text(document if isinstance(document, str) else json.dumps(document))
        return path

    def assert_verdict(self, args, status, word):
        code, out, err = self.run_cli(*args)
        self.assertEqual(code, status, out + err)
        self.assertEqual(verdict(out.splitlines()), word, out)
        self.assertNotIn('Traceback', err)
        return out, err

    def test_no_environment_is_undetermined_never_clean(self):
        out, _ = self.assert_verdict([self.image], 1, 'UNDETERMINED')
        self.assertIn('--env-addr android_addr_r=0x', out)
        self.assertNotIn('env:', out)
        self.assertIn('literal:', out)
        self.assertIn('reference:', out)

    def test_clean_environment(self):
        args = [self.image]
        for key, value in CLEAN.items():
            args += ['--env-addr', f'{key}={value}']
        out, _ = self.assert_verdict(args, 0, 'ENV PLACEMENT CLEAN')
        for key, value in CLEAN.items():
            self.assertIn(f'{key}={int(value, 16):#010x}', out)
        # Partial supply still clears: only keyed variables are screened.
        self.assert_verdict([self.image, '--env-addr', 'android_addr_r=0x03000000'],
                            0, 'ENV PLACEMENT CLEAN')

    def test_environment_conflicts_block(self):
        # CMA at 0x10000000 is 8 MiB; a kernel at 0x0ff00000 overlaps it. A
        # misaligned kernel base is blocked on alignment alone.
        cases = {'android_addr_r=0x0ff00000': 'CMA overlap',
                 'android_addr_r=0x03000001': '2 MiB alignment'}
        for entry, reason in cases.items():
            with self.subTest(entry=entry):
                out, _ = self.assert_verdict([self.image, '--env-addr', entry], 1, 'BLOCKED')
                self.assertIn(reason, '\n'.join(line for line in out.splitlines()
                                                if line.startswith('env: ')))

    def test_kernel_over_loader_staging_blocks(self):
        # The loader stages the DTB and the ramdisk at 0x0a100000 and 0x0a200000;
        # a kernel over either buffer is clobbered before it runs.
        for address, label in ((0x0a100000, 'DTB staging'), (0x0a280000, 'ramdisk staging')):
            with self.subTest(address=address):
                out, _ = self.assert_verdict(
                    [self.image, '--env-addr', f'android_addr_r={address:#x}'], 1, 'BLOCKED')
                self.assertIn(label, '\n'.join(line for line in out.splitlines()
                                               if line.startswith('env: ')))

    def test_ramdisk_inside_the_kernel_blocks(self):
        out, _ = self.assert_verdict([self.image, '--env-addr',
                                      'android_addr_r=0x03000000,ramdisk_addr_r=0x03000010'],
                                     1, 'BLOCKED')
        self.assertIn('kernel/ramdisk overlap', out)

    def test_file_and_flag_must_agree(self):
        path = self.env_file('env.json', CLEAN)
        self.assert_verdict([self.image, '--env-file', path], 0, 'ENV PLACEMENT CLEAN')
        # Repeating a key from the file (same or different value) is an error,
        # never a silent choice between two sources.
        for value in (CLEAN['android_addr_r'], '0x04000000'):
            with self.subTest(value=value):
                _, err = self.assert_verdict([self.image, '--env-file', path, '--env-addr',
                                              f'android_addr_r={value}'], 2, None)
                self.assertIn('INVALID:', err)
                self.assertIn('android_addr_r', err)

    def test_file_supplies_keys_the_flags_leave_out(self):
        path = self.env_file('partial.json', {'ramdisk_addr_r': CLEAN['ramdisk_addr_r']})
        self.assert_verdict([self.image, '--env-file', path, '--env-addr',
                             'android_addr_r=0x03000000,fdt_addr_r=0x0a100000'],
                            0, 'ENV PLACEMENT CLEAN')

    def test_missing_android_addr_r_is_invalid(self):
        _, err = self.assert_verdict([self.image, '--env-addr',
                                      'ramdisk_addr_r=0x08000000'], 2, None)
        self.assertIn('missing required environment address: android_addr_r', err)

    def test_bad_environment_is_invalid(self):
        for entry in ('android_addr_r', 'android_addr_r=', 'android_addr_r=0x',
                      'android_addr_r=0x100000000', 'android_addr_r=1_0',
                      'android_addr_r=-1', 'android_addr_r=0x03000000 0x04000000',
                      'kernel_addr_r=0x03000000',
                      'android_addr_r=0x03000000,android_addr_r=0x04000000',
                      'android_addr_r 0x03000000'):
            with self.subTest(entry=entry):
                _, err = self.assert_verdict([self.image, '--env-addr', entry], 2, None)
                self.assertIn('INVALID:', err)
                self.assertNotIn('Traceback', err)

    def test_bad_environment_file_is_invalid(self):
        cases = {'not.json': '{"android_addr_r": }', 'list.json': '[]',
                 'number.json': '{"android_addr_r": 50331648}',
                 'key.json': '{"kernel_addr_r": "0x03000000"}',
                 'missing.json': None}
        for name, text in cases.items():
            path = self.root / name
            if text is not None:
                path.write_text(text)
            with self.subTest(name=name):
                _, err = self.assert_verdict([self.image, '--env-file', path], 2, None)
                self.assertIn('INVALID:', err)
                self.assertNotIn('Traceback', err)

    def test_decimal_addresses_are_accepted(self):
        out, _ = self.assert_verdict([self.image, '--env-addr',
                                      f'android_addr_r={0x03000000}'], 0, 'ENV PLACEMENT CLEAN')
        self.assertIn('android_addr_r=0x03000000', out)

    def test_bad_arguments_are_invalid(self):
        for args in ([], ['--env-addr'], ['--env-file'],
                     [self.image, '--bogus'], [self.image, str(self.image)],
                     [self.image, '--env-addr', 'android_addr_r=0x03000000', 'extra']):
            with self.subTest(args=args):
                code, out, err = self.run_cli(*args)
                self.assertEqual(code, 2, out + err)
                self.assertIn('usage: check-boot-memory.py', err)
                self.assertEqual(out, '')

    def test_bad_image_is_invalid_without_traceback(self):
        # A trailing page is padding, not corruption: verify-boot-layout accepts
        # it too, so it is not in this list.
        for bad in (b'', b'ANDROID!', image()[:PAGE - 1], image()[:-1],
                    image()[:4 * PAGE]):
            with self.subTest(size=len(bad)):
                self.image.write_bytes(bad)
                _, err = self.assert_verdict([self.image, '--env-addr',
                                              'android_addr_r=0x03000000'], 2, None)
                self.assertIn('INVALID:', err)
        self.image.unlink()
        _, err = self.assert_verdict([self.image], 2, None)
        self.assertIn('INVALID:', err)


class MemoryEntryTest(unittest.TestCase):
    """Run the script the way a person does, so the exit path is covered."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='nexus-memory-')
        self.addCleanup(temp.cleanup)
        self.image = Path(temp.name) / 'layout.img'
        self.image.write_bytes(image())

    def run_script(self, *args):
        return subprocess.run([sys.executable, '-I', '-B', str(SCRIPT),
                               *(str(a) for a in args)],
                              capture_output=True, text=True, timeout=20)

    def test_exit_status_matches_verdict(self):
        for args, expected in (((), 1),
                               (('--env-addr', 'android_addr_r=0x03000000'), 0),
                               (('--env-addr', 'android_addr_r=0x0ff00000'), 1)):
            with self.subTest(args=args):
                result = self.run_script(self.image, *args)
                self.assertEqual(result.stderr, '', result.stderr)
                self.assertEqual(result.returncode, expected, result.stdout)

    def test_no_arguments_prints_usage(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertIn('usage: check-boot-memory.py', result.stderr)


if __name__ == '__main__':
    unittest.main()
