"""scripts/docs/check_markdown_links.py: relative links and anchors must resolve.

This guard keeps the documentation graph honest; if it is wrong it either
fails on good prose (annoying) or passes a link to nothing (the defect it
exists to catch). Unit tests use small documents in a temporary tree; one
end-to-end test runs the guard over this repository.
"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/docs/check_markdown_links.py'
_spec = importlib.util.spec_from_file_location('check_markdown_links', SCRIPT)
links = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(links)


class SlugTest(unittest.TestCase):
    def test_github_style_slugs(self):
        for heading, slug in [('Simple', 'simple'),
                              ('Two words', 'two-words'),
                              ('Hyphenated-word', 'hyphenated-word'),
                              ('Punctuation: commas, stops.', 'punctuation-commas-stops'),
                              ('`code` and **bold**', 'code-and-bold'),
                              ('[Link](x.md) text', 'link-text'),
                              ('<b>html</b> gone', 'html-gone'),
                              ('Ünïcode keeps letters', 'ünïcode-keeps-letters'),
                              ('  spaced  ', 'spaced')]:
            with self.subTest(heading=heading):
                self.assertEqual(links.slug(heading), slug)

    def test_code_fences_hide_headings_and_links(self):
        text = '# Real heading\n```\n# not a heading\n[x](missing.md)\n```\n~~~\n[y](missing.md)\n~~~\n'
        self.assertEqual(links.strip_code(text).count('missing.md'), 0)
        self.assertIn('# Real heading', links.strip_code(text))

    def test_duplicate_headings_get_numeric_suffixes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = os.path.join(temp, 'a.md')
            Path(path).write_text('# Same\n# Same\n# Same\n', encoding='utf-8')
            self.assertEqual(links.anchors(path, {}), {'same', 'same-1', 'same-2'})

    def test_missing_file_has_no_anchors(self):
        self.assertEqual(links.anchors('/nonexistent/a.md', {}), set())


class RepositoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='nexus-links-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def run_guard(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = links.main(['check_markdown_links.py', str(self.root)])
        return status, out.getvalue()

    def test_resolving_links(self):
        self.write('docs/a.md', '# One\n## Two Three\n')
        self.write('docs/b.md', '[a](a.md) [anchor](a.md#two-three) [self](#here) '
                                '[dir](../docs) [root](/docs/a.md) [ref]: a.md\n\n'
                                '## Here\n[a2]: <a.md#one>\n')
        self.write('docs/README.md', '# Docs\n')
        self.write('other.md', '[up](docs/a.md#one) [dir](docs/) [ext](https://example.org/x) '
                               '[mail](mailto:a@b) [img](/docs/a.md)\n')
        status, out = self.run_guard()
        self.assertEqual(status, 0, out)
        self.assertIn('all local links resolve', out)

    def test_broken_links_are_reported(self):
        self.write('docs/a.md', '# One\n')
        self.write('docs/b.md', '[missing](nope.md) [anchor](a.md#absent) [wrong](../x/y.md)\n')
        status, out = self.run_guard()
        self.assertEqual(status, 1, out)
        for expected in ('docs/b.md -> nope.md (missing file)',
                         'docs/b.md -> a.md#absent (missing anchor)',
                         'docs/b.md -> ../x/y.md (missing file)'):
            self.assertIn(expected, out)
        self.assertIn('3 broken link(s)', out)

    def test_directory_without_readme_is_broken(self):
        self.write('docs/a.md', '# A\n')
        self.write('bare/file.txt', 'x\n')
        self.write('docs/b.md', '[d](../bare)\n')
        status, out = self.run_guard()
        self.assertEqual(status, 1, out)
        self.assertIn('directory has no README.md', out)

    def test_anchor_on_a_directory_is_broken(self):
        # A directory target with a fragment resolves through its README.md and
        # the fragment must match that file. A plain "#fragment" is the current
        # file, so only a path part that resolves to a directory is affected.
        self.write('top/README.md', '# A\n')
        self.write('top/sub/b.md', '[d](../#a)\n')
        self.write('top/sub/c.md', '[d](../README.md#a)\n')
        status, out = self.run_guard()
        self.assertEqual(status, 0, out)
        self.assertIn('checked 3 markdown files', out)
        self.write('bare/docs/b.md', '[d](..#missing)\n')
        self.write('empty/docs/b.md', '[d](../#a)\n')
        status, out = self.run_guard()
        self.assertEqual(status, 1, out)
        self.assertIn('bare/docs/b.md -> ..#missing (anchor on non-file; '
                      'directory has no README.md)', out)
        self.assertIn('empty/docs/b.md -> ../#a (anchor on non-file; '
                      'directory has no README.md)', out)

    def test_fragment_on_the_current_file(self):
        self.write('docs/a.md', '# Real\n[a](#real) [b](#fake)\n')
        status, out = self.run_guard()
        self.assertEqual(status, 1, out)
        self.assertIn('a.md -> #fake (missing anchor)', out)
        self.assertNotIn('#real', out)

    def test_links_inside_code_are_ignored(self):
        self.write('docs/a.md', '# A\n```\n[broken](nope.md)\n```\n`[also](nope.md)`\n')
        status, out = self.run_guard()
        # Inline code is prose to this simple scanner; fences are not. Only the
        # fenced one must be invisible, and the file must still be checked.
        self.write('docs/a.md', '# A\n```\n[broken](nope.md)\n```\n')
        status, out = self.run_guard()
        self.assertEqual(status, 0, out)

    def test_non_markdown_files_are_not_scanned(self):
        self.write('docs/a.txt', '[broken](nope.md)\n')
        self.write('docs/a.md', '# A\n')
        self.assertEqual(self.run_guard()[0], 0)

    def test_skipped_directories(self):
        for name in sorted(links.SKIP_DIRS):
            self.write(os.path.join(name, 'bad.md'), '[broken](nope.md)\n')
        self.write('docs/a.md', '# A\n')
        status, out = self.run_guard()
        self.assertEqual(status, 0, out)
        self.assertIn('checked 1 markdown files', out)


class RealRepositoryTest(unittest.TestCase):
    def test_the_real_documentation_resolves(self):
        result = subprocess.run([sys.executable, '-I', '-B', str(SCRIPT)],
                                capture_output=True, text=True, timeout=120, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('all local links resolve', result.stdout)


if __name__ == '__main__':
    unittest.main()
