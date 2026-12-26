"""scripts/docs/check_repository_map.py: every tracked file must be described.

The guard is the only thing standing between "a file exists" and "someone
knows why". Its own behaviour is cheap to test with a synthetic git repository,
so a regression in it (for example, a path type that is never flagged) fails
here instead of shipping an undocumented file. No network, temporary
directories only.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/docs'))
import check_repository_map as check  # noqa: E402
sys.path.pop(0)


class RepositoryMapTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='nexus-map-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.map = self.root / 'docs/REPOSITORY_MAP.md'
        self.map.parent.mkdir()

    def run_guard(self, tracked, text):
        self.map.write_text(text, encoding='utf-8')
        with patch.object(check, 'ROOT', self.root), patch.object(check, 'MAP', self.map), \
                patch.object(check, 'tracked', return_value=tracked):
            return check.main()

    def test_fully_described_tracked_files_pass(self):
        tracked = ['README.md', 'docs/README.md', 'docs/a/one.py', 'docs/a/two.py',
                   'tests/build/test_one.py', 'release/notes.md',
                   'docs/REPOSITORY_MAP.md']
        text = ('| `README.md` | overview |\n'
                '`docs/README.md` index\n'
                '`docs/a/` holds two files\n'
                '`tests/build/` suite\n'
                '## `release/`\n')
        self.assertEqual(self.run_guard(tracked, text), 0)

    def test_full_path_also_satisfies_the_guard(self):
        # A row may name the directory form instead of the file name.
        self.assertEqual(self.run_guard(['docs/a/one.py'], '| `docs/a/one.py` | row |\n'), 0)

    def test_undescribed_additions_are_reported(self):
        tracked = ['README.md', 'scripts/new-tool.py', 'kernel/configs/extra.config',
                   '.github/workflows/second.yml']
        status = self.run_guard(tracked, '| `README.md` | overview |\n')
        self.assertEqual(status, 1)

    def test_grouped_directories_still_need_their_directory_row(self):
        # Grouped paths are accepted only when the exact parent directory as
        # ``dir/`` appears, so a loose mention of the file does not count.
        self.assertEqual(self.run_guard(['tests/build/test_one.py'], 'nothing\n'), 1)
        self.assertEqual(self.run_guard(['tests/build/test_one.py'], '`tests/build/` suite\n'), 0)
        self.assertEqual(self.run_guard(['tests/build/test_one.py'], '`tests/` grouped\n'), 1)

    def test_documented_but_untracked_files_do_not_mask_gaps(self):
        # Describing a file that is not tracked is harmless only for the file
        # that does not exist; the tracked file still needs its own row.
        self.assertEqual(self.run_guard(['scripts/new.py'], 'scripts/other.py\n'), 1)

    def test_empty_repository_is_clean(self):
        self.assertEqual(self.run_guard([], 'anything\n'), 0)

    def test_missing_map_file_is_an_error_not_a_pass(self):
        with patch.object(check, 'ROOT', self.root), patch.object(check, 'MAP', self.map), \
                patch.object(check, 'tracked', return_value=[]):
            with self.assertRaises(OSError):
                check.main()


class RealRepositoryTest(unittest.TestCase):
    def test_the_real_map_describes_every_tracked_file(self):
        """The repository this test ships in must pass its own guard."""
        result = subprocess.run([sys.executable, '-I', '-B', str(check.__file__)],
                                capture_output=True, text=True, timeout=60, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('every tracked file is described', result.stdout)


if __name__ == '__main__':
    unittest.main()
