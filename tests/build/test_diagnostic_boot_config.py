"""Regression tests for the 4.19 diagnostic-boot fragment and its checker."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/build/check-diagnostic-boot-config.py'
WRAPPER = ROOT / 'scripts/build/diagnostic-boot-config.sh'
FRAGMENT = ROOT / 'kernel/configs/diagnostic-boot-4.19.config'

SPEC = importlib.util.spec_from_file_location('diag', SCRIPT)
diag = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(diag)

# Minimal stand-ins for the symbols a real merge must produce.
MERGED = '''CONFIG_KEXEC=y
CONFIG_NETCONSOLE=y
CONFIG_PSTORE=y
CONFIG_PSTORE_RAM=y
CONFIG_PSTORE_CONSOLE=y
CONFIG_PSTORE_PMSG=y
CONFIG_PSTORE_DEFLATE_COMPRESS=y
CONFIG_SECURITY_DMESG_RESTRICT=y
# CONFIG_CRASH_DUMP is not set
# CONFIG_NETCONSOLE_DYNAMIC is not set
'''


class FragmentTests(unittest.TestCase):
    def test_fragment_has_no_impossible_symbol(self):
        self.assertEqual(diag.self_check(FRAGMENT), [])

    def test_fragment_asks_for_the_three_capabilities(self):
        policy = diag.fragment_policy(FRAGMENT)
        self.assertEqual(policy['CONFIG_KEXEC'], 'y')
        self.assertEqual(policy['CONFIG_NETCONSOLE'], 'y')
        for name in ('PSTORE', 'PSTORE_RAM', 'PSTORE_CONSOLE'):
            self.assertEqual(policy['CONFIG_' + name], 'y')
        for name in diag.UNAVAILABLE:
            self.assertNotIn('CONFIG_' + name, policy)
        # Stock leaves it off; the fragment itself must turn it on.
        self.assertEqual(policy['CONFIG_SECURITY_DMESG_RESTRICT'], 'y')


class CheckerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = Path(directory.name) / '.config'
        self.config.write_text(MERGED)

    def assertError(self, old, new, message):
        self.config.write_text(MERGED.replace(old, new))
        self.assertIn(message, diag.check(self.config, FRAGMENT))

    def test_merged_config_passes(self):
        self.assertEqual(diag.check(self.config, FRAGMENT), [])

    def test_missing_kexec(self):
        self.assertError('CONFIG_KEXEC=y', '# CONFIG_KEXEC is not set',
                         'CONFIG_KEXEC: expected y, got n')

    def test_missing_netconsole_reports_absent(self):
        self.assertError('CONFIG_NETCONSOLE=y', '',
                         'CONFIG_NETCONSOLE: expected y, got missing')

    def test_pstore_console_off(self):
        self.assertError('CONFIG_PSTORE_CONSOLE=y',
                         '# CONFIG_PSTORE_CONSOLE is not set',
                         'CONFIG_PSTORE_CONSOLE: expected y, got n')

    def test_crash_dump_must_stay_off(self):
        self.assertError('# CONFIG_CRASH_DUMP is not set', 'CONFIG_CRASH_DUMP=y',
                         'CONFIG_CRASH_DUMP: expected n, got y')

    def test_netconsole_dynamic_must_stay_off(self):
        self.assertError('# CONFIG_NETCONSOLE_DYNAMIC is not set',
                         'CONFIG_NETCONSOLE_DYNAMIC=y',
                         'CONFIG_NETCONSOLE_DYNAMIC: expected n, got y')

    def test_kexec_file_rejected_as_unavailable(self):
        self.config.write_text(MERGED + 'CONFIG_KEXEC_FILE=y\n')
        self.assertIn('CONFIG_KEXEC_FILE: not available on 4.19 arm64',
                      ' '.join(diag.check(self.config, FRAGMENT)))

    def test_dmesg_restrict_required(self):
        self.assertError('CONFIG_SECURITY_DMESG_RESTRICT=y',
                         '# CONFIG_SECURITY_DMESG_RESTRICT is not set',
                         'CONFIG_SECURITY_DMESG_RESTRICT: expected y, got n')

    def test_fragment_drift_is_reported(self):
        self.assertError('CONFIG_PSTORE_PMSG=y', 'CONFIG_PSTORE_PMSG=m',
                         'CONFIG_PSTORE_PMSG: fragment asks y, got m')

    def test_malformed_and_duplicate_config(self):
        with tempfile.TemporaryDirectory() as name:
            for text in ('CONFIG_BAD\n', MERGED + 'CONFIG_KEXEC=y\n'):
                with self.subTest(text=text[:12]), self.assertRaises(ValueError):
                    diag.collect(path_for(Path(name) / '.config', text))

    def test_cmdline(self):
        self.assertEqual(diag.check_cmdline('console=ttyFIQ0 dump_oops=1'),
                         [])
        self.assertIn('cmdline: no dump_oops=1 parameter',
                      diag.check_cmdline('console=ttyFIQ0'))
        self.assertTrue(diag.check_cmdline('dump_oops=0'))
        self.assertTrue(diag.check_cmdline('dump_oops=1 dump_oops=0'))


def path_for(path, text):
    path.write_text(text)
    return path


class WrapperTests(unittest.TestCase):
    def run_wrapper(self, *args):
        return subprocess.run(['bash', str(WRAPPER), *args],
                              capture_output=True, text=True, check=False)

    def test_verify_success_and_failure(self):
        with tempfile.TemporaryDirectory() as name:
            config = Path(name) / '.config'
            config.write_text(MERGED)
            ok = self.run_wrapper('verify', str(config),
                                  '--cmdline', 'console=ttyFIQ0 dump_oops=1')
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn('DIAGNOSTIC_BOOT_CONFIG_OK', ok.stdout)
            self.assertIn('CONFIG_KEXEC=y', ok.stdout)
            bad = self.run_wrapper('verify', str(config), '--cmdline', 'quiet')
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn('cmdline:', bad.stderr)

    def test_usage_errors(self):
        for args in ([], ['verify'], ['frobnicate', 'x']):
            with self.subTest(args=args):
                result = self.run_wrapper(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn('usage:', result.stderr)

    def test_configure_rejects_missing_paths(self):
        for args in (['configure', 'missing-src', 'missing-cfg'],
                     ['configure', 'missing-src', FRAGMENT]):
            with self.subTest(args=args[1]):
                result = self.run_wrapper(*args)
                self.assertEqual(result.returncode, 1)
                self.assertIn('Not a directory', result.stderr)


if __name__ == '__main__':
    unittest.main()
