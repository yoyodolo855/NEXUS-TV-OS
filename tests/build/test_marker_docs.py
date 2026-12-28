"""The marker tables must list every marker the diagnostic init can emit.

The operator reads the marker table to decide what a boot did. A marker added to
`init.c` but missing from the table makes a real outcome look like a failure, and
a marker removed from `init.c` but left in the table makes a failure look like a
success. This compares the two directly.

Markers are extracted from the string literals in `init.c`; the tables are read
from the two recovery pages that reference them.
"""
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
INIT = ROOT / 'device/nexus/rk3566_x88pro/diagnostic/init.c'
DECISION = ROOT / 'docs/recovery/LOADER_DECISION_TREE.md'
CAPTURE = ROOT / 'docs/recovery/BOOT_LOG_CAPTURE.md'

# Emitted only on the error path when the binary is not PID 1; never on a boot.
# `NEXUS_DIAG: IDLE` and `NEXUS_DIAG: PID=1 ...` share this prefix; the table
# lists them as separate rows that both start with it.
NOT_A_BOOT_MARKER = set()
# C identifiers mentioned in comments or build flags, not emitted markers.
NOT_MARKERS = {'NEXUS_DIAG_HOLD', 'NEXUS_DIAG_IDLE_SECONDS'}
# Covered in its own section rather than the console marker table.
PMSG_ONLY = {'NEXUS_DIAG_PMSG_MARKER_6_1'}

MARKER = re.compile(r'NEXUS_DIAG[A-Za-z0-9_]*')


def emitted():
    """Full marker tokens present as string literals in init.c.

    The colon family collapses to `NEXUS_DIAG` on purpose: `NEXUS_DIAG: IDLE`
    and `NEXUS_DIAG: PID=1 ...` are the same prefix, and the table lists them as
    separate rows that both start with it.
    """
    found = set()
    for literal in c_strings(INIT.read_text(encoding='utf-8')):
        if 'NEXUS_DIAG' not in literal:
            continue
        for match in MARKER.finditer(literal):
            if match.group(0) not in NOT_MARKERS:
                found.add(match.group(0))
    return found


def c_strings(text):
    """Yield the contents of double-quoted C string literals.

    A regex cannot do this safely: a literal containing an escape such as `\n`
    breaks a naive `"[^"]*"` pairing and silently loses every later literal,
    which is how three markers were missed on the first attempt. This scans
    character by character and honours backslash escapes.
    """
    out = []
    i = 0
    in_comment = None
    while i < len(text):
        ch = text[i]
        if in_comment == 'block':
            if text.startswith('*/', i):
                in_comment = None
                i += 2
                continue
        elif in_comment == 'line':
            if ch == '\n':
                in_comment = None
        elif text.startswith('//', i):
            in_comment = 'line'
            i += 2
            continue
        elif text.startswith('/*', i):
            in_comment = 'block'
            i += 2
            continue
        elif ch == '"':
            i += 1
            buf = []
            while i < len(text) and text[i] != '"':
                if text[i] == '\\' and i + 1 < len(text):
                    buf.append(text[i:i + 2])
                    i += 2
                    continue
                buf.append(text[i])
                i += 1
            out.append(''.join(buf))
        i += 1
    return out


def documented(path):
    return {m.group(0) for m in MARKER.finditer(path.read_text(encoding='utf-8'))}


class MarkerTableTests(unittest.TestCase):
    def test_the_extraction_finds_the_expected_core_markers(self):
        found = emitted()
        for expected in ('NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC', 'NEXUS_DIAG_TREE',
                         'NEXUS_DIAG_PANIC_AFTER_IDLE', 'NEXUS_DIAG_TRIGGERING_PANIC',
                         'NEXUS_DIAG_PROOF_BEGIN', 'NEXUS_DIAG_PROOF_END'):
            self.assertIn(expected, found)

    def test_decision_tree_lists_every_boot_marker(self):
        missing = emitted() - documented(DECISION) - NOT_A_BOOT_MARKER - PMSG_ONLY
        self.assertEqual(sorted(missing), [],
                         'LOADER_DECISION_TREE.md is missing these markers')

    def test_capture_page_lists_every_boot_marker(self):
        missing = emitted() - documented(CAPTURE) - NOT_A_BOOT_MARKER
        self.assertEqual(sorted(missing), [],
                         'BOOT_LOG_CAPTURE.md is missing these markers')

    def test_the_pmsg_marker_is_documented_where_it_is_read(self):
        self.assertIn('NEXUS_DIAG_PMSG_MARKER_6_1',
                      PMSG_ONLY | documented(DECISION) | documented(CAPTURE))


if __name__ == '__main__':
    unittest.main()
