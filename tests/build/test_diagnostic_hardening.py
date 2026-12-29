"""Tests for the diagnostic hardening check.

The check exists because a config symbol being `y` and the implementation being
linked are different claims. Its own failure mode is the same one: a symbol name
that is plausible but wrong reports a feature as absent when it is present. The
first version of this check did exactly that, so these tests pin both directions.
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    'hardening', ROOT / 'scripts/build/check-diagnostic-hardening.py')
hardening = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hardening)


class SymbolParsing(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'System.map'

    def test_address_type_and_name_are_parsed(self):
        self.path.write_text(
            'ffffffc008000000 T _stext\n'
            'ffffffc00940ebb0 T fortify_panic\n'
            'ffffffc00a0255d0 D init_on_alloc\n'
            'ffffffc00815655c T seccomp_filter_release\n')
        table = hardening.symbols(self.path)
        self.assertEqual(table['fortify_panic'], 'T')
        self.assertEqual(table['init_on_alloc'], 'D')
        self.assertEqual(len(table), 4)

    def test_a_map_without_symbols_is_rejected_not_treated_as_failure(self):
        self.path.write_text('')
        self.assertEqual(len(hardening.symbols(self.path)), 0)


class Verdict(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'System.map'

    def good_map(self):
        lines = ['ffffffc008000000 T _stext']
        for _, symbol in hardening.EXPECTED:
            lines.append(f'ffffffc008100000 T {symbol}')
        return '\n'.join(lines) + '\n'

    def test_complete_map_passes(self):
        self.path.write_text(self.good_map())
        self.assertEqual(hardening.main([str(self.path)]), 0)

    def test_one_missing_symbol_fails(self):
        text = self.good_map().replace(' T fortify_panic\n', ' T something_else\n')
        self.path.write_text(text)
        self.assertEqual(hardening.main([str(self.path)]), 1)

    def test_every_expected_symbol_is_actually_checked(self):
        # Remove each symbol in turn: the check must notice every one, or it is
        # silently weaker than it claims.
        base = self.good_map()
        for _, symbol in hardening.EXPECTED:
            with self.subTest(symbol=symbol):
                self.path.write_text(base.replace(f' {symbol}\n', ' replaced\n'))
                self.assertEqual(hardening.main([str(self.path)]), 1)

    def test_missing_file_is_a_usage_error_not_a_pass(self):
        self.assertEqual(hardening.main([str(self.path)]) , 2)
        self.assertEqual(hardening.main([]), 2)


class CommandLine(unittest.TestCase):
    def test_cli_reports_a_verdict_line(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / 'System.map'
        lines = ['ffffffc008000000 T _stext']
        lines += [f'ffffffc008100000 T {s}' for _, s in hardening.EXPECTED]
        path.write_text('\n'.join(lines) + '\n')
        result = subprocess.run(
            [sys.executable, '-I', '-B',
             str(ROOT / 'scripts/build/check-diagnostic-hardening.py'), str(path)],
            capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('HARDENING: PASS', result.stdout)
        self.assertIn('not that any path executes it', result.stdout)


if __name__ == '__main__':
    unittest.main()
