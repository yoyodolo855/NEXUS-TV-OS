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


# `make olddefconfig` writes a header naming the architecture, for example
# `# Linux/arm64 6.1.172 Kernel Configuration`. A `.config` left behind by an
# unrelated run (a host-tool build, an older tree) carries a different name and
# is not evidence about the arm64 Image beside it. This was measured: a tree
# directory held `# Linux/x86 ...` with `CONFIG_X86=y` next to a valid AArch64
# `Image` and `vmlinux`, and reading only the stale file made the Image look
# wrong. Refuse the file instead of drawing a conclusion from it.
ARCH_HEADER = re.compile(r'# Linux/(arm64|x86|riscv|mips|powerpc) \S+ Kernel Configuration')
TARGET_ARCH = 'arm64'


def target_arch(path):
    """Return the architecture a resolved `.config` was generated for.

    Raises ValueError when the file has no recognisable header, so a caller that
    needs the architecture can never silently accept a file of unknown origin.
    """
    header = path.read_text().splitlines()[:4]
    for line in header:
        if match := ARCH_HEADER.fullmatch(line.strip()):
            return match[1]
    raise ValueError(f'{path.name}: no "# Linux/<arch> ... Kernel Configuration" header')


def require_target_arch(path, expected=TARGET_ARCH):
    """Fail unless `path` is a resolved config generated for `expected`."""
    found = target_arch(path)
    if found != expected:
        raise ValueError(f'{path.name}: resolved for {found}, target is {expected}')
    return found


# Measured failure, 2026-12-27. In one output directory the `Image` (01:45) was
# a valid AArch64 build that contained the FIQ console, while `.config`,
# `autoconf.h` and `auto.conf` (05:13 the next day) described an x86 host build
# that had overwritten them. Every config file in that directory was a true
# record of a *different* build. Reading any of them and concluding the Image was
# wrong was my error, and the directory structure offered no clue.
#
# What remained trustworthy was the compiled object: `fiq_debugger.o` at 01:06,
# before the Image and carrying real code. So provenance is established by
# time order, not by trusting a filename.
def require_config_not_newer_than(config, image):
    """Fail when `config` was written after `image`.

    A config newer than the artifact it supposedly produced cannot have produced
    it: kbuild writes the config before it compiles, and the artifact after. The
    check is one-directional and deliberately loose about equal times, because
    touching files after a successful build is a legitimate, harmless action.
    """
    config_time = config.stat().st_mtime
    image_time = image.stat().st_mtime
    if config_time > image_time:
        raise ValueError(
            f'{config.name}: written after the artifact ({config_time:.0f} > '
            f'{image_time:.0f}); it describes a later build and is not evidence about '
            f'{image.name}')


def check(config, fragments):
    actual = collect([config])
    expected = collect(fragments)
    # Assert inherited features too: a smaller config must still support Android.
    required = '''ARM64 ARM64_PAN VMAP_STACK STACKPROTECTOR_STRONG STRICT_KERNEL_RWX
        STRICT_MODULE_RWX RANDOMIZE_BASE HARDENED_USERCOPY SECCOMP_FILTER SECURITY_SELINUX
        FS_ENCRYPTION DM_VERITY DM_CRYPT ANDROID_BINDER_IPC ANDROID_BINDERFS COMPAT
        MODULES MMC_BLOCK DRM_ROCKCHIP ROCKCHIP_MPP_SERVICE BT BT_HCIUART
        BPF_UNPRIV_DEFAULT_OFF SECURITY_YAMA SECURITY_LOCKDOWN_LSM
        SECURITY_LOCKDOWN_LSM_EARLY RANDOMIZE_MODULE_REGION_FULL'''
    forbidden = 'DEVMEM KEXEC KEXEC_FILE MODULE_FORCE_LOAD MODULE_FORCE_UNLOAD SECURITY_SELINUX_DISABLE SECURITY_SELINUX_BOOTPARAM'
    for names, value in ((required, 'y'), (forbidden, 'n')):
        for name in names.split():
            key = 'CONFIG_' + name
            if expected.setdefault(key, value) != value:
                raise ValueError(f'fragment conflicts with {key}')
    return [f'{key}: expected {value}, got {actual.get(key, "missing")}'
            for key, value in expected.items() if actual.get(key) != value]


