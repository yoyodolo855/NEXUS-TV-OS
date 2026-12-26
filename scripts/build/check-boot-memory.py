"""Offline RK3566 v2 boot placement screen. No result authorizes device use.

Three placement hypotheses are screened, in order of authority:

* env        -- what this board's stock loader actually does: the destination
                comes from ``env_get_addr(<name>)``, not from the v2 header.
                Screen it with ``--env-addr android_addr_r=0x...`` (see below).
* literal    -- the addresses declared in the v2 header. Inert on this board
                (docs/recovery/UBOOT_LOAD_PATH_AUDIT.md). Comparison only.
* reference  -- the public-snapshot U-Boot defaults (kernel_addr_r etc.).
                Not a measurement of this board. Comparison only.

Only the env hypothesis can clear a placement. It requires ``android_addr_r``:
the board's loader reads that variable, and it has no default value in the
stored environment, so without it the kernel destination is UNDETERMINED.

Environment interface::

    check-boot-memory.py layout.img \\
        --env-addr android_addr_r=0x03000000 \\
        --env-addr ramdisk_addr_r=0x0a200000 \\
        --env-addr fdt_addr_r=0x0a100000

``--env-addr`` takes ``KEY=VALUE``, repeatable, or a comma-separated list.
``--env-file`` takes a small JSON object of the same names to values
(``{"android_addr_r": "0x03000000", ...}``). Combine both: file first, then
flags. Values accept ``0x`` hex or decimal and must be 32-bit. ``android_addr_r``
is required; ``ramdisk_addr_r`` and ``fdt_addr_r`` are optional and are only
screened when supplied.

Exit status: 0 = env placement clean (and no other defect), 1 = env placement
BLOCKED or UNDETERMINED, 2 = invalid image, arguments or environment.
"""
from itertools import combinations
import json
from pathlib import Path
import struct
import sys

PAGE = 2048
MAX_BOOT = 64 << 20
ALIGN = 2 << 20
GIB = 1 << 30
LIMIT = 1 << 32
STOCK_BANKS = ((0x200000, 0x8200000), (0x9400000, 0xe6c00000), (0x100000000, 0x80000000))
# E6 static reg tuples. Bootloader fixups and dynamic reservations remain unknown.
STOCK_RESERVED = {'CMA': (0x10000000, 0x800000), 'ramoops': (0x110000, 0xf0000),
                  'drm-logo': (0xedf00000, 0x547036), 'drm-lut': (0xeff00000, 0x8000)}
# The loader's own staging buffers for the DTB and ramdisk (linux,initrd-start/end
# decodes to [0x0a200000,0x0a2c8cd4)). A kernel placed over either range is
# clobbered before it runs. Sized to the live capture, not a guess: the DTB
# staging region is 18,432 B and the ramdisk staging region is 823,296 B
# (docs/recovery/RAM_BOOT_READINESS.md § Reserved memory map). The env
# hypothesis is the only one where these can be told apart from the address a
# hypothesis itself picks, so it is screened with them; see check_regions.
STAGING_RESERVED = {'DTB staging': (0x0a100000, 18432), 'ramdisk staging': (0x0a200000, 823296)}
# Environment names the stock loader resolves per component
# (docs/recovery/UBOOT_LOAD_PATH_AUDIT.md § 2.1). second/dtbo use malloc instead.
COMPONENTS = {'android_addr_r': 'kernel', 'ramdisk_addr_r': 'ramdisk', 'fdt_addr_r': 'dtb'}
REQUIRED = ('android_addr_r',)


def aligned(size):
    return (size + PAGE - 1) // PAGE * PAGE


def copy_overlap(destination, file_size, staging):
    """Hypothetical direct Image copy from the first byte past the v2 header page."""
    source = staging + PAGE
    return max(0, file_size - abs(destination - source))


def conflicts(regions, text_offset):
    issues = []
    for name, (start, size) in regions.items():
        if start < 0 or size <= 0 or start + size > 1 << 64:
            raise ValueError(f'invalid {name} range')
    base = regions['kernel'][0] - text_offset
    if base < 0 or base % ALIGN:
        issues.append('kernel base fails 2 MiB alignment')
    if 'dtb' in regions and regions['dtb'][0] % 8:
        issues.append('DTB fails 8-byte alignment')
    if 'ramdisk' in regions:
        kernel, span = regions['kernel']
        ramdisk, length = regions['ramdisk']
        window = min(kernel, ramdisk) // GIB * GIB
        if max(kernel + span, ramdisk + length) > window + 32 * GIB:
            issues.append('kernel and initrd exceed aligned 32 GiB window')
    for left, right in combinations(regions, 2):
        a, n = regions[left]
        b, m = regions[right]
        overlap = min(a + n, b + m) - max(a, b)
        if overlap > 0:
            issues.append(f'{left}/{right} overlap: {overlap} bytes')
    return issues


