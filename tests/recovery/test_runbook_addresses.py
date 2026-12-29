"""Guard the sector addresses an operator types at the box.

The runbook tells a person to select a partition row and type an address, and one
wrong number writes over the bootloader. `RESTORE_STOCK_FIRMWARE.md` holds the
authoritative map derived from the live GPT; the runbook repeats two of its entries
in prose. Two documents repeating a number is exactly how a number drifts.

This test does two things, and the second is the one that matters:

1. Every `name` + `0x…` pair in the runbook must match the authoritative map.
2. The two values an operator actually types — `misc` and `recovery` — are pinned
   here from the live GPT reading of 2026-12-28. A coordinated edit that changed
   both documents consistently would still fail against this pin, which is the only
   way to catch "consistent but wrong".
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK = ROOT / 'docs/recovery/NEXT_SESSION_RUNBOOK.md'
RESTORE = ROOT / 'docs/recovery/RESTORE_STOCK_FIRMWARE.md'

# Read from the device in Loader mode on 2026-12-28 and cross-checked against
# PARTITION_ANALYSIS.md, which agreed exactly. Changing one of these requires
# re-reading the unit, not editing a document.
PINNED = {
    'misc': 0x8000,
    'recovery': 0x2E800,
    'uboot': 0x4000,
    'trust': 0x6000,
    'boot': 0xC800,
}

ROW_RE = re.compile(r'^\|\s*`([a-z0-9_]+)`\s*\|\s*`0x([0-9A-Fa-f]+)`', re.MULTILINE)
NAME_RE = re.compile(r'`([a-z0-9_]+)`')
ADDR_RE = re.compile(r'`0x([0-9A-Fa-f]+)`')


def authoritative_map():
    """{partition: address} from the sector-map table."""
    text = RESTORE.read_text()
    return {name: int(addr, 16) for name, addr in ROW_RE.findall(text)}


def runbook_pairs():
    """[(name, address, line)] for every name/address pair in the runbook prose.

    The name is the nearest backticked token before the address on the same line,
    which is how every one of these sentences is written.
    """
    pairs = []
    for number, line in enumerate(RUNBOOK.read_text().splitlines(), 1):
        addresses = list(ADDR_RE.finditer(line))
        if not addresses:
            continue
        for match in addresses:
            before = line[:match.start()]
            names = NAME_RE.findall(before)
            if names:
                pairs.append((names[-1], int(match.group(1), 16), number))
    return pairs


class RunbookAddresses(unittest.TestCase):
    def test_the_two_documents_share_one_map(self):
        table = authoritative_map()
        # The table itself must contain the entries the runbook depends on.
        for name in ('misc', 'recovery', 'uboot', 'trust', 'boot'):
            self.assertIn(name, table, f'{name} missing from the authoritative map')

    def test_every_runbook_address_matches_the_map(self):
        table = authoritative_map()
        pairs = runbook_pairs()
        self.assertTrue(pairs, 'no name/address pairs found; the parser is broken')
        for name, address, line in pairs:
            with self.subTest(name=name, line=line):
                self.assertIn(name, table, f'line {line}: {name} not in the map')
                self.assertEqual(
                    address, table[name],
                    f'line {line}: runbook says {name}=0x{address:x}, '
                    f'map says 0x{table[name]:x}')

    def test_the_values_an_operator_types_are_pinned(self):
        # Independent of both documents: these came from the unit.
        table = authoritative_map()
        runbook = {name: addr for name, addr, _ in runbook_pairs()}
        for name, expected in PINNED.items():
            with self.subTest(name=name):
                self.assertEqual(table[name], expected,
                                 f'{name} in the map moved from 0x{expected:x}')
                if name in runbook:
                    self.assertEqual(runbook[name], expected,
                                     f'{name} in the runbook moved from 0x{expected:x}')

    def test_the_stock_recovery_write_target_is_present(self):
        # Step 8 restores the original recovery partition; if that instruction
        # disappears the rollback is gone and nothing else would notice.
        text = RUNBOOK.read_text()
        self.assertIn('recovery-stock.img', text)
        self.assertIn('0x0002E800', text)
        self.assertIn('misc-clean.img', text)

    def test_the_runbook_forbids_the_dangerous_rows(self):
        text = RUNBOOK.read_text()
        forbidden = text.split('Never tick', 1)
        self.assertEqual(len(forbidden), 2, 'the forbidden-rows warning is missing')
        tail = forbidden[1]
        for name in ('uboot', 'trust', 'boot'):
            self.assertIn(f'`{name}`', tail, f'{name} is not named as forbidden')


if __name__ == '__main__':
    unittest.main()
