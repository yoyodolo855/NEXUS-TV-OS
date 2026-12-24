import importlib.util
from pathlib import Path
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
