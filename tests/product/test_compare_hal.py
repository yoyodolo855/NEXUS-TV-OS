"""Offline selected-row comparisons and pin enforcement."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/product/compare_hal.py'
sys.path.insert(0, str(SCRIPT.parent))
import compare_hal as hal
sys.path.pop(0)


class ComparisonTest(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', str(SCRIPT), *args],
                              text=True, capture_output=True)

    def test_report_and_optional_gate(self):
        report = self.cli()
        self.assertEqual(report.returncode, 0, report.stderr)
        baseline = self.cli('--require-sdk', '8')
        launch = self.cli('--require-sdk', '202604')
        self.assertEqual((baseline.returncode, launch.returncode), (0, 1))
        self.assertEqual(report.stdout, baseline.stdout)
        self.assertEqual(report.stdout, launch.stdout)
        profiles = json.loads(report.stdout)['profiles']
        stock = profiles['stock_api30_fcm5_sample']
        self.assertEqual([r['levels']['8'] for r in stock],
                         ['no-row', 'no-row'] + ['listed'] * 6)
        self.assertEqual({r['instance'] for r in stock if r['interface'] == 'IComponentStore'},
                         {'software'})
        self.assertTrue(all(r['levels']['202604'] == 'no-row' for r in stock))
        self.assertEqual([r['levels']['202604'] for r in profiles['proposed_sdk14']],
                         ['listed', 'outside-range', 'no-row', 'no-row'])

    def test_launch_probe_is_distinct_from_sdk(self):
        probes = json.loads(self.cli().stdout)['profiles']['launch17_probe']
        self.assertEqual([r['levels']['202604'] for r in probes], ['listed'] * 4)
        self.assertEqual([r['levels']['8'] for r in probes],
                         ['listed', 'outside-range', 'listed', 'no-row'])
        self.assertEqual((probes[2]['format'], probes[2]['package'], probes[2]['interface']),
                         ('native', 'mapper', ''))

    def test_versions_and_instances(self):
        rows = hal.ROWS['8']
        self.assertEqual(hal.compare(rows, hal.MAPPER, '4.0', None), 'instance-unknown')
        for instance in ('default', 'default12', 'vendor2_software', 'software'):
            self.assertEqual(hal.compare(rows, hal.C2, '1.2', instance), 'listed')
        for instance in ('defaultX', 'xdefault', 'software1', 'default2extra'):
            self.assertEqual(hal.compare(rows, hal.C2, '1.1', instance), 'instance-unlisted')
        for version in ('1.3', '1.10', '2.0'):
            self.assertEqual(hal.compare(rows, hal.C2, version, 'default'), 'outside-range')
        self.assertEqual(hal.compare(rows, hal.MAPPER, '3.1', 'default'), 'outside-range')
        self.assertEqual(hal.compare(rows, hal.ALLOC, '2', 'default'), 'listed')
        self.assertEqual(hal.compare(rows, ('aidl', 'bluetooth', 'IBluetoothHci'), '1',
                                     'default'), 'version-unspecified')

    def test_wrong_pin_is_an_input_error(self):
        result = self.cli('--verify', str(SCRIPT))
        self.assertEqual(result.returncode, 2)
        self.assertIn('unrecognized matrix SHA-256', result.stderr)
        self.assertFalse(result.stdout)

    def test_extract_and_detect_drift_with_synthetic_pin(self):
        data = b'''<compatibility-matrix type="framework" level="8">
          <hal format="hidl"><name>android.hardware.media.c2</name><version>1.0-2</version>
          <interface><name>IComponentStore</name><instance>software</instance>
          <regex-instance>default[0-9]*</regex-instance></interface></hal>
        </compatibility-matrix>'''
        rows = {hal.C2: (('1.0-2',), ('software', '~default[0-9]*'))}
        with patch.dict(hal.DIGESTS, {'8': hashlib.sha256(data).hexdigest()}), \
                patch.dict(hal.ROWS, {'8': rows}):
            self.assertEqual(hal.verify(data), '8')
            rows[hal.C2] = (('1.0-2',), ('software',))
            with self.assertRaisesRegex(ValueError, 'selected rows differ'):
                hal.verify(data)
