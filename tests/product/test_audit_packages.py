"""Synthetic CLI tests. No firmware, partner files or device required."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/product/audit_packages.py'
BASE = ['android', 'org.example.tv', 'com.android.systemui']
PLAY = ['com.android.vending', 'com.google.android.gms', 'com.google.android.gsf']


class AuditTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def check(self, ids, code, profile='minimal', deps=None, base=BASE, raw=None):
        def save(name, data):
            path = self.root / name
            path.write_text(data, encoding='utf-8')
            return str(path)

        cmd = [sys.executable, str(SCRIPT), '--profile', profile,
               '--base', save('base', '# synthetic\n' + '\n'.join(base))]
        if deps is not None:
            cmd.extend(['--dependencies', save('deps', '\n'.join(deps))])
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

    def test_minimal(self):
        self.check(BASE[::-1], 0)
        extras = PLAY + ['com.google.example', 'com.smartbox.launcher']
        report = self.check(BASE[:-1] + extras + ['org.example.ads'], 1)
        self.assertEqual(report['missing'], ['com.android.systemui'])
        self.assertEqual(report['excluded'], sorted(extras))
        self.assertEqual(report['unreviewed'], ['org.example.ads'])

    def test_partner_exact_set(self):
        deps = PLAY + ['org.example.partner']
        self.check(BASE + deps, 0, 'licensed-play', deps)
        report = self.check(BASE + PLAY[1:] + ['com.google.android.youtube.tv',
                            'com.google.android.gms.extra'], 1, 'licensed-play', deps)
        self.assertEqual(report['missing'], ['com.android.vending', 'org.example.partner'])
        self.assertEqual(report['excluded'], ['com.google.android.youtube.tv'])
        self.assertEqual(report['unreviewed'], ['com.google.android.gms.extra'])

    def test_invalid_policy(self):
        for deps in [None, [], PLAY[:-1], PLAY + ['android'], PLAY + ['com.android.chrome']]:
            self.check(BASE, 2, 'licensed-play', deps)
        self.check(BASE, 2, deps=PLAY)
        for base in [[], BASE[1:], BASE * 2, BASE + PLAY, BASE + ['com.google.foo'],
                     BASE + ['com.smartbox.launcher'], BASE + ['org.example.*']]:
            self.check(BASE, 2, base=base)

    def test_bad_inventory(self):
        for raw in ['', 'Error: no service', 'android', 'package:', 'package:bad..id',
                    'package:android uid:1000', 'package:/a.apk=com.example',
                    'package:android\npackage:android', 'package:android\nError']:
            self.check([], 2, raw=raw)
        self.check(BASE, 2, profile='other')
