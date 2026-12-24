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