def diagnostic(config, fragments):
    """Resolved 6.1 diagnostic profile: console, pstore, kexec, netconsole."""
    actual = collect([config])
    # The fragment sets CONFIG_ARM64, so this build is arm64 by definition. A
    # resolved config generated for another architecture cannot describe it.
    if 'CONFIG_ARM64' in actual and actual.get('CONFIG_ARCH_ROCKCHIP') == 'y':
        require_target_arch(config)
    policy = collect(fragments)
    required = '''ARCH_ROCKCHIP ARM64 ROCKCHIP_FIQ_DEBUGGER
        FIQ_DEBUGGER FIQ_DEBUGGER_NO_SLEEP FIQ_DEBUGGER_CONSOLE
        FIQ_DEBUGGER_CONSOLE_DEFAULT_ENABLE FIQ_DEBUGGER_TRUST_ZONE
        PSTORE PSTORE_RAM PSTORE_CONSOLE PSTORE_PMSG PSTORE_DEFLATE_COMPRESS
        KEXEC NETCONSOLE NETPOLL NET_POLL_CONTROLLER NET INET IP_PNP
        STMMAC_ETH STMMAC_PLATFORM DWMAC_ROCKCHIP PHYLIB
        SECURITY_DMESG_RESTRICT'''.split()
    forbidden = '''DEVMEM KEXEC_FILE CRASH_DUMP NETCONSOLE_DYNAMIC PSTORE_BLK
        MODULE_FORCE_LOAD MODULE_FORCE_UNLOAD SECURITY_SELINUX_DISABLE
        SECURITY_SELINUX_BOOTPARAM MMC_BLOCK ROCKCHIP_MMC_VENDOR_STORAGE
        ROCKCHIP_VENDOR_STORAGE_UPDATE_LOADER MAGIC_SYSRQ MALI_DEBUG
        ROCKCHIP_DRM_DEBUG ROCKCHIP_RKNPU VIDEO_ROCKCHIP_CIF
        VIDEO_ROCKCHIP_ISP VIDEO_ROCKCHIP_ISPP'''.split()
    errors = []
    for key, value in sorted(policy.items()):
        got = actual.get(key, 'missing')
        if got != value:
            errors.append(f'{key}: fragment asks {value}, got {got}')
    for key, value in [(f'CONFIG_{n}', 'y') for n in required] + [
            (f'CONFIG_{n}', 'n') for n in forbidden]:
        if key in policy:
            if policy[key] != value:
                raise ValueError(f'fragment conflicts with {key}')
            continue
        got = actual.get(key, 'missing' if value == 'y' else 'n')
        if got != value:
            errors.append(f'{key}: expected {value}, got {got}')
    return errors


def isolated(config):
    actual = collect([config])
    policy = Path(__file__).resolve().parents[2] / 'kernel/configs/isolated-off.txt'
    off = policy.read_text().splitlines()
    if not off or len(set(off)) != len(off) or any(not re.fullmatch('[A-Z0-9_]+', k) for k in off):
        raise ValueError('invalid isolated profile')
    required = '''ARM64 ARCH_ROCKCHIP BLK_DEV_INITRD RD_GZIP BINFMT_ELF SERIAL_AMBA_PL011_CONSOLE
        SERIAL_8250_CONSOLE SERIAL_8250_DW SERIAL_EARLYCON FORTIFY_SOURCE SLAB_FREELIST_HARDENED
        INIT_ON_ALLOC_DEFAULT_ON SECURITY_DMESG_RESTRICT RANDOMIZE_KSTACK_OFFSET_DEFAULT'''
    expected = {'CONFIG_' + name: 'y' for name in required.split()}
    expected.update(CONFIG_CMDLINE='""', CONFIG_LOCALVERSION='"-nexus"', CONFIG_INITRAMFS_SOURCE='""')
    expected.update(CONFIG_SERIAL_8250_NR_UARTS='32', CONFIG_SERIAL_8250_RUNTIME_UARTS='15')
    errors = [f'{key}: expected {value}' for key, value in expected.items() if actual.get(key) != value]
    # Kconfig omits hidden children when the parent subsystem is disabled.
    forbidden = set(off).union('BLOCK MMC NET USB_SUPPORT MODULES MTD PSTORE MMC_BLOCK '
                               'ROCKCHIP_MMC_VENDOR_STORAGE ROCKCHIP_VENDOR_STORAGE_UPDATE_LOADER'.split())
    errors.extend(f'CONFIG_{key}: must be off' for key in sorted(forbidden)
                  if actual.get('CONFIG_' + key, 'n') != 'n')
    return errors


if __name__ == '__main__':
    try:
        if len(sys.argv) >= 5 and sys.argv[1] == '--diagnostic':
            errors = diagnostic(Path(sys.argv[2]), list(map(Path, sys.argv[3:])))
        elif len(sys.argv) == 3 and sys.argv[1] == '--isolated':
            errors = isolated(Path(sys.argv[2]))
        elif len(sys.argv) == 5:
            errors = check(Path(sys.argv[1]), list(map(Path, sys.argv[2:])))
        else:
            sys.exit('expected resolved config and three fragments, '
                     '--diagnostic CONFIG FRAGMENT..., or --isolated CONFIG')
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    if errors:
        sys.exit('\n'.join(errors))
