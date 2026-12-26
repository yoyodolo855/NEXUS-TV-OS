"""Exercise the compiled guard against independent hashlib fixtures.

Usage: python3 -B test_artifact_guard.py TARGET/RELEASE/GUARD_BINARY

The binary is positional by design: this file is run directly (here and in CI),
not through ``unittest discover``, because it cannot build the Rust target. CI
passes the binary it has just built and validated. ``discover`` reuses a target
build if one exists; otherwise the tests skip and print the command to use. The
direct entry point also prints that message when no binary was supplied.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

# Internal handle for the positional argument; tests read _guard_binary.
_guard_binary = None


def _set_binary(path):
    """Point the tests at a binary. Raises SystemExit with a clear message."""
    global _guard_binary
    try:
        _guard_binary = Path(path).resolve(strict=True)
    except OSError as error:
        raise SystemExit(f'test_artifact_guard.py: guard binary not usable: {error}; '
                         'build tools/nexus-artifact-guard first')
    return _guard_binary


def _discovered():
    """A built debug or release guard under this checkout, for ``discover`` runs.

    This is a convenience for a local ``unittest discover``; CI passes an
    explicit path so that the binary it validated is the binary it tests.
    """
    root = Path(__file__).resolve().parents[2]
    targets = [root / 'tools/nexus-artifact-guard/target' / profile / 'nexus-artifact-guard'
               for profile in ('release', 'debug')]
    return next((path for path in targets if path.is_file()), None)


class GuardTest(unittest.TestCase):
    """Skips unless a binary was supplied; see main()."""

    def setUp(self):
        global _guard_binary
        if _guard_binary is None:
            _guard_binary = _discovered()
        if _guard_binary is None:
            self.skipTest('no guard binary: pass TARGET/RELEASE/NEXUS-ARTIFACT-GUARD '
                          'when running this file directly, or build one below')
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'release'
        self.root.mkdir()
        self.manifest = self.root / 'manifest.tsv'
        self.image = self.root / 'boot.img'
        self.image.write_bytes(b'abc')
        self.row = 'boot.img\t3\t' + hashlib.sha256(b'abc').hexdigest()
        self.manifest.write_text(self.row)

    def check(self, count=None):
        result = subprocess.run([str(_guard_binary), self.root, self.manifest], capture_output=True,
                                text=True, timeout=10)
        if count is None:
            self.assertEqual(result.returncode, 1, result)
            self.assertEqual(result.stdout, '')
            self.assertIn('NEXUS_ARTIFACT_GUARD: FAIL:', result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {'status': 'PASS', 'artifacts': count})

    def test_stream(self):
        rows = ['# public test fixtures', self.row]
        (self.root / 'cert').mkdir()
        # SHA-256 block boundaries: 55/56, 63/64/65 and 65535/65536/65537.
        for size in (0, 55, 56, 63, 64, 65, 65535, 65536, 65537):
            name = f'cert/{size}.pub.pem'
            data = b'x' * size
            (self.root / name).write_bytes(data)
            rows.append(f'{name}\t{size}\t{hashlib.sha256(data).hexdigest().upper()}')
        self.manifest.write_text('\n'.join(rows))
        self.check(len(rows) - 1)

    def test_tamper(self):
        self.check(1)
        for data in (b'abd', b'abcd'):
            self.image.write_bytes(data)
            self.check()

    def test_manifest(self):
        for text in ('', '# nothing', self.row + '\n' + self.row, self.row[:-1],
                     self.row + '\t', self.row.replace('3\t', '+3\t'),
                     self.row.replace('boot.img', './boot.img'), 'x' * 1048577):
            self.manifest.write_text(text)
            self.check()

    def test_paths(self):
        (self.root / 'sub').mkdir()
        (self.root / 'alias').symlink_to('sub')
        (self.root / 'sub/boot.img').write_bytes(b'abc')
        (self.root / 'link').symlink_to('boot.img')
        (self.root.parent / 'boot.img').write_bytes(b'abc')
        for name in ('avb.pem', 'key.PK8', 'secret.key', 'signing_key.img'):
            (self.root / name).write_bytes(b'abc')
            self.manifest.write_text(self.row.replace('boot.img', name))
            self.check()
        for name in ('link', 'alias/boot.img', '../boot.img', str(self.image), 'sub'):
            self.manifest.write_text(self.row.replace('boot.img', name))
            self.check()
        self.manifest.write_text(self.row)
        target = self.manifest.rename(self.root / 'real')
        self.manifest.symlink_to(target)
        self.check()


def main():
    usage = 'usage: test_artifact_guard.py TARGET/RELEASE/NEXUS-ARTIFACT-GUARD (build it first)'
    if len(sys.argv) <= 1:
        raise SystemExit(usage)
    path = _set_binary(sys.argv.pop(1))
    # A skipped guard suite must never look like a pass: CI runs this directly,
    # and a silent skip would hide that the binary is absent or broken.
    result = unittest.main(exit=False, verbosity=2).result
    if result.skipped:
        raise SystemExit(f'{path}: guard tests skipped unexpectedly; {usage}')
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == '__main__':
    main()
