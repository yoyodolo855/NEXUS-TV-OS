"""Compare an offline Android package listing with a reviewed factory profile."""

import argparse
import json
from pathlib import Path
import re
import sys


CONFIG = Path(__file__).resolve().parents[2] / 'config' / 'product'
PACKAGE = re.compile(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)*')


def read_ids(path, inventory=False):
    ids = set()
    with path.open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            line = line.strip()
            if not line or (not inventory and line.startswith('#')):
                continue
            if inventory:
                if not line.startswith('package:'):
                    raise ValueError(f'{path}:{number}: expected package:ID')
                line = line[len('package:'):]
            if not PACKAGE.fullmatch(line) or line in ids:
                raise ValueError(f'{path}:{number}: invalid or duplicate package ID')
            ids.add(line)
    if not ids:
        raise ValueError(f'{path}: empty package list')
    return ids


def audit(args):
    excluded = read_ids(CONFIG / 'excluded.txt')
    core = read_ids(CONFIG / 'play-core.txt')
    base = read_ids(args.base)
    installed = read_ids(args.inventory, inventory=True)
    if 'android' not in base:
        raise ValueError('base must include the framework package android')
    if base & (excluded | core) or any(p.startswith('com.google.') for p in base):
        raise ValueError('base contains an excluded or Google-reserved package')
    if args.profile == 'licensed-play':
        if not args.dependencies:
            raise ValueError('licensed-play requires a reviewed dependency list')
        deps = read_ids(args.dependencies)
        if deps & (base | excluded) or not core <= deps:
            raise ValueError('dependencies overlap base/exclusions or lack Play core')
    else:
        if args.dependencies:
            raise ValueError('minimal does not accept Play dependencies')
        deps = set()
        excluded |= core | {p for p in installed if p.startswith('com.google.')}

    expected = base | deps
    findings = {
        'missing': sorted(expected - installed),
        'excluded': sorted(installed & excluded),
        'unreviewed': sorted(installed - expected - excluded),
    }
    failed = any(findings.values())
    print(json.dumps(dict(findings, profile=args.profile, installed=len(installed),
                          status='FAIL' if failed else 'PASS'), sort_keys=True))
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=['minimal', 'licensed-play'], required=True)
    parser.add_argument('--base', type=Path, required=True, help='reviewed non-Google IDs')
    parser.add_argument('--dependencies', type=Path, help='approved Play-only IDs')
    parser.add_argument('inventory', type=Path, help='saved pm list packages output')
    try:
        return audit(parser.parse_args())
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    sys.exit(main())
