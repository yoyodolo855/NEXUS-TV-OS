"""Prove the unit-identifier guard actually matches the forms it claims to.

The guard in `run_static_checks.sh` exists because this repository ships to every
unit, not to one household, and a captured serial number or private LAN address
ties a record to one owner. A guard that silently stops matching is worse than no
guard, so this test takes the pattern *from the script itself* rather than
repeating it, and asserts both what must match and what must not.

Adding a form here is the intended way to extend coverage: if a new way of
pasting an identifier becomes likely, it belongs in this table first.
"""
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'tests/build/run_static_checks.sh'


def guard_pattern():
    """The identifier pattern, copied out of the static checks script.

    The script keeps it on a single quoted continuation line, which is enough to
    locate it without duplicating the expression here. The script runs under
    `grep -E`, whose `[[:space:]]` is a POSIX class; Python would read that as a
    literal character set, so it is translated before use. That translation is
    itself asserted, so the two never drift apart silently.
    """
    text = SCRIPT.read_text()
    match = re.search(r"^  '(androidboot\\.serialno=.*?)' \\$", text, re.MULTILINE)
    if not match:
        raise AssertionError('identifier pattern not found in run_static_checks.sh')
    pattern = match.group(1)
    translated = pattern.replace('[[:space:]]', '[ \\t]')
    return re.compile(translated), translated != pattern


class IdentifierGuardMatchesLeaks(unittest.TestCase):
    """Every form below carries a real-looking identifier and must be caught."""

    def setUp(self):
        self.pattern, _ = guard_pattern()

    def test_the_posix_class_was_translated(self):
        # If this fails, the script changed how it spells whitespace and the
        # translation above needs updating.
        _, translated = guard_pattern()
        self.assertTrue(translated)

    def test_kernel_parameter(self):
        self.assertTrue(self.pattern.search('androidboot.serialno=ABC1234567'))

    def test_table_row(self):
        self.assertTrue(self.pattern.search('| `androidboot.serialno` | `ABC1234567` |'))

    def test_fastboot_serial_argument(self):
        self.assertTrue(self.pattern.search('fastboot -s ABC1234567 flash boot boot.img'))

    def test_adb_serial_argument_quoted(self):
        self.assertTrue(self.pattern.search('adb -s "ABC1234567" shell getprop'))

    def test_getprop_style_output(self):
        self.assertTrue(self.pattern.search('[ro.serialno]: [ABC1234567]'))

    def test_private_addresses(self):
        for address in ('10.0.0.5', '192.168.1.50', '172.16.4.9', '172.31.255.1'):
            with self.subTest(address=address):
                self.assertTrue(self.pattern.search(f'connect to {address}:5555 now'))


class IdentifierGuardIgnoresBenignText(unittest.TestCase):
    """These must not match, or the guard becomes noise people disable."""

    def setUp(self):
        self.pattern, _ = guard_pattern()

    def test_usage_placeholder_without_digits(self):
        self.assertFalse(self.pattern.search(
            '# Usage: backup-emmc-adb.sh -s SERIAL OUTDIR [item ...]'))

    def test_variable_not_value(self):
        self.assertFalse(self.pattern.search('adb -s "$DEVICE_ADB" shell getprop'))

    def test_documentation_reserved_addresses(self):
        # RFC 5737 ranges are for documentation and are never a real host.
        for address in ('192.0.2.10', '198.51.100.7', '203.0.113.42'):
            with self.subTest(address=address):
                self.assertFalse(self.pattern.search(f'adb connect {address}:5555'))

    def test_model_name(self):
        self.assertFalse(self.pattern.search('the X88PRO20 board uses RK3566'))

    def test_public_address(self):
        self.assertFalse(self.pattern.search('see 192.0.3.10 for an example'))


if __name__ == '__main__':
    unittest.main()