def check_regions(regions, text_offset, staging_for=None):
    """Both hypotheses are screened by the same pair of checks.

    ``staging_for`` names the regions that must also avoid the loader's DTB and
    ramdisk staging buffers. Only the env hypothesis passes a value (``'kernel'``):
    the ramdisk and DTB legitimately land on their own staging addresses, but a
    kernel placed over either buffer is clobbered before it runs.
    """
    return conflicts(regions, text_offset) + stock_conflicts(regions, staging_for)


def stock_conflicts(regions, staging_for=None):
    issues = []
    for name, (start, size) in regions.items():
        end = start + size
        if not any(start >= bank and end <= bank + length for bank, length in STOCK_BANKS):
            issues.append(f'{name} outside a single stock DT bank')
        reserved = list(STOCK_RESERVED.items())
        if name == staging_for:
            reserved += STAGING_RESERVED.items()
        for label, (base, length) in reserved:
            overlap = min(end, base + length) - max(start, base)
            if overlap > 0:
                issues.append(f'{name}/stock {label} overlap: {overlap} bytes')
    return issues


def parse_address(name, value):
    """32-bit environment address: 0x hex or decimal, no sign, no junk."""
    text = value.strip()
    # Reject a sign explicitly: int('+1', 16) == 1 and int('-1', 16) == -1, so a
    # signed value would otherwise be accepted or wrapped rather than refused.
    if text[:1] in ('+', '-'):
        raise ValueError(f'{name}: {value!r} must be an unsigned address')
    digits = text[2:] if text[:2].lower() == '0x' else text
    base = 16 if text[:2].lower() == '0x' else 10
    if not digits or digits.strip() != digits:
        raise ValueError(f'{name}: {value!r} is not a number')
    # int(..., base) accepts '_' as a digit separator; a copied address with a stray
    # underscore must be rejected, not silently re-valued (e.g. '1_0' != '10').
    if '_' in digits:
        raise ValueError(f'{name}: {value!r} is not a number')
    try:
        address = int(digits, base)
    except ValueError:
        radix = 'hexadecimal' if base == 16 else 'decimal'
        raise ValueError(f'{name}: {value!r} is not a valid {radix} number') from None
    if not 0 < address <= 0xffffffff:
        raise ValueError(f'{name}: {value!r} outside 1..0xffffffff')
    return address


def parse_env(items):
    """Collect {variable: address} from KEY=VALUE strings.

    Each item may itself be a comma-separated list ('a=0x1,b=0x2'), so repeated
    flags and one flag per address both parse.
    """
    found = {}
    for raw in items:
        for part in raw.split(','):
            token = part.strip()
            if not token:
                continue
            if '=' not in token:
                raise ValueError(f'env entry {token!r} is not KEY=VALUE')
            key, value = (side.strip() for side in token.split('=', 1))
            if key not in COMPONENTS:
                raise ValueError(f'unknown environment variable {key!r}; '
                                 f'expected one of {", ".join(COMPONENTS)}')
            if key in found:
                raise ValueError(f'{key} given more than once')
            found[key] = parse_address(key, value)
    return found


def load_env_file(path):
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
    except OSError as error:
        raise ValueError(f'cannot read {path}: {error.strerror or error}') from None
    except json.JSONDecodeError as error:
        raise ValueError(f'{path}: not valid JSON ({error.msg})') from None
    if not isinstance(document, dict):
        raise ValueError(f'{path}: expected a JSON object of environment names to values')
    items = []
    for key, value in document.items():
        if not isinstance(value, str):
            raise ValueError(f'{path}: {key} must be a string, got {type(value).__name__}')
        items.append(f'{key}={value}')
    return items


def env_regions(values, sizes):
    """Map supplied variables to {'kernel'|'ramdisk'|'dtb': (address, size)}.

    Variables without a size, and sizes without a variable, are simply absent;
    second/dtbo are not modelled because the loader allocates them with malloc.
    """
    by_component = {component: variable for variable, component in COMPONENTS.items()}
    return {name: (values[by_component[name]], size) for name, size in sizes.items()
            if by_component[name] in values}


