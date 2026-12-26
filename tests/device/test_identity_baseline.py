"""Exercise the identity baseline capture/compare contract with a fake adb."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/device/identity_baseline.py'
SPEC = importlib.util.spec_from_file_location('baseline', SCRIPT)
baseline = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(baseline)

DIGEST = 'a' * 64
FAKE = textwrap.dedent('''\
    #!/bin/sh
    case "$*" in
      *getprop*) echo "${FAKE_PROP_VALUE:-rk356x_box}"; exit 0 ;;
      */proc/version*) echo "Linux version ${FAKE_KERNEL:-4.19.172}"; exit 0 ;;
      *sha256sum*by-name/misc*) echo "${FAKE_MISC:-D} /dev/block/by-name/misc"; exit 0 ;;
      *sha256sum*by-name/boot*) echo "${FAKE_BOOT:-D} /dev/block/by-name/boot"; exit 0 ;;
      *sha256sum*) echo "${FAKE_PART:-D} /dev/block/by-name/x"; exit 0 ;;
      exec-out*)
        if [ "${FAKE_BCB:-zero}" = zero ]; then
          head -c 512 /dev/zero
        else
          head -c 512 /dev/zero | tr '\\000' 'A'
        fi
        exit 0 ;;
      *) exit 9 ;;
    esac
    ''').replace('D', DIGEST)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.bin = self.dir / 'bin'
        self.bin.mkdir()
        adb = self.bin / 'adb'
        adb.write_text(FAKE)
        adb.chmod(0o755)
        self._saved_environ = dict(os.environ)
        self.addCleanup(self._restore_environ)
        os.environ['PATH'] = f'{self.bin}:{os.environ["PATH"]}'
        for key in ('FAKE_BOOT', 'FAKE_PART', 'FAKE_MISC'):
            os.environ[key] = DIGEST
        self._real_run = baseline.run

    def _restore_environ(self):
        os.environ.clear()
        os.environ.update(self._saved_environ)
        baseline.run = self._real_run

    def tearDown(self):
        baseline.run = self._real_run

    def capture(self, **extra):
        saved = dict(os.environ)
        try:
            os.environ.update(extra)
            return baseline.capture('')
        finally:
            os.environ.clear()
            os.environ.update(saved)

    def test_capture_records_every_field(self):
        record = self.capture()
        self.assertEqual(set(record['properties']), set(baseline.PROPERTIES))
        self.assertEqual(set(record['partitions']), set(baseline.PARTITIONS))
        self.assertEqual(record['partitions']['boot'], DIGEST)
        self.assertTrue(record['bcb_zero'])

    def test_identical_capture_compares_clean(self):
        before = self.capture()
        after = self.capture()
        self.assertEqual(baseline.compare(before, after), [])

    def test_changed_partition_is_reported(self):
        before = self.capture()
        after = self.capture(FAKE_BOOT='b' * 64)
        problems = baseline.compare(before, after)
        self.assertTrue(any('partition boot' in line for line in problems), problems)

    def test_misc_change_is_reported_but_marked_expected(self):
        before = self.capture()
        after = self.capture(FAKE_MISC='c' * 64)
        problems = baseline.compare(before, after)
        self.assertTrue(any('misc' in line and 'expected to be able' in line
                            for line in problems), problems)

    def test_non_zero_bcb_after_a_run_is_a_problem(self):
        before = self.capture()
        after = self.capture(FAKE_BCB='junk')
        problems = baseline.compare(before, after)
        self.assertTrue(any('BCB is not zero' in line for line in problems), problems)

    def test_kernel_change_is_reported(self):
        before = self.capture()
        after = self.capture(FAKE_KERNEL='6.1.172-nexus-diagnostic')
        self.assertTrue(any('kernel' in line
                            for line in baseline.compare(before, after)))

    def test_cli_capture_writes_json(self):
        out = self.dir / 'b.json'
        code = baseline.main(['capture', '--out', str(out)])
        self.assertEqual(code, 0)
        record = json.loads(out.read_text(encoding='utf-8'))
        self.assertIn('partitions', record)

    def test_cli_missing_baseline_is_invalid(self):
        self.assertEqual(baseline.main(['compare', str(self.dir / 'absent.json')]), 2)


if __name__ == '__main__':
    unittest.main()
