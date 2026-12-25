"""Validate a resolved stock 4.19 .config against the diagnostic-boot fragment.

The checker never parses a fragment as if it were evidence. It reads the
fragment only to enforce the fragment's own policy and then inspects the
resolved configuration that Kconfig produced, including symbols that a 4.19
arm64 tree cannot offer at all (docs/android/KERNEL_BASE.md).
"""
import re
import sys
from pathlib import Path

# Settings a merged diagnostic kernel must actually contain.
REQUIRED = '''KEXEC NETCONSOLE PSTORE PSTORE_RAM PSTORE_CONSOLE PSTORE_PMSG
    PSTORE_DEFLATE_COMPRESS SECURITY_DMESG_RESTRICT'''.split()

# Settings that must stay off. CRASH_DUMP is the x86 kdump memory reservation;
# NETCONSOLE_DYNAMIC is the runtime configfs redirect.
FORBIDDEN = 'CRASH_DUMP NETCONSOLE_DYNAMIC'.split()

# Symbols the unit's 4.19.172 arm64 build cannot satisfy. CRASH_CORE is a real
# arm64 symbol but only as a select target; asking for it would prove the base
# is not stock.
UNAVAILABLE = '''KEXEC_FILE KEXEC_VERIFY_SIG KEXEC_SIG KEXEC_BZIMAGE_VERIFY_SIG
    KEXEC_JUMP'''.split()

# `dump_oops` is a ramoops parameter, not a Kconfig symbol on 4.19. The DT node
# already sets it; the boot argument is checked as well because a diagnostic
# init may replace the DT.
RAMOOPS_ARG = 'dump_oops=1'


def parse(path):
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if match := re.fullmatch(r'# (CONFIG_\w+) is not set', line):
            yield match[1], 'n'
        elif match := re.fullmatch(r'(CONFIG_\w+)=(.+)', line):
            yield match[1], match[2]
        elif line.strip() and not line.startswith('#'):
            raise ValueError(f'{path.name}:{number}: malformed Kconfig line')


def collect(path):
    values = {}
    for key, value in parse(path):
        if key in values:
            raise ValueError(f'{path.name}: duplicate {key}')
        values[key] = value
    return values


def fragment_policy(fragment):
    entries = list(parse(fragment))
    if not entries:
        raise ValueError(f'{fragment.name}: empty configuration')
    return dict(entries)


def self_check(fragment):
    """The fragment itself must not ask for a symbol 4.19 cannot offer."""
    return [f'{key}: not available on 4.19 arm64'
            for key in fragment_policy(fragment)
            if key.removeprefix('CONFIG_') in UNAVAILABLE]


def check(config, fragment):
    actual = collect(config)
    policy = fragment_policy(fragment)
    errors = []
    for name in REQUIRED:
        key = 'CONFIG_' + name
        got = actual.get(key, 'missing')
        if got != 'y':
            errors.append(f'{key}: expected y, got {got}')
    for name in FORBIDDEN:
        key = 'CONFIG_' + name
        got = actual.get(key, 'n')
        if got != 'n':
            errors.append(f'{key}: expected n, got {got}')
    for name in UNAVAILABLE:
        key = 'CONFIG_' + name
        if key in actual:
            errors.append(f'{key}: not available on 4.19 arm64, remove it')
    # Every line the fragment requests must survive the merge unchanged.
    for key, value in sorted(policy.items()):
        got = actual.get(key, 'missing')
        if got != value:
            errors.append(f'{key}: fragment asks {value}, got {got}')
    return errors


def check_cmdline(line):
    """Return errors for a /proc/cmdline or bootargs line."""
    params = line.split()
    dumps = sorted(param for param in params if param.startswith('dump_oops='))
    if dumps == [RAMOOPS_ARG]:
        return []
    if not dumps:
        return [f'cmdline: no {RAMOOPS_ARG} parameter']
    return [f'cmdline: expected {RAMOOPS_ARG}, got {" ".join(dumps)}']


if __name__ == '__main__':
    try:
        if len(sys.argv) == 3 and sys.argv[1] == '--cmdline':
            errors = check_cmdline(sys.argv[2])
        elif len(sys.argv) == 3:
            fragment = Path(sys.argv[2])
            errors = self_check(fragment) + check(Path(sys.argv[1]), fragment)
        else:
            sys.exit('expected CONFIG FRAGMENT, or --cmdline LINE')
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    if errors:
        sys.exit('\n'.join(errors))
