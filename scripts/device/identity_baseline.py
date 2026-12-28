#!/usr/bin/env python3
"""Capture or compare the pre-run identity baseline for a handoff attempt.

A handoff attempt is only meaningful if the board can be shown to be the same
board before and after. This script records the properties, kernel identity and
partition digests used by the recovery procedure, then compares a later capture
against the first.

Capture from a live unit (root ADB reachable):

    source scripts/device/baseline-env.sh          # sets DEVICE_ADB
    python3 scripts/device/identity_baseline.py capture --out baseline.json

Compare after an attempt:

    python3 scripts/device/identity_baseline.py compare baseline.json --adb "$DEVICE_ADB"

Exit status: 0 when every recorded value matches, 1 when anything differs,
2 on a capture or file-read error. The `misc` partition is listed on its own
because a legitimate bootloader control block write changes it; the BCB sector
itself is checked independently.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

PROPERTIES = (
    'ro.boot.bootreason',
    'ro.boot.hardware',
    'ro.build.fingerprint',
    'ro.build.version.release',
    'ro.product.device',
)
PARTITIONS = (
    'boot', 'uboot', 'misc', 'recovery', 'vbmeta', 'dtbo',
)
# misc holds the BCB; a mode entry may legitimately rewrite it.
VOLATILE = {'misc'}
BcbOffset, BcbCount = 32, 1
BcbSectorBytes = 512


def adb_argv(serial):
    return ['adb'] + (['-s', serial] if serial else [])


def run(argv):
    result = subprocess.run(argv, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{' '.join(argv)}: {result.stderr.strip() or result.returncode}")
    return result.stdout


def bcb_sector(adb):
    """Return the 512-byte bootloader control block sector from `misc`.

    The sector is read with `head`/`tail` over the block device rather than
    `dd`, so no write-capable tool appears in device-side code. The length is
    fixed by the BCB format.
    """
    first = BcbOffset * BcbSectorBytes
    result = subprocess.run(
        adb + ['exec-out', 'tail -c +%d /dev/block/by-name/misc | head -c %d'
               % (first + 1, BcbSectorBytes)],
        capture_output=True)
    if result.returncode:
        raise RuntimeError('cannot read the BCB sector from misc')
    if len(result.stdout) != BcbSectorBytes:
        raise RuntimeError(f'BCB read returned {len(result.stdout)} bytes, expected {BcbSectorBytes}')
    return result.stdout


def capture(serial):
    adb = adb_argv(serial)
    record = {'properties': {}, 'kernel': None, 'partitions': {}, 'bcb': None}
    for name in PROPERTIES:
        record['properties'][name] = run(adb + ['shell', 'getprop', name]).strip()
    record['kernel'] = run(adb + ['shell', 'cat', '/proc/version']).strip()
    for name in PARTITIONS:
        out = run(adb + ['shell', f'sha256sum /dev/block/by-name/{name}']).strip()
        digest = out.split()[0] if out else ''
        if len(digest) != 64:
            raise RuntimeError(f'{name}: unexpected sha256sum output {out!r}')
        record['partitions'][name] = digest
    raw = bcb_sector(adb)
    record['bcb'] = hashlib.sha256(raw).hexdigest()
    record['bcb_zero'] = set(raw) == {0} if raw else None
    return record


def compare(before, after):
    problems = []
    for name in PROPERTIES:
        if before['properties'].get(name) != after['properties'].get(name):
            problems.append(
                f'property {name}: {before["properties"].get(name)!r} -> '
                f'{after["properties"].get(name)!r}')
    if before['kernel'] != after['kernel']:
        problems.append(f'kernel: {before["kernel"]!r} -> {after["kernel"]!r}')
    for name in PARTITIONS:
        was = before['partitions'].get(name)
        now = after['partitions'].get(name)
        if name in VOLATILE:
            if was != now:
                problems.append(f'partition {name}: CHANGED (expected to be able to change)')
            continue
        if was != now:
            problems.append(f'partition {name}: {was} -> {now}')
    if before.get('bcb_zero') is False:
        problems.append('baseline recorded a non-zero BCB; the attempt is not clean')
    if after.get('bcb_zero') is False:
        problems.append('post-run BCB is not zero: a pending bootloader command remains')
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    cap = sub.add_parser('capture')
    cap.add_argument('--adb', default='', help='adb serial, e.g. host:5555')
    cap.add_argument('--out', required=True)
    cmp_ = sub.add_parser('compare')
    cmp_.add_argument('baseline')
    cmp_.add_argument('--adb', default='')
    args = parser.parse_args(argv)
    try:
        if args.command == 'capture':
            record = capture(args.adb)
            Path(args.out).write_text(json.dumps(record, indent=2, sort_keys=True) + '\n',
                                      encoding='utf-8')
            print(f'baseline written to {args.out}; BCB zero: {record["bcb_zero"]}')
            return 0
        before = json.loads(Path(args.baseline).read_text(encoding='utf-8'))
        after = capture(args.adb)
        problems = compare(before, after)
    except (OSError, RuntimeError, json.JSONDecodeError, KeyError) as error:
        print(f'INVALID: {error}', file=sys.stderr)
        return 2
    if problems:
        print('IDENTITY DIFFERS:')
        for line in problems:
            print('  ' + line)
        return 1
    print('IDENTITY MATCH: properties, kernel and non-volatile partitions unchanged; '
          'BCB zero')
    return 0


if __name__ == '__main__':
    sys.exit(main())
