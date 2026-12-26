#!/usr/bin/env python3
"""Fail when a tracked file is missing from docs/REPOSITORY_MAP.md.

The map is the answer to "what is this file". A file without a row is a defect,
so this check runs in CI and before a commit. It checks presence of the file's
name in the map text, which tolerates the grouped tables (tests, docs
directories) without demanding a row per file.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / 'docs/REPOSITORY_MAP.md'
# Files that are intentionally not enumerated individually in the map.
GROUPED = (
    'docs/', 'tests/', 'release/', 'bootloader/',
)


def tracked():
    out = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True,
                         text=True, check=True).stdout
    return [line for line in out.splitlines() if line]


def main():
    text = MAP.read_text(encoding='utf-8')
    missing = []
    for path in tracked():
        if path == 'docs/REPOSITORY_MAP.md':
            continue
        name = Path(path).name
        if name in text or path in text:
            continue
        if path.startswith(GROUPED) and Path(path).parent.as_posix() + '/' in text:
            continue
        missing.append(path)
    if missing:
        print('REPOSITORY MAP: {} file(s) not described'.format(len(missing)))
        for path in missing:
            print('  ' + path)
        print('Add a row to docs/REPOSITORY_MAP.md or group the directory.')
        return 1
    print('REPOSITORY MAP: every tracked file is described')
    return 0


if __name__ == '__main__':
    sys.exit(main())
