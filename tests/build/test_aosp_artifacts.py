"""Tests for the AOSP artifact check.

The check exists because "exit 0" is not "produced something bootable". Its own
failure modes are the usual two: passing a stub file, or failing a real one. Both are
pinned, using synthetic images whose magic bytes are written deliberately.
"""
import importlib.util
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    'artifacts', ROOT / 'scripts/build/check-aosp-artifacts.py')
artifacts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(artifacts)


def make(path: Path, kind: str, size: int):
    """Write a file of `size` bytes carrying the magic for `kind`."""
    data = bytearray(size)
    if kind == 'android':
        data[:8] = b'ANDROID!'
    elif kind == 'sparse':
        struct.pack_into('<I', data, 0, 0xED26FF3A)
    elif kind == 'ext4':
        struct.pack_into('<H', data, 0x438, 0xEF53)
    elif kind == 'gzip':
        data[:2] = b'\x1f\x8b'
    elif kind == 'lz4':
        data[:4] = b'\x04\x22\x4d\x18'
    elif kind == 'garbage':
        data[:8] = b'NOTMAGIC'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(data))


class Identify(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_magics_are_recognised(self):
        cases = [
            ('android', 'android boot image'),
            ('sparse', 'android sparse image'),
            ('ext4', 'ext4 filesystem'),
        ]
        for kind, expected in cases:
            with self.subTest(kind=kind):
                p = self.dir / f'{kind}.img'
                make(p, kind, 4096)
                self.assertEqual(artifacts.identify(p), expected)

    def test_archive_containers_are_recognised(self):
        # A ramdisk is a compressed cpio archive; all of these shapes appear in
        # real AOSP builds, so the checker must not assume one.
        for kind, expected in [('gzip', 'gzip-compressed archive'), ('lz4', 'lz4 frame')]:
            with self.subTest(kind=kind):
                p = self.dir / f'r-{kind}.bin'
                make(p, kind, 4096)
                self.assertEqual(artifacts.identify(p), expected)

    def test_garbage_is_not_recognised(self):
        p = self.dir / 'g.img'
        make(p, 'garbage', 4096)
        self.assertIsNone(artifacts.identify(p))

    def test_a_short_file_does_not_crash(self):
        p = self.dir / 'tiny.img'
        p.write_bytes(b'ANDROID!')
        self.assertEqual(artifacts.identify(p), 'android boot image')


class Veredict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.product = Path(self.tmp.name)

    def complete(self):
        make(self.product / 'system.img', 'sparse', 40 * 1024 * 1024)
        make(self.product / 'boot.img', 'android', 12 * 1024 * 1024)
        make(self.product / 'ramdisk.img', 'gzip', 512 * 1024)
        make(self.product / 'userdata.img', 'ext4', 2 * 1024 * 1024)

    def test_a_complete_set_passes(self):
        self.complete()
        problems, _ = artifacts.check(self.product)
        self.assertEqual(problems, [])
        self.assertEqual(artifacts.main([str(self.product)]), 0)

    def test_a_missing_image_fails(self):
        self.complete()
        (self.product / 'boot.img').unlink()
        problems, _ = artifacts.check(self.product)
        self.assertTrue(any('boot.img' in p for p in problems))
        self.assertEqual(artifacts.main([str(self.product)]), 1)

    def test_a_stub_image_fails_even_with_the_right_magic(self):
        self.complete()
        # right magic, far too small: the shape of a failed step that wrote nothing
        make(self.product / 'system.img', 'sparse', 1024)
        problems, _ = artifacts.check(self.product)
        self.assertTrue(any('system.img' in p and 'expected at least' in p for p in problems))

    def test_an_unrecognised_image_fails(self):
        self.complete()
        make(self.product / 'boot.img', 'garbage', 12 * 1024 * 1024)
        problems, _ = artifacts.check(self.product)
        self.assertTrue(any('boot.img' in p and 'unrecognised' in p for p in problems))

    def test_missing_dir_is_a_usage_error(self):
        self.assertEqual(artifacts.main([str(self.product / 'nope')]), 2)
        self.assertEqual(artifacts.main([]), 2)


class CommandLine(unittest.TestCase):
    def test_cli_reports_a_verdict_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            product = Path(tmp)
            make(product / 'system.img', 'sparse', 40 * 1024 * 1024)
            make(product / 'boot.img', 'android', 12 * 1024 * 1024)
            make(product / 'ramdisk.img', 'gzip', 512 * 1024)
            make(product / 'userdata.img', 'ext4', 2 * 1024 * 1024)
            result = subprocess.run(
                [sys.executable, '-I', '-B',
                 str(ROOT / 'scripts/build/check-aosp-artifacts.py'), tmp],
                capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('ARTIFACTS: PASS', result.stdout)
            self.assertIn('not booted', result.stdout)


if __name__ == '__main__':
    unittest.main()
