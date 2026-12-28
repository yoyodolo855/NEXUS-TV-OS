"""Cross-check published recovery metadata without opening any backup files."""

from pathlib import Path
import sys
import unittest

DOCS = Path(__file__).resolve().parents[2] / 'docs'
sys.path.insert(0, str(DOCS.parent / 'scripts/recovery'))
import validate_stock as stock


def table(path, heading):
    section = (DOCS / path).read_text(encoding='utf-8').split(heading, 1)[1]
    lines = section.split('\n|', 1)[1].split('\n\n', 1)[0].splitlines()
    for line in lines[2:]:
        yield [cell.strip() for cell in line.strip('|').split('|')]


class RecoveryMetadataTests(unittest.TestCase):
    def test_plan_inventory_and_sizes(self):
        items = []
        aliases = {'Sectors 0–16383 (GPT + idblock: DDR init + SPL)': 'head',
                   'Last 33 sectors (backup GPT)': 'tail'}
        for group, size, _, _ in table('recovery/BACKUP_PLAN.md', '## What to back up'):
            names = aliases.get(group, group).split(', ')
            items.extend(names)
            if group == 'userdata':
                continue
            sizes = [stock.PINS[name][0] for name in names]
            with self.subTest(group=group):
                if names == ['tail']:
                    self.assertEqual(size, f'{sizes[0] / 1024:g} KiB')
                elif size.endswith(' each'):
                    for n in sizes:
                        self.assertEqual(size, f'{n / stock.MIB:g} MiB each')
                else:
                    suffix = ' total' if len(names) > 1 else ''
                    self.assertEqual(size.replace(',', ''), f'{sum(sizes) / stock.MIB:g} MiB{suffix}')
        self.assertCountEqual(items, [*stock.PINS, 'userdata'])
        total = sum(n for n, _ in stock.PINS.values())
        plan = (DOCS / 'recovery/BACKUP_PLAN.md').read_text(encoding='utf-8')
        self.assertIn(f'Total without userdata: {total:,} bytes', plan)

    def test_partition_table_matches_backup_boundaries(self):
        rows = list(table('hardware/PARTITION_ANALYSIS.md', '## Table (CONFIRMED'))
        self.assertEqual(rows.pop(0)[2:5], ['0–16383', '8192', '8'])
        self.assertEqual([row[1] for row in rows], stock.GPT_NAMES)
        self.assertEqual(stock.PINS['head'][0], 16384 * 512)
        self.assertEqual(stock.PINS['tail'][0], 33 * 512)
        sector = 16384
        for index, (number, name, start, kib, mib, _, _) in enumerate(rows, 1):
            self.assertEqual(number, f'p{index}')
            self.assertEqual(int(start), sector, name)
            if name == 'userdata':
                # /proc/partitions rounds down the final half KiB.
                self.assertNotIn(name, stock.PINS)
                self.assertEqual(int(kib), 235876319 // 2)
                sector += 235876319
            else:
                size = stock.PINS[name][0]
                self.assertEqual(int(kib) * 1024, size, name)
                self.assertEqual(int(mib) * stock.MIB, size, name)
                sector += size // 512
        self.assertEqual(sector * 512 + stock.PINS['tail'][0], 244277248 * 512)
