"""Synthetic offline tests; no kernel checkout or network needed."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/product'))
import check_kernel_base as check
sys.path.pop(0)


BASE = b'# heading\nCONFIG_Z=y\n# CONFIG_OFF is not set\nCONFIG_A="a,b"\n'
GOOD = b'CONFIG_A="a,b"\nCONFIG_Z=y\nCONFIG_EXTRA_foo=0x21\n'


class KernelBaseTest(unittest.TestCase):
    def run_check(self, config, base=BASE):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(check, 'BASE_SHA256', hashlib.sha256(BASE).hexdigest()), \
                patch.object(Path, 'read_bytes', side_effect=[base, config]), \
                redirect_stdout(out), redirect_stderr(err):
            status = check.main(['--base', 'base', 'resolved'])
        return status, out.getvalue(), err.getvalue()

    def test_disabled_can_be_missing_or_explicit(self):
        for disabled in (b'', b'# CONFIG_OFF is not set\n', b'CONFIG_OFF=n\n'):
            config = GOOD + disabled
            status, out, err = self.run_check(config)
            self.assertEqual(status, 0, err)
            report = json.loads(out)
            self.assertEqual(report['required'], 3)
            self.assertEqual(report['mismatches'], [])
            self.assertEqual(report['config_sha256'], hashlib.sha256(config).hexdigest())

    def test_all_differences_sorted_and_exact(self):
        status, out, err = self.run_check(b'CONFIG_Z=m\nCONFIG_OFF=y\nCONFIG_A="b,a"\n')
        self.assertEqual(status, 1, err)
        self.assertEqual(json.loads(out)['mismatches'], [
            {'key': 'CONFIG_A', 'expected': '"a,b"', 'actual': '"b,a"'},
            {'key': 'CONFIG_OFF', 'expected': 'n', 'actual': 'y'},
            {'key': 'CONFIG_Z', 'expected': 'y', 'actual': 'm'},
        ])

    def test_missing_and_disabled_required_values(self):
        status, out, err = self.run_check(b'# CONFIG_Z is not set\n')
        self.assertEqual(status, 1, err)
        self.assertEqual([d['actual'] for d in json.loads(out)['mismatches']], [None, 'n'])

    def test_changed_base_rejected(self):
        status, out, err = self.run_check(GOOD, BASE + b'\n')
        self.assertEqual((status, out), (2, ''))
        self.assertIn('SHA-256', err)

    def test_conditional_conjunction_and_pin(self):
        xml = b'''<kernel minlts="6.1.0"/><group><conditions>
          <config><key>CONFIG_ARM64</key><value type="bool">y</value></config>
          <config><key>CONFIG_OTHER</key><value type="bool">n</value></config></conditions>
          <config><key>CONFIG_X</key><value type="bool">y</value></config></group>'''
        with patch.object(check, 'CONDITIONAL_SHA256', hashlib.sha256(xml).hexdigest()):
            required = {}
            actual = {'CONFIG_ARM64': 'y'}
            self.assertEqual(check.apply_groups(xml, actual, required), 1)
            self.assertEqual(required, {'CONFIG_X': 'y'})
            with self.assertRaises(ValueError):
                check.apply_groups(xml, actual, {'CONFIG_X': 'n'})
            actual['CONFIG_OTHER'] = 'm'
            self.assertEqual(check.apply_groups(xml, actual, {}), 0)
            with self.assertRaises(ValueError):
                check.apply_groups(xml + b' ', actual, {})
            with self.assertRaises(ValueError):
                check.apply_groups(xml, {}, {})

    def test_bad_inputs(self):
        for config in (b'', b'# only comments', b'\xff', OSError('unreadable'),
                       GOOD + b'# CONFIG_Z is not set', GOOD + b'CONFIG_Z=y',
                       GOOD + b'CONFIG_OFF=', GOOD + b'# CONFIG_OFF is not se',
                       GOOD + b'CONFIG_OFF="unterminated', GOOD + b'junk'):
            with self.subTest(config=config):
                status, out, err = self.run_check(config)
                self.assertEqual((status, out), (2, ''))
                self.assertTrue(err)


if __name__ == '__main__':
    unittest.main()
