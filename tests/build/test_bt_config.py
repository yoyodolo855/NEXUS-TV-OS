import importlib.util
from pathlib import Path
import struct
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/build/check-bt-config.py'
SPEC = importlib.util.spec_from_file_location('bt', SCRIPT)
bt = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bt)


def config(body):
    return struct.pack('<IH', 0x8723ab55, len(body)) + body


def entry(data, offset=12):
    return struct.pack('<HB', offset, len(data)) + data


UART = entry(struct.pack('<I', 0x04928002) + b'abcdefgh' + b'\x84')


class BluetoothConfigTests(unittest.TestCase):
    def test_skip_unrelated_records(self):
        other = entry(b'test', 42)
        self.assertEqual(bt.parse_config(config(other + UART + other)), (0x04928002, True))

    def test_flow_missing_or_bit_clear(self):
        for tail in (b'', b'\xff' * 8, bytes(8) + b'\xfb'):
            self.assertEqual(bt.parse_config(config(entry(b'\x01\x02\x03\x04' + tail))),
                             (0x04030201, False))

    def test_reject_invalid_framing_and_ambiguous_uart(self):
        good = config(UART)
        for data in (b'', b'\0' + good[1:], good[:-1], good + b'!', config(b''),
                     config(entry(b'abcd', 1)), config(entry(b'abc')), config(UART * 2),
                     config(UART + b'xx'), config(UART + entry(b'xx', 1)[:-1])):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                bt.parse_config(data)

    def test_cli_comparison_and_size_limit(self):
        for data, status, text in ((config(UART), 0, '0x04928002'),
                                   (config(UART[:-1] + b'\0'), 1, 'flow=off'),
                                   (config(entry(bytes(12) + b'\x04')), 1, '0x00000000'),
                                   (bytes(65542), 2, 'too large')):
            result = subprocess.run([sys.executable, SCRIPT, '-'], input=data, capture_output=True)
            self.assertEqual(result.returncode, status, result.stderr)
            self.assertIn(text.encode(), result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
