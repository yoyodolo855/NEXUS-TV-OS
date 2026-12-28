"""Exercise the handoff-artifact guard against the real document."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/build/check_handoff_artifact.py'
SPEC = importlib.util.spec_from_file_location('handoff', SCRIPT)
handoff = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(handoff)


class RecordTests(unittest.TestCase):
    def test_the_repository_record_parses(self):
        name, size, digest = handoff.recorded()
        self.assertTrue(name.endswith('.img'))
        self.assertGreater(size, 1 << 20)
        self.assertRegex(digest, r'^[0-9a-f]{64}$')

    def test_a_document_without_a_record_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / 'doc.md'
            doc.write_text('# nothing here\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                handoff.recorded(doc)


class GuardTests(unittest.TestCase):
    def setUp(self):
        self._doc = handoff.DOC
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        # A small file with the real record rewritten to describe it.
        self.payload = self.dir / 'layout.img'
        self.payload.write_bytes(b'nexus-handoff-fixture')
        self.size = self.payload.stat().st_size
        self.digest = hashlib.sha256(self.payload.read_bytes()).hexdigest()
        self.doc = self.dir / 'doc.md'
        self.doc.write_text(
            f'**Artifact (final, rebuilt):** `layout.img`, {self.size:,} bytes, '
            f'SHA-256\n`{self.digest}`.\n', encoding='utf-8')

    def tearDown(self):
        handoff.DOC = self._doc

    def run_guard(self, path):
        handoff.DOC = self.doc
        return handoff.main(['prog', str(path)])

    def test_matching_file_passes(self):
        self.assertEqual(self.run_guard(self.payload), 0)

    def test_wrong_size_fails(self):
        self.payload.write_bytes(b'x' * (self.size + 1))
        self.assertEqual(self.run_guard(self.payload), 1)

    def test_wrong_digest_fails(self):
        # Same length, different bytes: only the digest can catch it.
        self.payload.write_bytes(b'NEXUS-HANDOFF-FIXTURE')
        self.assertEqual(len(self.payload.read_bytes()), self.size)
        self.assertEqual(self.run_guard(self.payload), 1)

    def test_missing_file_is_invalid(self):
        self.assertEqual(self.run_guard(self.dir / 'absent.img'), 2)

    def test_missing_document_names_the_workaround(self):
        missing = self.dir / 'absent.md'
        with self.assertRaisesRegex(ValueError, 'pass --doc'):
            handoff.recorded(missing)

    def test_doc_option_points_at_an_external_checkout(self):
        self.assertEqual(
            handoff.main(['prog', str(self.payload), '--doc', str(self.doc)]), 0)

    def test_doc_option_without_a_value_is_invalid(self):
        self.assertEqual(handoff.main(['prog', str(self.payload), '--doc']), 2)

    def test_missing_argument_is_invalid(self):
        self.assertEqual(handoff.main(['prog']), 2)


if __name__ == '__main__':
    unittest.main()
