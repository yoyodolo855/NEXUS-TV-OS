#!/usr/bin/env python3
"""Offline screening for one clean Android checkout and build."""
import argparse
import os
from pathlib import Path
import re
import shutil
import stat
from typing import NamedTuple


GB = 10**9
CGROUP = Path('/sys/fs/cgroup')


def read(path):
    return Path(path).read_text(encoding='utf-8').strip()


def ubuntu_supported():
    fields = dict(line.split('=', 1) for line in read('/etc/os-release').splitlines()
                  if '=' in line and not line.startswith('#'))
    if fields['ID'].strip('"\'') != 'ubuntu':
        return False
    version = fields['VERSION_ID'].strip('"\'')
    if not re.fullmatch(r'[0-9]+\.[0-9]+', version):
        raise ValueError
    return tuple(map(int, version.split('.'))) >= (18, 4)


def memory_limit():
    """Smallest visible v2 hard limit; None means no visible finite cap."""
    groups = read('/proc/self/cgroup').splitlines()
    if any('memory' in line.split(':', 2)[1].split(',') for line in groups if ':' in line):
        raise ValueError  # v1 memory hierarchy
    group, = [Path(line[3:]) for line in groups if line.startswith('0::/')]
    if '..' in group.parts or 'memory' not in read(CGROUP / 'cgroup.controllers').split():
        raise ValueError
    current = CGROUP / group.relative_to('/')
    limits = []
    while True:
        try:
            value = read(current / 'memory.max')
        except FileNotFoundError:
            if current != CGROUP:
                raise
            break  # unified hierarchy root usually has no memory.max
        if value != 'max':
            if not re.fullmatch('[0-9]+', value):
                raise ValueError
            limits.append(int(value))
        if current == CGROUP:
            break
        current = current.parent
    return min(limits, default=None)


def cpu_count():
    return len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else os.cpu_count()


class Volume(NamedTuple):
    device: int
    free: int
    inodes: int


def volume(path):
    info = os.stat(path)
    fs = os.statvfs(path)
    if (not stat.S_ISDIR(info.st_mode) or fs.f_flag & os.ST_RDONLY or fs.f_frsize <= 0
            or not os.access(path, os.R_OK | os.W_OK | os.X_OK)):
        raise ValueError
    return Volume(info.st_dev, fs.f_bavail * fs.f_frsize, fs.f_favail)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, prog='android-preflight.py')
    parser.add_argument('--source', default='.', help='existing source filesystem directory (default: .)')
    parser.add_argument('--output', help='existing output filesystem directory (default: source)')
    args = parser.parse_args(argv)
    blocked = False

    def check(label, result):
        nonlocal blocked
        blocked |= not result
        print('UNKNOWN' if result is None else 'OK' if result else 'FAIL', label)

    host = os.uname()
    check('Linux x86-64', host.sysname == 'Linux' and host.machine in ('x86_64', 'amd64'))
    try:
        check('Ubuntu >= 18.04', ubuntu_supported())
    except (OSError, KeyError, ValueError):
        check('Ubuntu >= 18.04', None)
    try:
        print('INFO logical CPUs:', cpu_count())
    except OSError:
        print('INFO logical CPUs: unknown')

    try:
        memory = {key: int(value) * 1024 for key, value in re.findall(
            r'^(MemTotal|MemAvailable|SwapTotal):[ \t]+([0-9]+) kB$', read('/proc/meminfo'), re.M)}
        total = memory['MemTotal']
        print('INFO bytes: physical', total, 'available', memory.get('MemAvailable', 'unknown'),
              'swap (excluded)', memory.get('SwapTotal', 'unknown'))
        check('RAM physical >= 64 GB', total >= 64 * GB)
    except (OSError, KeyError, ValueError):
        check('RAM physical', None)
    try:
        limit = memory_limit()
        print('INFO visible cgroup limit (bytes):', 'max' if limit is None else limit)
        check('RAM cgroup >= 64 GB', limit is None or limit >= 64 * GB)
    except (OSError, ValueError):
        check('RAM cgroup limit', None)

    disks = {}
    for label, path in [('source', args.source), ('output', args.output or args.source)]:
        try:
            disk = disks[label] = volume(path)
            print('INFO', label, 'free bytes:', disk.free, 'available inodes:', disk.inodes)
            check(label + ' has free inodes', disk.inodes > 0)
        except (OSError, ValueError):
            check(label + ' directory/filesystem', None)
    if len(disks) == 2:
        source, output = disks['source'], disks['output']
        if source.device == output.device:
            check('shared >= 400 GB free', min(source.free, output.free) >= 400 * GB)
        else:
            check('source >= 250 GB free', source.free >= 250 * GB)
            check('output >= 150 GB free', output.free >= 150 * GB)

    for tool in ('git', 'repo'):
        check(tool + ' on PATH for sync', bool(shutil.which(tool)))
    for tool in ('ccache', 'java', 'javac', 'ninja', 'clang'):
        print('INFO optional host tool', tool, 'found' if shutil.which(tool) else 'absent')
    print('BLOCKED' if blocked else 'Checked minimums met', '- host screen only, not build approval.')
    return int(blocked)


if __name__ == '__main__':
    raise SystemExit(main())
