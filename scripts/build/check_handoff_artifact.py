#!/usr/bin/env python3
"""Check that the handoff artifact recorded in the docs matches a real file.

The handoff document names one artifact by size and SHA-256. A typo there, or a
document edited without rebuilding, would send an operator to a file that is not
the one that was verified. This check compares the recorded values against a
supplied path and fails on any mismatch.

Usage:
    check_handoff_artifact.py PATH

Exits 0 when the file matches the recorded size and digest, 1 on mismatch, and
2 when the document or the file cannot be read or the record is malformed.
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / 'docs/recovery/HARDWARE_HANDOFF_STEPS.md'
RECORD = re.compile(
    r'\*\*Artifact \(final[^)]*\):\*\*\s*`([^`]+)`,\s*([\d,]+)\s*bytes,\s*SHA-256\s*`([0-9a-f]{64})`')


def recorded(doc=None):
    doc = Path(doc) if doc is not None else DOC
    text = doc.read_text(encoding='utf-8')
    match = RECORD.search(text)
    if not match:
        raise ValueError('no final artifact record found in the handoff document')
    name, size, digest = match.group(1), int(match.group(2).replace(',', '')), match.group(3)
    return name, size, digest


def digest_of(path):
    state = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            state.update(block)
    return state.hexdigest()


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-5], file=sys.stderr)
        return 2
    path = Path(argv[1])
    try:
        name, size, want = recorded()
        actual_size = path.stat().st_size
        actual = digest_of(path)
    except (OSError, ValueError) as error:
        print(f'INVALID: {error}', file=sys.stderr)
        return 2
    problems = []
    if actual_size != size:
        problems.append(f'size {actual_size} != recorded {size}')
    if actual != want:
        problems.append(f'SHA-256 {actual} != recorded {want}')
    if problems:
        print(f'HANDOFF ARTIFACT MISMATCH for {path}:')
        for line in problems:
            print('  ' + line)
        return 1
    print(f'HANDOFF ARTIFACT OK: {name} {actual_size} bytes {actual}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
