import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('abi', ROOT / 'scripts/build/check-wifi-abi.py')
abi = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(abi)


class WifiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.kernel = Path(tmp.name) / 'out'
        self.wifi = Path(tmp.name) / 'wifi'
        self.wifi.mkdir()
        self.firmware = self.wifi / 'firmware/rtw8821c_fw.bin'
        self.firmware.parent.mkdir()
        self.firmware.write_bytes(bytes(139472))
        self.pin = abi.FW_SHA256
        digest = patch.object(abi, 'FW_SHA256', abi.hashlib.sha256(self.firmware.read_bytes()).hexdigest())
        digest.start()
        self.addCleanup(digest.stop)
        self.release = self.kernel / 'include/config/kernel.release'
        self.release.parent.mkdir(parents=True)
        self.release.write_text('6.1-nexus\n')
        self.base = self.kernel / 'Module.symvers'
        self.base.write_text('0x12345678 module_layout vmlinux EXPORT_SYMBOL\n'
                             '0x11111111 printk vmlinux EXPORT_SYMBOL_GPL NS\n')
        self.external = self.wifi / 'Module.symvers'
        exports = {'rtw_core': '0xaaaaaaaa core_fn', 'rtw_sdio': '0xbbbbbbbb bus_fn',
                   'rtw_8821c': '0xcccccccc chip_fn'}
        self.external.write_text(''.join(f'{row} /tmp/build/{name} EXPORT_SYMBOL\n'
                                         for name, row in exports.items()))
        self.data = {}
        for name, deps in abi.DEPS.items():
            (self.wifi / (name + '.ko')).write_bytes(b'fixture')
            self.data[name] = {
                'name': name,
                'depends': ','.join(sorted(deps)) + '\n',
                'firmware': 'rtw88/rtw8821c_fw.bin\n' if name == 'rtw_8821c' else '',
                'alias': 'SDIO:c*v024CdC821*',
                'vermagic': '6.1-nexus SMP modversions aarch64\n',
                '--show-exports': exports.get(name),
                '--show-modversions': '0x12345678 module_layout\n0x11111111 printk\n'
                                      + ''.join(exports[d] + '\n' for d in deps),
            }
        mock = patch.object(abi, 'inspect', side_effect=lambda path, *cmd: self.data[path.stem][cmd[-1]])
        mock.start()
        self.addCleanup(mock.stop)

    def check(self):
        return abi.check(self.kernel, self.wifi)

    def test_all_modules(self):
        report = self.check()
        self.assertEqual(len(report), 5)
        self.assertIn('rtw_8821cs: 2 kernel, 2 inter-module imports', report)
        self.assertIn('PASS', report[-1])

    def test_upstream_pin(self):
        pins = (ROOT / 'vendor/firmware-inventory/rtl8821cs.sha256').read_text().splitlines()
        self.assertIn(f'{self.pin}  {abi.FIRMWARE}', pins)

    def test_firmware_content(self):
        for data in (b'', bytes(139471), bytes(139471) + b'x'):
            self.firmware.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'firmware'):
                self.check()
        self.firmware.unlink()
        with self.assertRaisesRegex(ValueError, 'firmware'):
            self.check()
        target = self.wifi / 'other'
        target.write_bytes(bytes(139472))
        self.firmware.symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'firmware'):
            self.check()

    def test_declared_dependencies(self):
        for name, key, value in [('rtw_8821c', 'firmware', ''), ('rtw_core', 'firmware', abi.FIRMWARE),
                                 ('rtw_8821cs', 'depends', 'rtw_sdio'),
                                 ('rtw_sdio', 'depends', 'rtw_core,rtw_core')]:
            with self.subTest(name=name), patch.dict(self.data[name], {key: value}):
                with self.assertRaises(ValueError):
                    self.check()

    def test_imports(self):
        leaf = self.data['rtw_8821cs']
        imports = leaf['--show-modversions']
        for old, new, message in [
            ('11111111', '11111112', 'printk'), ('bbbbbbbb', 'bbbbbbba', 'bus_fn'),
            ('cccccccc', 'cccccccd', 'chip_fn'), ('chip_fn', 'unknown', 'unresolved'),
            ('0xbbbbbbbb bus_fn\n', '', 'providers'), ('module_layout', 'other', 'module_layout'),
            ('printk', 'module_layout', 'duplicate'), ('printk', 'extra field', 'malformed'),
            ('11111111', '1', 'invalid'), (imports, '', 'empty'),
        ]:
            with self.subTest(old=old, new=new), self.assertRaisesRegex(ValueError, message):
                leaf['--show-modversions'] = imports.replace(old, new)
                self.check()

    def test_metadata(self):
        for key, value in [('name', 'rtw_core'), ('alias', ''), ('alias', 'sdio:c*v024CdC821X'),
                           ('alias', abi.ALIAS + '\n' + abi.ALIAS),
                           ('vermagic', '6.1-nexus2 SMP modversions aarch64'),
                           ('vermagic', '6.1-nexus SMP aarch64'),
                           ('vermagic', '6.1-nexus modversions aarch64')]:
            with self.subTest(value=value), patch.dict(self.data['rtw_8821cs'], {key: value}):
                with self.assertRaises(ValueError):
                    self.check()

    def test_manifest(self):
        text = self.external.read_text()
        for bad in ['', text * 2, text + self.base.read_text(), text.replace('rtw_core', 'other'),
                    text.replace('aaaaaaaa', '00000000'), text.replace('aaaaaaaa', 'aaaaaaaaa'),
                    text.replace('EXPORT_SYMBOL', 'BAD'), text + 'incomplete\n',
                    text.replace('aaaaaaaa', '11111111')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.external.write_text(bad)
                self.check()

    def test_missing_or_empty(self):
        for path in [self.release, self.base, self.external, *self.wifi.glob('*.ko')]:
            saved = path.read_bytes()
            for content in [None, b'']:
                with self.subTest(path=path, content=content), self.assertRaises((ValueError, OSError)):
                    if content is None:
                        path.unlink()
                    else:
                        path.write_bytes(content)
                    self.check()
            path.write_bytes(saved)

    def test_cli_failed_tool(self):
        with patch.object(abi, 'inspect', side_effect=FileNotFoundError('modinfo')), \
                patch.object(abi.sys, 'argv', ['check', str(self.kernel), str(self.wifi)]), \
                patch.object(abi.sys, 'stderr'):
            self.assertEqual(abi.main(), 1)


class ToolTests(unittest.TestCase):
    def test_reject_partial_output(self):
        for status in (0, 1):
            result = subprocess.CompletedProcess([], status, 'some output', 'read error')
            with patch.object(subprocess, 'run', return_value=result), self.assertRaises(ValueError):
                abi.inspect(Path('fixture.ko'), 'modprobe', '--show-modversions')
