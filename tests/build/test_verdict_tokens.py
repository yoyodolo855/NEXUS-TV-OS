"""Every success token must be printed last, once, and under `set -e`.

`run-verdict.sh` treats a pass token as a verdict. That is only sound if the
script prints it after all of its verification, and aborts before reaching it
when a check fails. Two ways to break it:

  * echo the token before a later check, so a failing build still prints it;
  * omit `set -e`, so a failing command does not abort the script.

Both are silent: the build fails and the token still appears. This test pins the
invariant for every build script.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'scripts/build'

# An echoed success token: a bare DONE marker or the static-check verdict.
DONE = re.compile(r"^\s*echo\s+['\"]?([A-Z][A-Z0-9_]*_DONE)", re.MULTILINE)


def shell_scripts():
    return sorted(SCRIPTS.glob('*.sh'))


def meaningful_lines(text):
    """Lines that are neither blank nor a comment, in order."""
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        out.append((number, stripped))
    return out


class VerdictTokenTests(unittest.TestCase):
    def test_every_build_script_aborts_on_error(self):
        offenders = []
        for path in shell_scripts():
            text = path.read_text(encoding='utf-8')
            if not DONE.search(text):
                # No success token, so nothing to withhold; run-verdict.sh is the
                # wrapper itself and must not use -e.
                continue
            first = next((l.strip() for l in text.splitlines() if l.strip().startswith('set ')), '')
            # Options are a cluster such as -euo or -eu; -e must be inside it.
            if not re.match(r'^set\s+-[a-z]*e', first):
                offenders.append(f'{path.name}: {first or "<no set>"}')
        self.assertEqual(offenders, [],
                         'scripts without `set -e` cannot be trusted to withhold '
                         'their success token')

    def test_success_tokens_are_unique_per_script(self):
        for path in shell_scripts():
            text = path.read_text(encoding='utf-8')
            tokens = DONE.findall(text)
            for token in set(tokens):
                with self.subTest(script=path.name, token=token):
                    self.assertEqual(tokens.count(token), 1,
                                     f'{token} is echoed {tokens.count(token)} times')

    def test_success_tokens_are_the_last_statement(self):
        for path in shell_scripts():
            text = path.read_text(encoding='utf-8')
            if not DONE.search(text):
                continue
            lines = meaningful_lines(text)
            # Trailing 'fi'/'}' closers are allowed after the token only if the
            # token is inside that block; otherwise it must be the final line.
            self.assertTrue(lines, path.name)
            _, last = lines[-1]
            with self.subTest(script=path.name):
                # The final statement must itself publish the token. A trailing
                # `echo something_else` still ends with "echo", so merely
                # checking for an echo let an extra check slip in after the
                # verdict; require the token in that last line.
                self.assertTrue(DONE.search(last),
                                f'last statement is {last!r}, so {path.name} does '
                                'work after its success token')

    def test_the_wrapper_itself_is_not_credited(self):
        # run-verdict.sh prints the verdict; it has no DONE token of its own.
        found = DONE.findall((SCRIPTS / 'run-verdict.sh').read_text(encoding='utf-8'))
        self.assertEqual(found, [])

    def test_the_audit_finds_the_known_tokens(self):
        found = set()
        for path in shell_scripts():
            found.update(DONE.findall(path.read_text(encoding='utf-8')))
        for expected in ('RAMDISK_DONE', 'LAYOUT_ONLY_DONE', 'DIAGNOSTIC_KERNEL_DONE',
                         'KERNEL_DONE', 'DTB_DONE', 'WIFI_DONE', 'PACKED_PAYLOADS_DONE'):
            self.assertIn(expected, found)


if __name__ == '__main__':
    unittest.main()
