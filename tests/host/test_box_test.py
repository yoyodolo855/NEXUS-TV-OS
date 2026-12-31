"""Argument and fail-closed tests for scripts/device/box-test.py.

These need no device: every case below stops before any adb call, which is the property
worth testing — a bad input must never reach a partition.
"""

import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / 'scripts/flash/box-test.py'
ZERO = '0' * 64
# Never contacted: every case below stops before the first adb call, which is the point.
DEVICE = ['--device', '127.0.0.1:1']


class BoxTestScript(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args],
                              capture_output=True, text=True, timeout=120)

    def test_no_arguments_is_a_usage_error(self):
        self.assertEqual(self.run_script().returncode, 2)

    def test_wrong_hash_aborts_before_any_device_work(self):
        with tempfile.NamedTemporaryFile() as fh:
            fh.write(b'not a boot image')
            fh.flush()
            done = self.run_script(fh.name, '--sha256', ZERO, *DEVICE)
        self.assertEqual(done.returncode, 1)
        self.assertIn('local hash mismatch', done.stderr)

    def test_malformed_hash_is_rejected(self):
        with tempfile.NamedTemporaryFile() as fh:
            fh.flush()
            done = self.run_script(fh.name, '--sha256', 'abc', *DEVICE)
        self.assertEqual(done.returncode, 2)

    def test_missing_image_is_a_clean_error(self):
        done = self.run_script('/nonexistent/image.img', '--sha256', ZERO, *DEVICE)
        self.assertEqual(done.returncode, 2)
        self.assertNotIn('Traceback', done.stderr)


if __name__ == '__main__':
    unittest.main()
