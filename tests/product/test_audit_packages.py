"""Synthetic CLI tests. No firmware, partner files or device required.

There is one policy since D23: the release is de-Googled, so a Google package on the
device is a failure rather than something a profile could permit. The former
`licensed-play` profile was removed with that decision, and one test below asserts the
flag is gone so it cannot be reintroduced by accident.
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/product/audit_packages.py'
BASE = ['android', 'org.example.tv', 'com.android.systemui']
GOOGLE = ['com.android.vending', 'com.google.android.gms', 'com.google.android.gsf']


class AuditTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def check(self, ids, code, base=BASE, raw=None, extra=None):
        def save(name, data):
            path = self.root / name
            path.write_text(data, encoding='utf-8')
            return str(path)

        cmd = [sys.executable, str(SCRIPT),
               '--base', save('base', '# synthetic\n' + '\n'.join(base))]
        if extra:
            cmd.extend(extra)
        if raw is None:
            raw = ''.join(f'package:{p}\r\n' for p in ids)
        cmd.append(save('inventory', raw))
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.root)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        if code == 2:
            self.assertFalse(result.stdout)
            return
        report = json.loads(result.stdout)
        self.assertEqual(report['status'], 'FAIL' if code else 'PASS')
        return report

    def test_exact_base_passes(self):
        report = self.check(BASE[::-1], 0)
        self.assertEqual(report['missing'], [])
        self.assertEqual(report['excluded'], [])
        self.assertEqual(report['unreviewed'], [])

    def test_every_google_package_is_excluded(self):
        extras = GOOGLE + ['com.google.example', 'com.smartbox.launcher']
        report = self.check(BASE[:-1] + extras + ['org.example.ads'], 1)
        self.assertEqual(report['missing'], ['com.android.systemui'])
        self.assertEqual(report['excluded'], sorted(extras))
        self.assertEqual(report['unreviewed'], ['org.example.ads'])

    def test_invalid_policy(self):
        for base in [[], BASE[1:], BASE * 2, BASE + GOOGLE, BASE + ['com.google.foo'],
                     BASE + ['com.smartbox.launcher'], BASE + ['org.example.*']]:
            self.check(BASE, 2, base=base)

    def test_bad_inventory(self):
        for raw in ['', 'Error: no service', 'android', 'package:', 'package:bad..id',
                    'package:android uid:1000', 'package:/a.apk=com.example',
                    'package:android\npackage:android', 'package:android\nError']:
            self.check([], 2, raw=raw)

    def test_the_retired_profile_flag_is_gone(self):
        self.check(BASE, 2, extra=['--profile', 'minimal'])
        self.check(BASE, 2, extra=['--profile', 'licensed-play'])
        self.check(BASE, 2, extra=['--dependencies', '/nonexistent'])
