import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('x88', ROOT / 'scripts/build/check-x88-config.py')
x88 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(x88)


class ConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = Path(directory.name) / '.config'
        self.fragments = [ROOT / 'kernel/configs' / (name + '.config')
                          for name in ('nexus_x88pro', 'g52', 'x88-hardening')]
        self.content = '\n'.join(path.read_text() for path in self.fragments) + '\n'

    def test_profile(self):
        policy = x88.collect(self.fragments)
        for key in ('MODULE_SIG_FORCE', 'MALI_BIFROST', 'FORTIFY_SOURCE', 'MAC80211'):
            self.assertEqual(policy['CONFIG_' + key], 'y')
        for key in ('BCMDHD', 'MALI_MIDGARD', 'ROCKCHIP_VENDOR_STORAGE_UPDATE_LOADER',
                    'ROCKCHIP_MMC_VENDOR_STORAGE'):
            self.assertEqual(policy['CONFIG_' + key], 'n')

    def test_missing_or_changed(self):
        self.config.write_text(self.content.replace('CONFIG_MODULE_SIG_FORCE=y',
                                                   '# CONFIG_MODULE_SIG_FORCE is not set'))
        errors = x88.check(self.config, self.fragments)
        self.assertIn('CONFIG_MODULE_SIG_FORCE: expected y, got n', errors)
        self.assertIn('CONFIG_MMC_BLOCK: expected y, got missing', errors)
        self.assertIn('CONFIG_DEVMEM: expected n, got missing', errors)

    def test_invalid(self):
        for text in ('', '# comment', 'CONFIG_BAD', self.content + 'CONFIG_BCMDHD=y'):
            with self.subTest(text=text[:20]), self.assertRaises(ValueError):
                self.config.write_text(text)
                x88.check(self.config, self.fragments)

    def test_isolated_profile(self):
        names = '''ARM64 ARCH_ROCKCHIP BLK_DEV_INITRD RD_GZIP BINFMT_ELF SERIAL_AMBA_PL011_CONSOLE
            SERIAL_8250_CONSOLE SERIAL_8250_DW SERIAL_EARLYCON FORTIFY_SOURCE SLAB_FREELIST_HARDENED
            INIT_ON_ALLOC_DEFAULT_ON SECURITY_DMESG_RESTRICT RANDOMIZE_KSTACK_OFFSET_DEFAULT'''
        good = ''.join(f'CONFIG_{key}=y\n' for key in names.split())
        good += 'CONFIG_CMDLINE=""\nCONFIG_LOCALVERSION="-nexus"\nCONFIG_INITRAMFS_SOURCE=""\n'
        good += 'CONFIG_SERIAL_8250_NR_UARTS=32\nCONFIG_SERIAL_8250_RUNTIME_UARTS=15\n'
        self.config.write_text(good)
        self.assertEqual(x88.isolated(self.config), [])
        for key in ('BLOCK', 'NET', 'MODULES', 'PSTORE', 'USB_SUPPORT', 'MMC_BLOCK',
                    'ROCKCHIP_SERDES_DRM_PANEL', 'PWM_RKX120', 'MFD_RKX110_X120',
                    'LEDS_RGB13H', 'PHY_ROCKCHIP_SAMSUNG_DCPHY', 'FIQ_DEBUGGER',
                    'MFD_RK630', 'MFD_RK630_I2C', 'MFD_RK630_SPI', 'PHY_ROCKCHIP_USB',
                    'KEXEC', 'KEXEC_FILE', 'CRASH_DUMP',
                    'ROCKCHIP_MMC_VENDOR_STORAGE', 'ROCKCHIP_VENDOR_STORAGE_UPDATE_LOADER'):
            for state in ('y', 'm'):
                self.config.write_text(good + f'CONFIG_{key}={state}\n')
                self.assertIn(f'CONFIG_{key}: must be off', x88.isolated(self.config))
        for old, new in [('CONFIG_CMDLINE=""', 'CONFIG_CMDLINE="root=/dev/mmcblk2"'),
                         ('CONFIG_INITRAMFS_SOURCE=""', 'CONFIG_INITRAMFS_SOURCE="extra.cpio"'),
                         ('CONFIG_SERIAL_8250_RUNTIME_UARTS=15', 'CONFIG_SERIAL_8250_RUNTIME_UARTS=2'),
                         ('CONFIG_FORTIFY_SOURCE=y', ''), ('CONFIG_RD_GZIP=y', 'CONFIG_RD_GZIP=n')]:
            self.config.write_text(good.replace(old, new))
            self.assertTrue(x88.isolated(self.config))


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = Path(directory.name) / '.config'
        self.fragments = [ROOT / 'kernel/configs' / (name + '.config')
                          for name in ('nexus_x88pro', 'diagnostic')]
        policy = x88.collect(self.fragments)
        lines = [f'{key}={value}' if value != 'n' else f'# {key} is not set'
                 for key, value in policy.items()]
        inherited_y = '''ARCH_ROCKCHIP ARM64 ROCKCHIP_FIQ_DEBUGGER
            PSTORE_DEFLATE_COMPRESS NETPOLL NET_POLL_CONTROLLER NET INET'''.split()
        inherited_n = '''DEVMEM CRASH_DUMP NETCONSOLE_DYNAMIC PSTORE_BLK
            MODULE_FORCE_LOAD MODULE_FORCE_UNLOAD SECURITY_SELINUX_DISABLE
            SECURITY_SELINUX_BOOTPARAM'''.split()
        lines += [f'CONFIG_{key}=y' for key in inherited_y
                  if 'CONFIG_' + key not in policy]
        lines += [f'# CONFIG_{key} is not set' for key in inherited_n
                  if 'CONFIG_' + key not in policy]
        self.good = '\n'.join(lines) + '\n'

    def errors(self, text):
        self.config.write_text(text)
        return x88.diagnostic(self.config, self.fragments)

    def test_diagnostic_profile(self):
        self.assertEqual(self.errors(self.good), [])
        for old, new, message in [
            ('CONFIG_KEXEC=y', '# CONFIG_KEXEC is not set',
             'CONFIG_KEXEC: fragment asks y, got n'),
            ('CONFIG_FIQ_DEBUGGER_CONSOLE=y', '# CONFIG_FIQ_DEBUGGER_CONSOLE is not set',
             'CONFIG_FIQ_DEBUGGER_CONSOLE: fragment asks y, got n'),
            ('CONFIG_NETCONSOLE=y\n', '',
             'CONFIG_NETCONSOLE: fragment asks y, got missing'),
            ('CONFIG_STMMAC_ETH=y', '# CONFIG_STMMAC_ETH is not set',
             'CONFIG_STMMAC_ETH: fragment asks y, got n'),
            ('CONFIG_DWMAC_ROCKCHIP=y', 'CONFIG_DWMAC_ROCKCHIP=m',
             'CONFIG_DWMAC_ROCKCHIP: fragment asks y, got m'),
            ('CONFIG_PHYLIB=y', '# CONFIG_PHYLIB is not set',
             'CONFIG_PHYLIB: fragment asks y, got n'),
            ('CONFIG_IP_PNP=y', '# CONFIG_IP_PNP is not set',
             'CONFIG_IP_PNP: fragment asks y, got n'),
            ('# CONFIG_KEXEC_FILE is not set', 'CONFIG_KEXEC_FILE=y',
             'CONFIG_KEXEC_FILE: fragment asks n, got y'),
            ('# CONFIG_NETCONSOLE_DYNAMIC is not set', 'CONFIG_NETCONSOLE_DYNAMIC=y',
             'CONFIG_NETCONSOLE_DYNAMIC: fragment asks n, got y'),
        ]:
            with self.subTest(message=message):
                self.assertIn(message, self.errors(self.good.replace(old, new)))

    def test_inherited_drift(self):
        self.assertIn('CONFIG_ARCH_ROCKCHIP: expected y, got n',
                      self.errors(self.good.replace(
                          'CONFIG_ARCH_ROCKCHIP=y', '# CONFIG_ARCH_ROCKCHIP is not set')))
        self.assertIn('CONFIG_DEVMEM: expected n, got y',
                      self.errors(self.good.replace(
                          '# CONFIG_DEVMEM is not set', 'CONFIG_DEVMEM=y')))
        for key in ('NETPOLL', 'NET_POLL_CONTROLLER'):
            with self.subTest(key=key):
                self.assertIn(f'CONFIG_{key}: expected y, got n',
                              self.errors(self.good.replace(
                                  f'CONFIG_{key}=y', f'# CONFIG_{key} is not set')))

    def test_matching_fragment_and_config_cannot_weaken_policy(self):
        for key, old, new in [('DWMAC_ROCKCHIP', 'y', 'm'), ('NETCONSOLE_DYNAMIC', 'n', 'y')]:
            with self.subTest(key=key):
                before = f'CONFIG_{key}=y' if old == 'y' else f'# CONFIG_{key} is not set'
                after = f'CONFIG_{key}={new}'
                fragment = self.config.parent / 'changed.config'
                fragment.write_text(self.fragments[1].read_text().replace(before, after))
                self.config.write_text(self.good.replace(before, after))
                with self.assertRaisesRegex(ValueError, f'fragment conflicts with CONFIG_{key}'):
                    x88.diagnostic(self.config, [self.fragments[0], fragment])

    def test_invalid_inputs(self):
        empty = Path(self.config.parent) / 'empty.config'
        empty.write_text('')
        self.config.write_text(self.good)
        with self.assertRaises(ValueError):
            x88.diagnostic(self.config, [empty])
        with self.assertRaises(ValueError):
            x88.diagnostic(self.config, [self.fragments[0], self.fragments[0]])
        for text in ('CONFIG_BAD\n', self.good + 'CONFIG_KEXEC=y\n'):
            with self.subTest(text=text[:12]), self.assertRaises(ValueError):
                self.errors(text)

    def test_cli(self):
        checker = ROOT / 'scripts/build/check-x88-config.py'
        args = [sys.executable, '-I', '-B', str(checker), '--diagnostic',
                str(self.config), *map(str, self.fragments)]
        self.config.write_text(self.good)
        ok = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.config.write_text(self.good.replace('CONFIG_KEXEC=y', '# CONFIG_KEXEC is not set'))
        bad = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn('CONFIG_KEXEC: fragment asks y, got n', bad.stderr)
