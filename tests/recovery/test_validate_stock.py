import contextlib
import gzip
import hashlib
import io
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/recovery'))
import validate_stock as stock


def sha(data):
    return hashlib.sha256(data).hexdigest()


class GptTests(unittest.TestCase):
    def pair(self, change=False):
        table = bytearray(16384)
        sector = 16384
        for i, name in enumerate(stock.GPT_NAMES):
            n = 235876319 if name == 'userdata' else stock.PINS[name][0] // 512
            struct.pack_into('<B31xQQ8x72s', table, 128*i, 1, sector, sector+n-1,
                             name.encode('utf-16-le'))
            sector += n
        if change:
            table[32] ^= 1
        def header(here, other, start):
            buf = bytearray(512)
            struct.pack_into('<8s4I4Q16xQIII', buf, 0, b'EFI PART', 65536, 92, 0, 0,
                             here, other, 34, 244277214, start, 128, 128, zlib.crc32(table))
            struct.pack_into('<I', buf, 16, zlib.crc32(buf[:92]))
            return buf
        head = bytearray(32772)
        head[450] = 238
        head[510:512] = b'\x55\xaa'
        head[512:1024] = header(1, 244277247, 2)
        head[1024:17408] = table
        head[32768:] = b'RKNS'
        return head, table + header(244277247, 1, 244277215)

    def test_valid(self):
        stock.verify_gpt(*self.pair())

    def test_corruption_and_valid_crc_wrong_extent(self):
        for which, offset in [(0, 510), (0, 528), (0, 1100), (0, 32768), (1, 0), (1, 16400)]:
            pair = self.pair()
            pair[which][offset] ^= 1
            with self.assertRaises(ValueError):
                stock.verify_gpt(*pair)
        with self.assertRaisesRegex(ValueError, 'partition mismatch'):
            stock.verify_gpt(*self.pair(True))


class BackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.files = {'head.img.gz': gzip.compress(b'abc')}
        for i in reversed(range(22)):
            self.files[f'super_{i}.img.gz'] = gzip.compress(bytes([i]))
        self.pins = {'head': (3, sha(b'abc')), 'super': (22, sha(bytes(range(22))))}

    def prepare(self):
        rows = []
        for name, data in self.files.items():
            (self.root / name).write_bytes(data)
            rows.append(f'{sha(data)}  ./{name}\n')
        self.manifest = self.root / 'FILES.sha256'
        self.manifest.write_text(''.join(rows))

    def run_check(self, expected=1):
        out = io.StringIO()
        with patch.object(stock, 'PINS', self.pins), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(stock.main([str(self.root)]), expected, out.getvalue())
        return out.getvalue()

    def test_record(self):
        text = (ROOT / 'docs/recovery/BACKUP_RECORD.md').read_text()
        rows = re.findall(r'^\| (\w+)(?: \(whole\))? \| (\d+) \| `([a-f0-9]{64})` \|$', text, re.M)
        self.assertEqual(len(rows), 18)
        self.assertEqual(stock.PINS, {key: (int(n), digest) for key, n, digest in rows})

    def test_order_and_no_changes(self):
        self.prepare()
        def snapshot():
            return {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.root.iterdir()}
        before = snapshot()
        self.assertIn('PASS', self.run_check(0))
        self.assertEqual(before, snapshot())

    def test_cli_rejects_reduced_fixture(self):
        self.prepare()
        result = subprocess.run([sys.executable, '-B', stock.__file__, str(self.root)], capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b'FAIL', result.stderr)
        self.assertNotIn(b'Traceback', result.stderr)

    def test_manifest(self):
        self.prepare()
        rows = self.manifest.read_text().splitlines(True)
        for value in [rows[0], 'bad\n', rows[0].replace('./', '../'), '', '0'*64 + rows[0][64:]]:
            with self.subTest(value=value):
                self.manifest.write_text(value + ''.join(rows if value == rows[0] else rows[1:]))
                self.run_check()

    def test_inventory(self):
        self.prepare()
        extra = self.root / 'other.gz'
        extra.write_bytes(b'')
        self.run_check()
        extra.unlink()
        head = self.root / 'head.img.gz'
        head.unlink()
        self.run_check()
        head.symlink_to(self.manifest)
        self.run_check()

    def test_compressed_digest(self):
        self.prepare()
        data = bytearray(self.files['head.img.gz'])
        data[4] ^= 1  # gzip timestamp; raw data and CRC stay valid
        (self.root / 'head.img.gz').write_bytes(data)
        self.assertIn('compressed SHA-256 mismatch', self.run_check())

    def test_variable_mib_offsets(self):
        self.files = {'head.img.gz': self.files['head.img.gz']}
        for offset in [0, *range(2, 23)]:
            length = (2 if offset == 0 else 1) * stock.MIB
            self.files[f'super.{offset:04d}.gz'] = gzip.compress(bytes(length))
        self.pins['super'] = (23 * stock.MIB, sha(bytes(23 * stock.MIB)))
        self.prepare()
        self.run_check(0)
        self.files = {name: data for name, data in self.files.items() if name == 'head.img.gz'}
        for offset in [0, *range(2, 23)]:
            label = f'm{offset}' if offset else '0'
            self.files[f'super.{label}.img.gz'] = gzip.compress(bytes((1 if offset else 2) * stock.MIB))
        for path in self.root.glob('super.*'):
            path.unlink()
        self.prepare()
        self.run_check(0)

    def test_split(self):
        part = self.files.pop('super_9.img.gz')
        for name in [None, 'super_08.img.gz', 'super_22.img.gz', 'super.img.gz']:
            with self.subTest(name=name):
                if name:
                    self.files[name] = part
                self.prepare()
                self.run_check()
                if name:
                    del self.files[name]
                    (self.root / name).unlink()

    def test_stream_checks_even_with_updated_manifest(self):
        data = self.files['head.img.gz']
        for bad in [b'', data[:-1], data[:-8]+bytes(8), data+b'junk', gzip.compress(b'ab'),
                    gzip.compress(b'abcd'), gzip.compress(b'xyz')]:
            with self.subTest(data=bad):
                self.files['head.img.gz'] = bad
                self.prepare()
                self.run_check()

    def test_boot(self):
        dtb = struct.pack('>II', 0xd00dfeed, 108583).ljust(108583, b'a')
        boot = bytearray(37877648 + len(dtb))
        boot[:8] = b'ANDROID!'
        for pos, value in [(8,31318024), (16,822484), (24,5641728), (36,2048), (40,2), (1644,1660), (1648,len(dtb))]:
            struct.pack_into('<I', boot, pos, value)
        boot[31322112:31322114] = b'\x1f\x8b'
        boot[32145408:32145412] = b'RSCE'
        boot[32145920:32145938] = b'ENTRrk-kernel.dtb\0'
        for pos in (32147456, 37787648):
            boot[pos:pos+len(dtb)] = dtb
        with patch.object(stock, 'DTB_SHA', sha(dtb)):
            for pos in (None, 40, 32145408, 32147500, 37787648):
                with self.subTest(pos=pos):
                    if pos is not None:
                        boot[pos] ^= 1
                    self.pins['boot'] = (len(boot), sha(boot))
                    self.files['boot.img.gz'] = gzip.compress(boot, compresslevel=1)
                    self.prepare()
                    self.run_check(int(pos is not None))
                    if pos is not None:
                        boot[pos] ^= 1
