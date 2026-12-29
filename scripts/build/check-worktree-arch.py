#!/usr/bin/env python3
"""Fail if any resolved kernel config in a work tree was generated for another arch.

Why this exists: twice in this project a stale `# Linux/x86` config sitting in an
arm64 build directory was read as if it described the arm64 Image beside it. Once it
nearly condemned a good kernel; once it reported every arm64 symbol as "unset",
which looked like a finding and was nonsense. Both times the file was real, current,
and about a different build — so no amount of care about "is the file there" helps.

The build scripts are not affected: each run creates a fresh output directory and
regenerates the config from fragments. The hazard is analysis, which is exactly what
a mechanical check fixes.

Usage: check-worktree-arch.py ROOT [--expect arm64]
Exit: 0 every config is the expected architecture, 1 at least one is not,
      2 usage or read error.
"""
import re
import sys
from pathlib import Path

HEADER = re.compile(r'# Linux/([A-Za-z0-9_]+) \S+ Kernel Configuration')
NAMES = ('.config', '.config.old')


def configs(root: Path):
    """Every resolved kernel config under `root`, with the architecture it claims."""
    for path in sorted(root.rglob('*')):
        if path.name not in NAMES or not path.is_file():
            continue
        try:
            head = path.read_text(errors='replace').splitlines()[:4]
        except OSError:
            continue
        arch = None
        for line in head:
            m = HEADER.fullmatch(line.strip())
            if m:
                arch = m[1]
                break
        yield path, arch


def main(argv):
    if not argv:
        print('usage: check-worktree-arch.py ROOT [--expect arm64]', file=sys.stderr)
        return 2
    root = Path(argv[0])
    expect = 'arm64'
    if '--expect' in argv:
        expect = argv[argv.index('--expect') + 1]
    if not root.is_dir():
        print(f'{root}: not a directory', file=sys.stderr)
        return 2

    bad = []
    total = 0
    for path, arch in configs(root):
        total += 1
        if arch != expect:
            bad.append((path, arch))

    print(f'configs found: {total}, expected {expect}')
    if not bad:
        print(f'ARCH CHECK: PASS — every config is {expect}')
        return 0
    for path, arch in bad:
        print(f'  WRONG ARCH  {arch or "no header":<10} {path}')
    print(f'ARCH CHECK: FAIL — {len(bad)} config(s) are not {expect}')
    print('A config for another architecture cannot describe an arm64 artifact; do not')
    print('read it as evidence. The arm64 copy in the same directory is usually .config.old.')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
