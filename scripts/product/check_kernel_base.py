#!/usr/bin/env python3
"""Check resolved Kconfig values against the Android 14 FCM 8 Linux 6.1 base offline."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET


# AOSP kernel/configs, android-14.0.0_r67, u/android-6.1/android-base.config
BASE_SHA256 = '2d8004e182a0ac0d1aff7bbafb46dfbd05e8d22e03fdecca7d3e2b5c1f50f5c8'
CONDITIONAL_SHA256 = '69c74f73b5d7021e03f6d825d1fbefc988b0cb26db7965c5caac03ba2b28122e'
KEY = r'CONFIG_[A-Za-z0-9_]+'
ASSIGN = re.compile(rf'({KEY})=(y|m|n|-?[0-9]+|0[xX][0-9a-fA-F]+|"(?:[^"\\]|\\.)*")')
DISABLED = re.compile(rf'# ({KEY}) is not set')


def parse(data, path):
    values = {}
    for number, raw in enumerate(data.decode('utf-8').splitlines(), 1):
        line = raw.strip()
        if not line or (line.startswith('#') and not re.match(r'#\s*CONFIG_', line)):
            continue
        if match := DISABLED.fullmatch(line):
            key, value = match[1], 'n'
        elif match := ASSIGN.fullmatch(line):
            key, value = match.groups()
        else:
            raise ValueError(f'{path}:{number}: invalid Kconfig entry')
        if key in values:
            raise ValueError(f'{path}:{number}: duplicate {key}')
        values[key] = value
    if not values:
        raise ValueError(f'{path}: no Kconfig entries')
    return values


def apply_groups(data, actual, required):
    if hashlib.sha256(data).hexdigest() != CONDITIONAL_SHA256:
        raise ValueError('unexpected conditional XML SHA-256')
    if actual.get('CONFIG_ARM64') != 'y':
        raise ValueError('expected ARM64 resolved config')
    # Upstream supplies sibling XML fragments. All values at this pin are bool.
    root = ET.fromstring(b'<root>' + data + b'</root>')
    matched = 0
    for group in root.findall('group'):
        if not all(actual.get(c.findtext('key'), 'n') == c.findtext('value')
                   for c in group.findall('conditions/config')):
            continue
        matched += 1
        for item in group.findall('config'):
            key, value = item.findtext('key'), item.findtext('value')
            if required.setdefault(key, value) != value:
                raise ValueError(f'conflicting requirements for {key}')
    return matched


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True, help='pinned android-base.config')
    parser.add_argument('--conditional', type=Path, help='pinned android-base-conditional.xml for ARM64')
    parser.add_argument('config', type=Path, help='full resolved kernel .config')
    args = parser.parse_args(argv)
    try:
        base = args.base.read_bytes()
        if hashlib.sha256(base).hexdigest() != BASE_SHA256:
            raise ValueError(f'{args.base}: expected Android base SHA-256 {BASE_SHA256}')
        required = parse(base, args.base)
        data = args.config.read_bytes()
        actual = parse(data, args.config)
        groups = apply_groups(args.conditional.read_bytes(), actual, required) if args.conditional else None
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2

    # libvintf KernelInfo::matchKernelConfigs accepts absence for tristate n.
    mismatches = [
        {'key': key, 'expected': value, 'actual': actual.get(key)}
        for key, value in sorted(required.items()) if actual.get(key, 'n') != value
    ]
    print(json.dumps({
        'scope': 'Android 14 FCM 8 Linux 6.1 ' + ('ARM64 base and conditions' if args.conditional else 'unconditional base only'),
        'matched_groups': groups,
        'conditional_sha256': CONDITIONAL_SHA256 if args.conditional else None,
        'base_sha256': BASE_SHA256,
        'config_sha256': hashlib.sha256(data).hexdigest(),
        'required': len(required),
        'mismatch_count': len(mismatches),
        'mismatches': mismatches,
    }, indent=2))
    return 1 if mismatches else 0


if __name__ == '__main__':
    sys.exit(main())
