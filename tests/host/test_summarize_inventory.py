"""Synthetic CLI tests. No device, real inventory, or external tools needed."""

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/host/summarize-inventory.py'


def prop(name: str, data: bytes) -> str:
    return f'/{name} [{len(data)}] hex: {data.hex(" ")} str:|\n'


WIDTHS = prop('#address-cells', struct.pack('>I', 2)) + prop('#size-cells', struct.pack('>I', 2))


class InventoryTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix='private-serial-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sections = self.root / 'sections'
        self.sections.mkdir()

    def add(self, name: str, text: str, rc: int = 0) -> None:
        data = text.encode()
        (self.sections / f'{name}.txt').write_bytes(data)
        with (self.root / 'section-status.txt').open('a') as status:
            status.write(f'{name:28} rc={rc:<3} bytes={len(data)}\n')

    def report(self, code: int = 0) -> str:
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        result = subprocess.run([sys.executable, '-B', str(SCRIPT), str(self.root)],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})
        self.assertNotIn('private-serial-', result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_zone_accounting(self) -> None:
        self.add('meminfo', 'MemTotal: 7887496 kB\n')
        self.add('memory_zones', '4096\nNode 0, zone DMA32\n present 978432\n managed 951424\n'
                 'Node 0, zone Normal\n present 524288\n managed 496162\n'
                 'Node 0, zone Movable\n present 0\n managed 0\n')
        report = self.report()
        self.assertIn('present=6010880 KiB managed=5790344 KiB', report)
        self.assertIn('MemTotal minus managed: +2097152 KiB', report)

    def test_incomplete_zones(self) -> None:
        self.add('memory_zones', '4096\nNode 0, zone DMA32\n present 100\n managed 98\n'
                 'Node 0, zone Normal\n present 50\n')
        self.assertIn('Zone accounting: UNKNOWN', self.report())

    def test_running_kernel_map(self) -> None:
        self.add('iomem_root', '  00a80000-01ffffff : Kernel code\n12345678-abcdef00 : private-serial-\n')
        self.add('dmesg_root', 'private-serial- Kernel image misaligned at boot, please fix your bootloader!')
        report = self.report()
        self.assertIn('Kernel code start: MATCH', report)
        self.assertIn('Stock kernel offset: MATCH', report)
        self.assertIn('alignment warning: seen', report)
        self.assertIn('staging and relocation: UNKNOWN', report)
        self.assertNotIn('00a80000', report)

    def test_masked_map(self) -> None:
        self.add('iomem_root', '00000000-00000000 : Kernel code\n')
        self.assertIn('Kernel code start: UNKNOWN', self.report())

    def test_ambiguous_map(self) -> None:
        self.add('iomem_root', '00a80000-01ffffff : Kernel code\n02000000-02ffffff : Kernel code\n')
        self.assertIn('Kernel code start: CONFLICTING', self.report())

    def test_stock_signals_and_memory_holes(self) -> None:
        self.add('00_summary', 'model: X88Pro20\ndt_compatible: rockchip,rk3566-box-demo-v10 rockchip,rk3566\n')
        self.add('cpuinfo', 'SoC id\t: 35662000\n')
        self.add('sdio_bus', '== mmc1:0001:1 vendor=0x024c device=0xc821 class=0x07\n')
        self.add('mmc_storage', '== /sys/block/mmcblk2 size_sectors=244277248 logical_block=512\n')
        self.add('devicetree_props', WIDTHS + prop('memory@0/reg', struct.pack(
            '>QQQQ', 0x200000, 0x8200000, 1 << 32, 2 << 30)))
        self.add('meminfo', 'MemTotal:     7887496 kB\n')
        self.add('gpu', 'module bifrost_kbase: version=1\n')
        self.add('surfaceflinger', 'GLES: ARM, Mali-G52, OpenGL ES 3.2\n')
        self.add('drm_display', '== /sys/class/drm/card0-HDMI-A-1\nstatus: connected\nmodes:\n3840x2160\n')
        self.add('drm_debug', '  mode: 3840x2160p30\n')
        self.add('media_vpu', 'crw-rw---- system media 10, 1 /dev/mpp_service\n')
        self.add('media_codecs_xml', '<MediaCodec name="OMX.rk.video_decoder.hevc" />')
        self.add('bluetooth', 'BtDeviceNode = /dev/ttyS1:H5\n')
        report = self.report()
        for signal in ['product', 'SoC', '00_summary compatible', 'memory end', 'mmcblk2',
                       'RTL8821CS', 'HDMI', 'mode hint', 'surfaceflinger', 'UART']:
            self.assertIn(signal + ': MATCH', report)
        for signal in ['CONFLICT', 'Type UNKNOWN', '0x180000000', 'MPP: seen', 'HEVC: declared',
                       'H5: seen', 'kbase: seen']:
            self.assertIn(signal, report)

    def test_differences_and_private_values(self) -> None:
        secret = 'private-serial-123 11:22:33:44:55:66 owner@example.org 10.1.2.3'
        self.add('00_summary', f'model: {secret}\nfingerprint: {secret}\n')
        self.add('devicetree_strings', f'compatible: rockchip,rk3588\nbootargs: {secret}')
        self.add('devicetree_props', WIDTHS + prop('memory/reg', struct.pack('>QQ', 0, 4 << 30)))
        self.add('bluetooth', f'name: {secret}\nBtDeviceNode=/dev/ttyS2\n')
        self.add('gpu', 'gpuinfo: Mali-G31\n')
        self.add('sdio_bus', 'SDIO_ID=0001:0002\n')
        self.add('media_codecs_xml', '<MediaCodec name="OMX.rk.video_decoder.av1" />')
        report = self.report()
        for value in secret.split():
            self.assertNotIn(value, report)
        for signal in ['product', 'compatible', 'UART', 'surfaceflinger', 'RTL8821CS', 'memory end', 'AV1']:
            self.assertIn(signal + ': DIFF', report)

    def test_incomplete_input(self) -> None:
        self.add('gpu', 'gpuinfo: Mali-G52', rc=124)
        self.add('media_vpu', 'ls: /dev/mpp_service: No such file or directory')
        self.add('bluetooth', 'crw-rw---- system bluetooth /dev/ttyS1\n')
        self.add('devicetree_props', WIDTHS + prop('memory/reg', b'bad'))
        self.add('00_summary', 'model: X88Pro20')
        (self.sections / '00_summary.txt').write_text('model: truncated')
        (self.root / 'skipped.txt').write_text('SKIPPED (needs root): drm_debug\n')
        (self.sections / 'surfaceflinger.txt').symlink_to(self.sections / 'gpu.txt')
        report = self.report()
        for value in ['gpu: failed', 'byte count differs', 'drm_debug: skipped', 'memory end: UNKNOWN',
                      'MPP: UNKNOWN', 'UART: UNKNOWN', 'surfaceflinger: UNKNOWN']:
            self.assertIn(value, report)
        self.assertNotIn(': MATCH', report)

    def test_non_root_display_modes_are_distinct(self) -> None:
        self.add('drm_display', '== /sys/class/drm/card0-HDMI-A-1\nstatus: connected\nmodes:\n3840x2160\n')
        self.add('dumpsys_display', 'DisplayDeviceInfo{"private-serial-TV": modeId 2, supportedModes '
                 '[{id=1, width=3840, height=2160, fps=30.0}, {id=2, width=1920, height=1080, fps=59.94}]}')
        report = self.report()
        self.assertIn('offered mode: MATCH', report)
        self.assertIn('active mode: MATCH', report)
        self.assertIn('mode hint: UNKNOWN', report)

    def test_realtek_stock_syntax_and_unrelated_usb_logs(self) -> None:
        self.add('bluetooth', '#BtDeviceNode=/dev/rtkbt_dev\nBtDeviceNode=?/dev/ttyS1:H5\n')
        self.add('dmesg', 'xhci-hcd: hci version 0x110\nrtl8821cs_fw\n')
        report = self.report()
        self.assertIn('configured UART: MATCH', report)
        self.assertIn('H5: seen', report)
        self.assertIn('Realtek version tuple: UNKNOWN', report)

    def test_ambiguous_uart_and_comments(self) -> None:
        self.add('bluetooth', 'BtDeviceNode=/dev/ttyS1 # H5\nDeviceNode=/dev/ttyS2\n'
                 'BtProtocol=H4 # H5\n')
        report = self.report()
        self.assertIn('configured UART: UNKNOWN', report)
        self.assertIn('H5: UNKNOWN', report)

    def test_realtek_controller_evidence(self) -> None:
        record = ('[    4.2] Bluetooth: hci0: RTL: examining hci_ver=08 hci_rev=000c '
                  'lmp_ver=08 lmp_subver=8821\n')
        self.add('dmesg', record + 'private-serial-123\n')
        self.assertIn('Realtek version tuple: MATCH', self.report())
        self.add('dmesg_root', record.replace('000c', '000a'))
        self.assertIn('Realtek version tuple: CONFLICTING', self.report())

    def test_partial_and_unrelated_controller_records(self) -> None:
        record = 'Bluetooth: hci1: RTL: examining hci_ver=08 hci_rev=000a lmp_ver=08 lmp_subver=8821\n'
        self.add('dmesg', record, rc=1)
        self.add('dmesg_root', record.replace('8821', '8821bad'))
        self.assertIn('Realtek version tuple: UNKNOWN', self.report())

    def test_invalid_directory(self) -> None:
        self.sections.rmdir()
        self.assertIn('sections/', self.report(2))


if __name__ == '__main__':
    unittest.main()
