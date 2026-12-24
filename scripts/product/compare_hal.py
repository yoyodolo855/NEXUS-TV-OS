#!/usr/bin/env python3
"""Compare selected HAL declarations with pinned framework matrix rows offline."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


DIGESTS = {
    '8': '9c9058e7ed1b88454fbbbd7016921bdbb27879ea95f9ad3b17ab61e83c646a1a',
    '202604': '7520169c1cba424847daa97f3301a8b7bb25aba9556437f37d5eb36a9196ccc2',
}

# Selected facts from compatibility_matrix.<level>.xml. A leading ~ marks a regex.
# Key: (format, android.hardware suffix, interface); value: (versions, instances).
ALLOC = ('aidl', 'graphics.allocator', 'IAllocator')
COMPOSER = ('aidl', 'graphics.composer3', 'IComposer')
MAPPER = ('hidl', 'graphics.mapper', 'IMapper')
C2 = ('hidl', 'media.c2', 'IComponentStore')
HCI = ('hidl', 'bluetooth', 'IBluetoothHci')
STORES = ('~default[0-9]*', '~vendor[0-9]*_software')
DEFAULT = ('default',)
ROWS = {
    '8': {
        ALLOC: (('1-2',), DEFAULT),
        COMPOSER: (('2',), DEFAULT),
        MAPPER: (('2.1', '3.0', '4.0'), DEFAULT),
        C2: (('1.0-2',), ('software', *STORES)),
        ('hidl', 'media.c2', 'IConfigurable'): (('1.0',), ('default', 'software')),
        HCI: (('1.0-1',), DEFAULT),
        ('aidl', 'bluetooth', 'IBluetoothHci'): ((), DEFAULT),
        ('hidl', 'media.omx', 'IOmx'): (('1.0',), DEFAULT),
        ('hidl', 'media.omx', 'IOmxStore'): (('1.0',), DEFAULT),
        ('native', 'mapper', ''): (('5.0',), ('~.*',)),
    },
    '202604': {
        ALLOC: (('1-3',), DEFAULT),
        COMPOSER: (('4-5',), DEFAULT),
        ('aidl', 'media.c2', 'IComponentStore'): (('1-2',), STORES),
        ('aidl', 'bluetooth', 'IBluetoothHci'): ((), ('default', '~hci[1-9][0-9]*')),
        ('native', 'mapper', ''): (('5.0',), ('~.*',)),
    },
}

# PLATFORM_BRINGUP.md §§2,4. Stock names cross-checked against E6 services_hal.
PROFILES = {
    'stock_api30_fcm5_sample': [
        (('hidl', 'graphics.allocator', 'IAllocator'), '4.0', 'default'),
        (('hidl', 'graphics.composer', 'IComposer'), '2.1', 'default'),
        (MAPPER, '4.0', 'default'), (HCI, '1.0', 'default'),
        (('hidl', 'media.omx', 'IOmx'), '1.0', 'default'),
        (('hidl', 'media.omx', 'IOmxStore'), '1.0', 'default'),
        (C2, '1.0', 'software'), (C2, '1.1', 'software'),
    ],
    'proposed_sdk14': [
        (ALLOC, '1', 'default'), (COMPOSER, '2', 'default'),
        (MAPPER, '4.0', 'default'), (C2, '1.1', 'default'),
    ],
    # Interface design probes only. No provider or product is implied.
    'launch17_probe': [
        (ALLOC, '2', 'default'), (COMPOSER, '4', 'default'),
        (('native', 'mapper', ''), '5.0', 'default'),
        (('aidl', 'media.c2', 'IComponentStore'), '1', 'default'),
    ],
}


def verify(data):
    digest = hashlib.sha256(data).hexdigest()
    level = next((k for k, v in DIGESTS.items() if v == digest), None)
    if level is None:
        raise ValueError(f'unrecognized matrix SHA-256: {digest}')
    root = ET.fromstring(data)
    if (root.tag, root.get('type'), root.get('level')) != ('compatibility-matrix', 'framework', level):
        raise ValueError('unexpected framework matrix header')
    packages = {key[1] for rows in ROWS.values() for key in rows} | {'graphics.composer'}
    extracted = {}
    for hal in root.findall('hal'):
        name = hal.findtext('name').removeprefix('android.hardware.')
        if name not in packages:
            continue
        for interface in hal.findall('interface'):
            key = (hal.get('format'), name, interface.findtext('name', ''))
            if key in extracted:
                raise ValueError(f'duplicate row: {key}')
            versions = tuple(v.text for v in hal.findall('version'))
            instances = tuple(i.text for i in interface.findall('instance'))
            patterns = tuple('~' + i.text for i in interface.findall('regex-instance'))
            extracted[key] = (versions, instances + patterns)
    if extracted != ROWS[level]:
        raise ValueError(f'FCM {level} selected rows differ: {extracted}')
    return level


def in_range(version, spec):
    low, _, high = spec.partition('-')
    prefix, _, number = low.rpartition('.')
    major, _, value = version.rpartition('.')
    return major == prefix and int(number) <= int(value) <= int(high or number)


def compare(rows, key, version, instance):
    if key not in rows:
        return 'no-row'
    versions, instances = rows[key]
    if versions and not any(in_range(version, spec) for spec in versions):
        return 'outside-range'
    if instance is None:
        return 'instance-unknown'
    if not any(re.fullmatch(i[1:], instance) if i.startswith('~') else i == instance
               for i in instances):
        return 'instance-unlisted'
    return 'listed' if versions else 'version-unspecified'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='append', type=Path, default=[], metavar='XML',
                        help='check a local pinned matrix against the embedded facts; repeatable')
    parser.add_argument('--require-sdk', choices=DIGESTS,
                        help='exit 1 if any proposed SDK tuple is unlisted at this level')
    args = parser.parse_args()
    verified = []
    for path in args.verify:
        try:
            verified.append(verify(path.read_bytes()))
        except (OSError, ValueError, ET.ParseError) as exc:
            parser.error(f'{path}: {exc}')
    profiles = {}
    for name, probes in PROFILES.items():
        profiles[name] = [
            dict(format=key[0], package=key[1] if key[0] == 'native' else 'android.hardware.' + key[1],
                 interface=key[2],
                 version=version, instance=instance,
                 levels={level: compare(rows, key, version, instance) for level, rows in ROWS.items()})
            for key, version, instance in probes
        ]
    print(json.dumps(dict(scope='selected framework rows only', sha256=DIGESTS,
                          verified_levels=verified, profiles=profiles), indent=2, sort_keys=True))
    if args.require_sdk and any(row['levels'][args.require_sdk] != 'listed'
                                for row in profiles['proposed_sdk14']):
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
