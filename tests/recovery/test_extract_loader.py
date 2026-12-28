"""Exercise the loader extractor against synthetic RKNS structures."""
import gzip
import hashlib
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    'extract_loader', ROOT / 'scripts/recovery/extract_loader.py')
ler = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ler)

BASE = ler.IDBLOCK_SECTOR * ler.SECTOR
REGION = 8 << 20


def build_loader(size, fill=b'\x01', banner=True):
    """A body of `size` bytes with no RKNS marker, as the real payload has."""
    image = bytearray(fill * size)
    marker = b'DDR Version V1.06 20210326'
    if banner and size >= len(marker):
        image[:len(marker)] = marker
    return bytes(image)


def head(loader, entries=1, total=None):
    """Place a loader body after the 16-byte idblock header.

    The declared span covers header plus body, exactly as the real image does.
    """
    data = bytearray(REGION)
    data[510:512] = b'\x55\xaa'
    data[BASE:BASE + 4] = b'RKNS'
    struct.pack_into('<I', data, BASE + 4, 0)          # version
    struct.pack_into('<I', data, BASE + 12, entries)   # entry count
    span = 16 + len(loader)
    struct.pack_into('<I', data, BASE + 8, total if total is not None else span)
    data[BASE + 16:BASE + 16 + len(loader)] = loader
    return bytes(data)


class SpanTests(unittest.TestCase):
    def test_accepts_a_well_formed_idblock(self):
        loader = build_loader(8192)
        base, image = ler.loader_span(head(loader))
        self.assertEqual(base, BASE)
        self.assertEqual(len(image), 16 + 8192)

    def test_rejects_missing_magic(self):
        data = bytearray(head(build_loader(8192)))
        data[BASE:BASE + 4] = b'XXXX'
        with self.assertRaisesRegex(ValueError, 'no RKNS'):
            ler.loader_span(bytes(data))

    def test_rejects_more_than_one_entry(self):
        with self.assertRaisesRegex(ValueError, 'entries'):
            ler.loader_span(head(build_loader(8192), entries=2))

    def test_rejects_trailing_zero_padding(self):
        # Declare two extra zero bytes so the span ends with zeros.
        loader = build_loader(8192)
        with self.assertRaisesRegex(ValueError, 'trailing zero'):
            ler.loader_span(head(loader, total=16 + 8192 + 2))

    def test_rejects_length_outside_bounds(self):
        for bad in (ler.MIN_LOADER - 1, ler.MAX_LOADER + 1):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'outside'):
                ler.loader_span(head(build_loader(8192), total=bad))

    def test_rejects_a_span_past_the_region(self):
        # Declare a span that starts inside the region but ends past it.
        span = 16 + 8192
        data = bytearray(head(build_loader(8192))[:BASE + span - 8])
        struct.pack_into('<I', data, BASE + 8, span)
        with self.assertRaisesRegex(ValueError, 'past the recorded region'):
            ler.loader_span(bytes(data))

    def test_rejects_a_non_contiguous_span(self):
        # Trailing zeros are rejected before the bounds check can fire.
        with self.assertRaisesRegex(ValueError, 'trailing zero'):
            ler.loader_span(head(build_loader(8192), total=ler.MAX_LOADER))


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.backup = Path(self.tmp.name)
        self.out = self.backup / 'loader.img'

    def write_head(self, data, digest=None):
        raw = gzip.compress(data)
        (self.backup / ler.HEAD_NAME).write_bytes(raw)
        # The recorded digest is over the decompressed region.
        digest = digest or hashlib.sha256(data).hexdigest()
        return digest

    def test_digest_mismatch_is_invalid(self):
        self.write_head(head(build_loader(8192)))
        with self.assertRaisesRegex(ValueError, 'does not match the recorded backup'):
            ler.read_head(self.backup)

    def test_wrong_region_size_is_invalid(self):
        data = b'\x00' * 4096
        (self.backup / ler.HEAD_NAME).write_bytes(gzip.compress(data))
        original = ler.HEAD_SHA256
        ler.HEAD_SHA256 = hashlib.sha256(data).hexdigest()
        self.addCleanup(setattr, ler, 'HEAD_SHA256', original)
        with self.assertRaisesRegex(ValueError, 'expected 8388608'):
            ler.read_head(self.backup)

    def test_cli_writes_only_when_the_digest_matches(self):
        loader = build_loader(8192)
        data = head(loader)
        (self.backup / ler.HEAD_NAME).write_bytes(gzip.compress(data))
        original = ler.HEAD_SHA256
        ler.HEAD_SHA256 = hashlib.sha256(data).hexdigest()
        self.addCleanup(setattr, ler, 'HEAD_SHA256', original)
        want = hashlib.sha256(head(loader)[BASE:BASE + 16 + len(loader)]).hexdigest()
        code = ler.main(['--backup', str(self.backup), '--out', str(self.out), '--expect', want])
        self.assertEqual(code, 0)
        self.assertEqual(self.out.read_bytes(), head(loader)[BASE:BASE + 16 + len(loader)])

    def test_cli_refuses_a_wrong_expectation_and_writes_nothing(self):
        loader = build_loader(8192)
        data = head(loader)
        (self.backup / ler.HEAD_NAME).write_bytes(gzip.compress(data))
        original = ler.HEAD_SHA256
        ler.HEAD_SHA256 = hashlib.sha256(data).hexdigest()
        self.addCleanup(setattr, ler, 'HEAD_SHA256', original)
        code = ler.main(['--backup', str(self.backup), '--out', str(self.out),
                         '--expect', '0' * 64])
        self.assertEqual(code, 1)
        self.assertFalse(self.out.exists())


if __name__ == '__main__':
    unittest.main()