def screen(data, env=None):
    if not PAGE + 64 <= len(data) <= MAX_BOOT or data[:8] != b'ANDROID!':
        raise ValueError('expected Android boot image up to 64 MiB')
    k, ka, r, ra, s, sa, _, page, version = struct.unpack_from('<9I', data, 8)
    # v2 extended block, packed (AOSP bootimg.h is __attribute__((packed))):
    # recovery_dtbo_size(I)@1632, recovery_dtbo_offset(Q)@1636, header_size(I)@1644,
    # dtb_size(I)@1648, dtb_addr(Q)@1652.
    recovery, recovery_offset, header, d, da = struct.unpack_from('<IQIIQ', data, 1632)
    if (page, version, header, recovery, recovery_offset) != (PAGE, 2, 1660, 0, 0):
        raise ValueError('unsupported v2 geometry')
    if k < 64 or not r or s < 1024 or d < 8 or d > ALIGN:
        raise ValueError('invalid component sizes')
    second = PAGE + aligned(k) + aligned(r)
    dt = second + aligned(s)
    if dt + aligned(d) > len(data) or data[second:second+4] != b'RSCE':
        raise ValueError('truncated image or missing RSCE')
    if data[dt:dt+8] != struct.pack('>II', 0xd00dfeed, d):
        raise ValueError('unexpected DTB')
    if data[PAGE+56:PAGE+60] != b'ARMd':
        raise ValueError('only uncompressed ARM64 Image supported')
    text, effective, flags = struct.unpack_from('<QQQ', data, PAGE+8)
    if not effective or flags != 0xa:
        raise ValueError('unknown size or unsupported ARM64 flags')
    span = max(k, effective)
    # Comparison hypotheses. Neither drives this board; see the module docstring.
    literal = {'kernel': (ka, span), 'second': (sa, s), 'ramdisk': (ra, r), 'dtb': (da, d)}
    reference = {'kernel': (0xa80000, span), 'staged image': (0xc00800, len(data)),
                 'ramdisk': (0xa200000, r), 'dtb': (0xa100000, d)}
    copied = copy_overlap(reference['kernel'][0], k, reference['staged image'][0])
    report = [f'ARM64 file={k} effective={effective} text_offset={text:#x}']
    if env is not None:
        values = check_env(env)
        regions = env_regions(values, {'kernel': span, 'ramdisk': r, 'dtb': d})
        report.append('env: ' + ', '.join(f'{name}={values[name]:#010x}'
                                          for name in COMPONENTS if name in values))
        report.extend('env: ' + issue for issue in check_regions(regions, text, 'kernel'))
    report.append(f'reference: kernel file copy overlap: {copied} bytes')
    report.extend('literal: ' + issue for issue in check_regions(literal, text))
    report.extend('reference: ' + issue for issue in check_regions(reference, text))
    return report


def env_issues(report):
    """Env-hypothesis conflicts, taken only from the labelled `env:` lines."""
    prefix = 'env: '
    summary = next(line for line in report if line.startswith(prefix) and '=' in line)
    return [line[len(prefix):] for line in report
            if line.startswith(prefix) and line != summary and line not in ('', prefix)]


def check_env(env):
    """Parse and validate the environment hypothesis; raises ValueError."""
    if env is None:
        return None
    values = parse_env(env) if isinstance(env, (list, tuple)) else dict(env)
    missing = [name for name in REQUIRED if name not in values]
    if missing:
        raise ValueError(f'missing required environment address: {", ".join(missing)}')
    return values


def main(path, env=None):
    try:
        with path.open('rb') as stream:
            report = screen(stream.read(MAX_BOOT + 1), env)
        findings = [] if env is None else env_issues(report)
    except (OSError, ValueError) as error:
        print(f'INVALID: {error}', file=sys.stderr)
        return 2
    print(*report, sep='\n')
    literal_lines = [line[len('literal: '):] for line in report if line.startswith('literal: ')]
    reference_lines = [line[len('reference: '):] for line in report
                       if line.startswith('reference: ')]
    if env is None:
        print('UNDETERMINED: kernel placement is not screened. This board\'s loader reads '
              'android_addr_r, which has no default value in the stored environment, so the '
              'kernel destination is unknown until that value is measured. Supply it with '
              '--env-addr android_addr_r=0x... to run the placement screen that applies.')
        return 1
    if findings:
        print('BLOCKED: the supplied environment placement conflicts with a live reservation, '
              'a bank boundary or an alignment rule')
        return 1
    print('ENV PLACEMENT CLEAN: supplied environment ranges are aligned, inside one stock DT '
          'bank and clear of the modeled stock reservations')
    print(f'information only, not placement: the literal and reference hypotheses are still '
          f'screened ({len(literal_lines)} and {len(reference_lines)} lines above), but neither '
          'address set is read by this board\'s loader')
    print('No result authorizes a boot: the runtime environment, dynamic carveouts and the '
          'loader handoff remain unmeasured')
    return 0


def usage(message=None):
    if message:
        print(f'INVALID: {message}', file=sys.stderr)
    print('usage: check-boot-memory.py layout.img '
          '[--env-addr KEY=VALUE ...] [--env-file env.json]', file=sys.stderr)
    print(f'  env keys: {", ".join(COMPONENTS)} (android_addr_r required)', file=sys.stderr)
    print('  KEY=VALUE accepts 0x hex or decimal, repeatable or comma-separated; '
          '--env-file takes the same keys as a JSON object', file=sys.stderr)


def parse_args(argv):
    path = None
    items = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ('--env-addr', '--env-file'):
            if index + 1 >= len(argv):
                raise ValueError(f'{arg} needs a value')
            if arg == '--env-addr':
                items.append(argv[index + 1])
            else:
                items[:0] = load_env_file(Path(argv[index + 1]))
            index += 2
            continue
        if arg.startswith('-') or path is not None:
            raise ValueError(f'unexpected argument {arg!r}')
        path = Path(arg)
        index += 1
    if path is None:
        raise ValueError('missing layout image')
    return path, (items or None)


def cli(argv):
    try:
        path, env = parse_args(argv)
    except ValueError as error:
        usage(str(error))
        return 2
    return main(path, env)


if __name__ == '__main__':
    sys.exit(cli(sys.argv[1:]))
