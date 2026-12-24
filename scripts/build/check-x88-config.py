"""Fail closed on drift in resolved Kconfig values for the exact-unit experiment."""
import re
import sys
from pathlib import Path


def parse(path):
    for line in path.read_text().splitlines():
        if match := re.fullmatch(r'# (CONFIG_\w+) is not set', line):
            yield match[1], 'n'
        elif match := re.fullmatch(r'(CONFIG_\w+)=(.+)', line):
            yield match[1], match[2]
        elif line.strip() and (not line.startswith('#') or line.startswith('# CONFIG_')):
            raise ValueError(f'{path.name}: malformed Kconfig line')


def collect(paths):
    values = {}
    for path in paths:
        entries = list(parse(path))
        if not entries:
            raise ValueError(f'{path.name}: empty configuration')
        for key, value in entries:
            if key in values:
                raise ValueError(f'{path.name}: duplicate {key}')
            values[key] = value
    return values


def check(config, fragments):
    actual = collect([config])
    expected = collect(fragments)
    # Assert inherited features too: a smaller config must still support Android.
    required = '''ARM64 ARM64_PAN VMAP_STACK STACKPROTECTOR_STRONG STRICT_KERNEL_RWX
        STRICT_MODULE_RWX RANDOMIZE_BASE HARDENED_USERCOPY SECCOMP_FILTER SECURITY_SELINUX
        FS_ENCRYPTION DM_VERITY DM_CRYPT ANDROID_BINDER_IPC ANDROID_BINDERFS COMPAT
        MODULES MMC_BLOCK DRM_ROCKCHIP ROCKCHIP_MPP_SERVICE BT BT_HCIUART'''
    forbidden = 'DEVMEM KEXEC KEXEC_FILE MODULE_FORCE_LOAD MODULE_FORCE_UNLOAD SECURITY_SELINUX_DISABLE SECURITY_SELINUX_BOOTPARAM'
    for names, value in ((required, 'y'), (forbidden, 'n')):
        for name in names.split():
            key = 'CONFIG_' + name
            if expected.setdefault(key, value) != value:
                raise ValueError(f'fragment conflicts with {key}')
    return [f'{key}: expected {value}, got {actual.get(key, "missing")}'
            for key, value in expected.items() if actual.get(key) != value]


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit('expected resolved config and three fragments')
    try:
        errors = check(Path(sys.argv[1]), list(map(Path, sys.argv[2:])))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    if errors:
        sys.exit('\n'.join(errors))
