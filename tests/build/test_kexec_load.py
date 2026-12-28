#!/usr/bin/env python3
"""Tests for device/nexus/rk3566_x88pro/diagnostic/kexec-load.c.

The C file is compiled as a host binary with -DKEXEC_LOAD_HOST, which omits the
kernel ABI include and lets the argument parser, input validation and segment
planner run without aarch64 or any syscall. The tests exercise the CLI surface
the diagnostic initramfs would expose: parsing, refusals, and the dry-run plan.

No device and no aarch64 toolchain required.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'device/nexus/rk3566_x88pro/diagnostic/kexec-load.c'

# Exit codes mirrored from the C enum.
OK = 0
RUNTIME = 1
USAGE = 2
REFUSED = 3


def build(binary, cc):
    result = subprocess.run(
        [cc, '-Os', '-Wall', '-Wextra', '-Werror', '-std=c11',
         '-DKEXEC_LOAD_HOST', '-o', str(binary), str(SRC)],
        capture_output=True, text=True)
    if result.returncode:
        # Surface the compiler's own message; a bare CalledProcessError hides
        # which warning tripped -Werror on a given toolchain.
        raise AssertionError(
            f'{cc} failed on {SRC.name} (exit {result.returncode}):\n'
            f'{result.stderr or result.stdout}')


def cc_available():
    return shutil.which('cc') is not None


@unittest.skipUnless(cc_available(), 'no host C compiler')
class KexecLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.bin = cls.dir / 'kexec-load'
        build(cls.bin, 'cc')
        cls.kernel = cls.dir / 'Image'
        cls.kernel.write_bytes(b'\x00' * 4096)
        cls.initrd = cls.dir / 'initrd.cpio.gz'
        cls.initrd.write_bytes(b'\x00' * 1024)
        cls.dtb = cls.dir / 'board.dtb'
        cls.dtb.write_bytes(b'\xd0\x0d\xfe\xed' + b'\x00' * 60)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def invoke(self, *args):
        return subprocess.run([str(self.bin), *map(str, args)],
                              capture_output=True, text=True, check=False)

    # ---- parsing / usage -------------------------------------------------
    def test_help(self):
        for flag in ('--help', '-h'):
            with self.subTest(flag=flag):
                r = self.invoke(flag)
                self.assertEqual(r.returncode, OK)
                self.assertIn('usage:', r.stderr)
                self.assertIn('--kernel', r.stderr)

    def test_no_arguments_is_usage_error(self):
        r = self.invoke()
        self.assertEqual(r.returncode, USAGE)
        self.assertIn('--kernel is required', r.stderr)

    def test_kernel_requires_value(self):
        r = self.invoke('--kernel')
        self.assertEqual(r.returncode, USAGE)
        self.assertIn('--kernel needs a path', r.stderr)

    def test_unknown_argument(self):
        r = self.invoke('--kernel', self.kernel, '--frobnicate')
        self.assertEqual(r.returncode, USAGE)
        self.assertIn('unknown argument', r.stderr)

    def test_duplicate_option_rejected(self):
        for opt, val in (('--kernel', self.kernel),
                         ('--initrd', self.initrd),
                         ('--dtb', self.dtb),
                         ('--cmdline', 'x')):
            with self.subTest(opt=opt):
                r = self.invoke('--kernel', self.kernel, opt, val, opt, val)
                self.assertEqual(r.returncode, USAGE)
                self.assertIn('given twice', r.stderr)

    def test_equals_form_accepted(self):
        r = self.invoke('--kernel=' + str(self.kernel),
                     '--initrd=' + str(self.initrd))
        self.assertEqual(r.returncode, OK, r.stderr)
        self.assertIn('segments = 2', r.stdout)

    def test_empty_cmdline_value_accepted(self):
        r = self.invoke('--kernel', self.kernel, '--cmdline', '')
        self.assertEqual(r.returncode, OK, r.stderr)
        self.assertIn('cmdline= \n', r.stdout)

    # ---- input refusals --------------------------------------------------
    def test_missing_kernel_file_refused(self):
        r = self.invoke('--kernel', self.dir / 'nope')
        self.assertEqual(r.returncode, REFUSED)
        self.assertIn('cannot open read-only', r.stderr)

    def test_directory_is_not_a_regular_file(self):
        r = self.invoke('--kernel', self.dir)
        self.assertEqual(r.returncode, REFUSED)
        self.assertIn('not a regular file', r.stderr)

    def test_empty_kernel_refused(self):
        empty = self.dir / 'empty'
        empty.write_bytes(b'')
        r = self.invoke('--kernel', empty)
        self.assertEqual(r.returncode, REFUSED)
        self.assertIn('empty kernel', r.stderr)

    def test_oversize_file_refused(self):
        big = self.dir / 'big'
        with open(big, 'wb') as f:
            f.truncate(64 * 1024 * 1024 + 1)
        r = self.invoke('--kernel', big)
        self.assertEqual(r.returncode, REFUSED)
        self.assertIn('64 MiB cap', r.stderr)

    def test_symlink_kernel_refused(self):
        # O_NOFOLLOW makes a symlink itself the failed open target.
        link = self.dir / 'link'
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(self.kernel)
        r = self.invoke('--kernel', link)
        self.assertEqual(r.returncode, REFUSED)
        self.assertIn('cannot open read-only', r.stderr)

    def test_empty_initrd_optional_and_ok(self):
        empty = self.dir / 'empty-initrd'
        empty.write_bytes(b'')
        r = self.invoke('--kernel', self.kernel, '--initrd', empty)
        self.assertEqual(r.returncode, OK, r.stderr)
        # Zero-length inputs still get a full page so memsz stays aligned.
        self.assertIn('memsz=0x00001000', r.stdout)

    # ---- dry-run plan ----------------------------------------------------
    def test_plan_reports_arch_and_no_purgatory(self):
        r = self.invoke('--kernel', self.kernel)
        self.assertEqual(r.returncode, OK, r.stderr)
        self.assertIn('KEXEC_ARCH_AARCH64 (0x00b70000)', r.stdout)
        self.assertIn('no purgatory generated', r.stdout)
        self.assertIn('not a validated boot', r.stdout)

    def test_plan_packs_three_segments_page_aligned(self):
        r = self.invoke('--kernel', self.kernel, '--initrd', self.initrd,
                     '--dtb', self.dtb)
        self.assertEqual(r.returncode, OK, r.stderr)
        self.assertIn('segments = 3', r.stdout)
        self.assertIn('[0]', r.stdout)
        self.assertIn('[2]', r.stdout)
        # Every mem/memsz is a multiple of 0x1000.
        for line in r.stdout.splitlines():
            if 'memsz=' in line:
                memsz = line.split('memsz=')[1]
                self.assertEqual(int(memsz, 16) % 0x1000, 0, line)

    def test_cmdline_echoed(self):
        r = self.invoke('--kernel', self.kernel,
                     '--cmdline', 'console=ttyFIQ0 root=/dev/ram0')
        self.assertEqual(r.returncode, OK)
        self.assertIn('console=ttyFIQ0 root=/dev/ram0', r.stdout)

    def test_exec_refused_by_design(self):
        for flag in ('-e', '--exec'):
            with self.subTest(flag=flag):
                r = self.invoke('--kernel', self.kernel, flag)
                self.assertEqual(r.returncode, RUNTIME)
                self.assertIn('purgatory', r.stderr)
                self.assertIn('refused by design', r.stderr)

    def test_dry_run_overrides_exec(self):
        r = self.invoke('--kernel', self.kernel, '-e', '--dry-run')
        self.assertEqual(r.returncode, OK, r.stderr)
        self.assertNotIn('refused by design', r.stderr)


if __name__ == '__main__':
    unittest.main()
