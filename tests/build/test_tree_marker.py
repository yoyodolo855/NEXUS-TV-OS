"""The two embedded DTB copies must be distinguishable by one inert marker.

A RAM boot answers "which DTB did the loader pass" from pstore alone only if the
two copies the packer emits differ in something the kernel preserves and ignores.
scripts/build/lab-tree-marker.sh adds /reserved-memory/nexus-ramboot-marker with
a plain string, and scripts/build/verify-boot-layout.py proves the packed image
carries two different tags.  Both are exercised here against real fdt helpers
and a synthetic board-shaped tree, so no kernel checkout is needed.
"""
import hashlib
import os
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
MARKER = ROOT / 'scripts/build/lab-tree-marker.sh'
ISOLATION = ROOT / 'scripts/build/lab-isolation.sh'
VERIFY = runpy.run_path(str(ROOT / 'scripts/build/verify-boot-layout.py'))
NODE = '/reserved-memory/nexus-ramboot-marker'

PAGE = 2048
# The twenty nodes lab-isolation.sh must see disabled on every lab tree.
ISOLATED = (
    'sdhci@fe310000', 'dwmmc@fe000000', 'dwmmc@fe2b0000', 'dwmmc@fe2c0000',
    'vendor-storage', 'wireless-wlan', 'wireless-bluetooth', 'ethernet@fe010000',
    'usbdrd', 'usbhost', 'usb@fd800000', 'usb@fd840000', 'usb@fd880000',
    'usb@fd8c0000', 'sata@fc400000', 'sata@fc800000', 'pcie@fe260000',
    'spi@fe300000', 'nand-controller@fe330000', 'nandc@fe330000',
)

BOARD_DTS = '''/dts-v1/;
/ {{
  model = "nexus,x88-pro-20";
  compatible = "nexus,x88pro20", "rockchip,rk3566";
  #address-cells = <2>;
  #size-cells = <2>;
  chosen {{ bootargs = "earlycon=uart8250,mmio32,0xfe660000 console=ttyFIQ0"; }};
  reserved-memory {{
    #address-cells = <2>;
    #size-cells = <2>;
    ranges;
    ramoops@110000 {{
      reg = <0x0 0x110000 0x0 0xf0000>;
      record-size = <0x20000>;
      console-size = <0x80000>;
      pmsg-size = <0x50000>;
    }};
  }};
{devices}
}};
'''


def board_tree(directory):
    """Compile a board-shaped DTB whose twenty isolated nodes are disabled."""
    devices = '\n'.join(
        f'  {name} {{ status = "disabled"; }};' for name in ISOLATED)
    dts = Path(directory) / 'board.dts'
    dtb = Path(directory) / 'board.dtb'
    dts.write_text(BOARD_DTS.format(devices=devices), encoding='utf-8')
    subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', str(dtb), str(dts)],
                   check=True)
    return dtb


def decoded(dtb):
    return subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', str(dtb)],
                          check=True, capture_output=True).stdout.decode()


def packed_image(first, second, directory):
    """The v2 layout mkbootimg writes for a one-entry Rockchip resource."""
    kernel, ram = bytes(56) + b'ARMd' + bytes(4), b'\x1f\x8btest'
    first_bytes, second_bytes = first.read_bytes(), second.read_bytes()
    resource = bytearray(1024)
    struct.pack_into('<4sHHBBBxI', resource, 0, b'RSCE', 0, 0, 1, 1, 1, 1)
    struct.pack_into('<4s220s32sIII', resource, 512, b'ENTR', b'rk-kernel.dtb',
                     hashlib.sha1(second_bytes).digest(), 20, 2, len(second_bytes))
    resource.extend(second_bytes + bytes(-len(second_bytes) % 512))
    payloads = [kernel, ram, bytes(resource), b'', first_bytes]
    offset = PAGE
    for payload in payloads:
        offset = (offset + len(payload) + PAGE - 1) // PAGE * PAGE
    image = bytearray(offset)
    image[:8] = b'ANDROID!'
    struct.pack_into('<9I', image, 8, len(kernel), 0x10008000, len(ram), 0x11000000,
                     len(resource), 0x10f00000, 0x10000100, PAGE, 2)
    image[48:57] = b'NEXUS-LAB'
    cmdline = b'console=ttyFIQ0,1500000n8 rdinit=/init panic=5 reboot=panic_warm'
    image[64:64 + len(cmdline)] = cmdline
    struct.pack_into('<IQIIQ', image, 1632, 0, 0, 1660, len(first_bytes), 0x11f00000)
    position, legacy = PAGE, hashlib.sha1()
    for payload in payloads:
        image[position:position + len(payload)] = payload
        legacy.update(payload)
        legacy.update(struct.pack('<I', len(payload)))
        position = (position + len(payload) + PAGE - 1) // PAGE * PAGE
    image[576:596] = legacy.digest()
    path = Path(directory) / 'layout.img'
    path.write_bytes(image)
    kernel_path = Path(directory) / 'kernel.bin'
    ram_path = Path(directory) / 'ram.gz'
    kernel_path.write_bytes(kernel)
    ram_path.write_bytes(ram)
    return path, kernel_path, ram_path


class TreeMarkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.source = board_tree(self.dir)
        self.lab = self.dir / 'lab.dtb'
        subprocess.run(['bash', str(ISOLATION), 'apply', str(self.source), str(self.lab)],
                       check=True, capture_output=True)

    def tearDown(self):
        self.temp.cleanup()

    def mark(self, tag, name=None):
        out = self.dir / f'{name or tag}.dtb'
        subprocess.run(['bash', str(MARKER), 'apply', str(self.lab), str(out), tag],
                       check=True, capture_output=True)
        return out

    def test_the_two_copies_differ_only_in_the_tag(self):
        head, second = self.mark('head'), self.mark('second')
        self.assertNotEqual(head.read_bytes(), second.read_bytes())
        # Ignoring the one tag string, the decoded trees are identical.
        self.assertEqual(decoded(head).replace('"head"', '"second"'), decoded(second))
        # Each carries its own tag at the path init.c reads.
        for tree, tag in ((head, 'head'), (second, 'second')):
            found = subprocess.run(
                ['fdtget', '-t', 's', str(tree), NODE, 'nexus,present'],
                check=True, capture_output=True).stdout.decode().strip()
            self.assertEqual(found, tag)

    def test_the_marker_is_inert(self):
        tree = self.mark('head')
        # No reg or size: fdt_scan_reserved_mem and fdt_init_reserved_mem skip it.
        properties = subprocess.run(['fdtget', '-p', str(tree), NODE],
                                    check=True, capture_output=True).stdout.decode()
        self.assertNotIn('reg', properties.split())
        self.assertNotIn('size', properties.split())
        self.assertIn('disabled', decoded(tree))
        # Isolation still passes on a marked tree.
        subprocess.run(['bash', str(ISOLATION), 'check', str(tree)], check=True,
                       capture_output=True)

    def test_the_lab_isolation_guard_is_seen_by_the_marker(self):
        # The marker adds no isolated node and removes none.
        tree = self.mark('head')
        children = subprocess.run(['fdtget', '-l', str(tree), '/'],
                                  check=True, capture_output=True).stdout.decode()
        for name in ISOLATED:
            self.assertIn(name, children)

    def test_packed_copies_carry_distinct_tags(self):
        head, second = self.mark('head'), self.mark('second')
        image, kernel, ram = packed_image(head, second, self.dir)
        size, addresses = VERIFY['verify'](image.read_bytes(), kernel.read_bytes(),
                                          ram.read_bytes(), head.read_bytes(),
                                          second.read_bytes())
        self.assertEqual(size, image.stat().st_size)
        self.assertEqual(VERIFY['marker_parts'](head.read_bytes()), b'head')
        self.assertEqual(VERIFY['marker_parts'](second.read_bytes()), b'second')
        # A whole boot image is not a tree; only its embedded copies are parsed.
        with self.assertRaises(ValueError):
            VERIFY['marker_parts'](image.read_bytes())
        line = VERIFY['compare_copies'](VERIFY['marker_parts'](head.read_bytes()),
                                        VERIFY['marker_parts'](second.read_bytes()))
        self.assertEqual(line, 'DTB marker: header=head second=second')

    def test_verify_rejects_identical_copies_as_indistinguishable(self):
        head = self.mark('head')
        with self.assertRaises(ValueError):
            VERIFY['compare_copies'](b'head', b'head')
        with self.assertRaises(ValueError):
            VERIFY['compare_copies'](None, b'second')
        self.assertEqual(VERIFY['compare_copies'](None, None),
                         'DTB marker: neither copy is marked (stock tree)')

    def test_marker_rejects_an_already_marked_input(self):
        head = self.mark('head')
        result = subprocess.run(
            ['bash', str(MARKER), 'apply', str(head), str(self.dir / 'again.dtb'), 'second'],
            capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.dir / 'again.dtb').exists())

    def test_marker_rejects_a_bad_tag_and_an_existing_output(self):
        for tag in ('B.1', 'too-long-a-tag-name', 'Has Space', ''):
            with self.subTest(tag=tag):
                result = subprocess.run(
                    ['bash', str(MARKER), 'apply', str(self.lab), str(self.dir / 'x.dtb'), tag],
                    capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.dir / 'x.dtb').exists())
        existing = self.mark('head')
        result = subprocess.run(
            ['bash', str(MARKER), 'apply', str(self.lab), str(existing), 'second'],
            capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_marker_check_rejects_a_reg_or_size_on_the_node(self):
        tree = self.mark('head')
        subprocess.run(['fdtput', '-t', 'x', str(tree), NODE, 'size', '0', '0', '0', '16'],
                       check=True, capture_output=True)
        result = subprocess.run(['bash', str(MARKER), 'check', str(tree), 'head'],
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'no reg or size', result.stderr)


if __name__ == '__main__':
    unittest.main()
