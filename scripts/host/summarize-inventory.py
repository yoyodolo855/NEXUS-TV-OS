#!/usr/bin/env python3
"""Print a private, offline evidence review for one extracted inventory directory."""

import argparse
import re
import stat
import sys
from pathlib import Path


def read_text(path: Path) -> str:
    # Never follow section links, read special files or ingest unbounded dumps.
    limit = 8 * 1024 * 1024
    try:
        info = path.lstat()
        if stat.S_ISREG(info.st_mode) and info.st_size <= limit:
            with path.open('rb') as file:
                data = file.read(limit + 1)
            if len(data) <= limit:
                return data.decode('utf-8', errors='surrogateescape')
    except OSError:
        pass
    return ''


def zone_totals(text: str) -> tuple[int, int] | None:
    """Return present and managed KiB from complete zone triples only."""
    lines = text.splitlines()
    if len(lines) < 4 or len(lines) % 3 != 1 or lines[0] not in ('4096', '16384', '65536'):
        return None
    scale = int(lines[0]) // 1024
    seen = set()
    present = managed = 0
    for i in range(1, len(lines), 3):
        zone = re.fullmatch(r'Node ([0-9]+), zone\s+(\w+)', lines[i])
        p = re.fullmatch(r'\s*present\s+([0-9]{1,16})', lines[i+1])
        m = re.fullmatch(r'\s*managed\s+([0-9]{1,16})', lines[i+2])
        if not zone or zone.groups() in seen or not p or not m or int(m[1]) > int(p[1]):
            return None
        seen.add(zone.groups())
        present += int(p[1]) * scale
        managed += int(m[1]) * scale
    return (present, managed) if managed else None


def memory_top(props: str) -> int | None:
    """Decode root memory reg tuples; reject incomplete or ambiguous cell layouts."""
    cells = {}
    for line in props.splitlines():
        match = re.fullmatch(
            r'/+(#address-cells|#size-cells|memory(?:@[0-9a-fA-F]+)?/reg) '
            r'\[\s*([0-9]{1,4})\] hex:([ 0-9a-fA-F]+)(?: str:.*)?', line
        )
        if not match:
            if re.match(r'/+memory(?:@[^/ ]+)?/reg ', line):
                return None
            continue
        key, size, raw = match.groups()
        try:
            value = bytes.fromhex(raw)
        except ValueError:
            return None
        if key in cells or len(value) != int(size) or not 0 < len(value) <= 1024:
            return None
        cells[key] = value
    one, two = b'\0\0\0\1', b'\0\0\0\2'
    widths = [cells.pop(key, None) for key in ('#address-cells', '#size-cells')]
    if any(width not in (one, two) for width in widths):
        return None
    address, size = [4 if width == one else 8 for width in widths]
    stride = address + size
    top = 0
    for reg in cells.values():
        if len(reg) % stride:
            return None
        for offset in range(0, len(reg), stride):
            split = offset + address
            base = int.from_bytes(reg[offset:split], 'big')
            length = int.from_bytes(reg[split:offset + stride], 'big')
            if not length or base + length > 2**(8 * address):
                return None
            top = max(top, base + length)
    return top or None


def field(text: str, name: str) -> str:
    match = re.search(rf'^{name}:[ \t]*(.*)$', text, re.M)
    if not match or re.search('denied|no such file|not found|cannot open', match[1], re.I):
        return ''
    return match[1].strip()


def compare(label: str, expected: str, result: bool | None) -> None:
    # Only developer-defined labels and expectations reach stdout.
    verdict = 'UNKNOWN' if result is None else 'MATCH' if result else 'DIFF'
    print(f'- {label}: {verdict} (expected {expected})')


def bluetooth_evidence(config: str, logs: list[str]) -> None:
    # Realtek's stock rtkbt.conf includes a literal '?' before the device path.
    ports = set()
    protocols = set()
    for line in config.splitlines():
        key, sep, value = line.partition('#')[0].partition('=')
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip().upper()
        if key in ('btdevicenode', 'devicenode'):
            node, _, protocol = value.partition(':')
            ports.add(node.removeprefix('?'))
            if protocol:
                protocols.add(protocol)
        elif key in ('hcitransport', 'btprotocol'):
            protocols.add(value)
    uart = re.fullmatch(r'/DEV/TTYS([0-9]+)', next(iter(ports))) if len(ports) == 1 else None
    compare('bluetooth configured UART', 'ttyS1', uart[1] == '1' if uart else None)
    print('- bluetooth H5: ' + ('seen' if protocols == {'H5'} else 'UNKNOWN'))

    # btrtl.c prints one record per local-version read. The bus is absent:
    # USB 8821C and UART 8821CS share this tuple. Never infer a UART binding.
    pattern = re.compile(
        r'^(?:<\d+>)?(?:\[\s*\d+\.\d+\]\s*)?Bluetooth: hci\d+: RTL: examining '
        r'hci_ver=([0-9a-f]{2}) hci_rev=([0-9a-f]{4}) lmp_ver=[0-9a-f]{2} '
        r'lmp_subver=([0-9a-f]{4})\s*$', re.I)
    versions = {match.groups() for log in logs for line in log.lower().splitlines()
                if (match := pattern.fullmatch(line))}
    if len(versions) > 1:
        print('- Realtek version tuple: CONFLICTING (review controller and boot context)')
    else:
        compare('Realtek version tuple', '08/000c/8821; bus and chip unverified',
                versions == {('08', '000c', '8821')} if versions else None)


def placement_evidence(iomem: str, logs: list[str]) -> None:
    # Linux exposes the running kernel's map, not the earlier USB download buffer.
    print('\n## Running stock kernel (never boot authorization)')
    rows = re.findall(r'^\s*([0-9a-f]{8,16})-([0-9a-f]{8,16})\s*:\s*Kernel code\s*$',
                      iomem, re.M | re.I)
    ranges = {(int(a, 16), int(b, 16)) for a, b in rows}
    if len(ranges) > 1:
        print('- Kernel code start: CONFLICTING')
    elif ranges and (pair := next(iter(ranges)))[0] > 0 and pair[1] > pair[0]:
        compare('Kernel code start', 'stored kernel_addr_r', pair[0] == 0xa80000)
        compare('Stock kernel offset', '512 KiB within 2 MiB', pair[0] % (2 << 20) == 0x80000)
    else:
        print('- Kernel code start: UNKNOWN (absent, masked or invalid)')
    warning = any('kernel image misaligned at boot' in log.lower() for log in logs)
    print('- Kernel alignment warning: ' + ('seen' if warning else 'UNKNOWN'))
    print('- Active loader staging and relocation: UNKNOWN; require separate evidence.')


def summarize(folder: Path) -> None:
    status = read_text(folder / 'section-status.txt')
    skipped = read_text(folder / 'skipped.txt')
    print('# X88 Pro 20 — stock evidence review\n\n## Input gaps')

    def section(name: str) -> str:
        text = read_text(folder / 'sections' / f'{name}.txt')
        row = re.search(rf'^{name}\s+rc=([0-9]+)\s+bytes=([0-9]+)', status, re.M)
        if re.search(rf'^SKIPPED .*: {name}\s*$', skipped, re.M):
            reason = 'skipped'
        elif row and row[1] != '0':
            reason = 'failed or partial'
        elif not text.strip():
            reason = 'missing, empty or unreadable'
        elif row and row[2] != str(len(text.encode(errors='surrogateescape'))):
            reason = 'byte count differs'
        else:
            if not row:
                print(f'- {name}: status unavailable; using unverified text')
            return text
        print(f'- {name}: {reason}; excluded')
        return ''

    summary = section('00_summary')
    cpu = section('cpuinfo')
    dt = section('devicetree_strings')
    props = section('devicetree_props')
    mem = section('meminfo')
    zones = zone_totals(section('memory_zones'))
    mmc = section('mmc_storage')
    sdio = section('sdio_bus')
    drm = section('drm_display')
    display = section('dumpsys_display')
    debug = section('drm_debug')
    gpu = section('gpu') + '\n' + section('surfaceflinger')
    media = section('media_vpu')
    codecs = section('media_codecs_xml')
    bt = section('bluetooth')
    kernel_logs = [section('dmesg'), section('dmesg_root')]
    iomem = section('iomem_root')
    placement_evidence(iomem, kernel_logs)

    print('\n## Board identity')
    model = field(summary, 'model')
    compare('00_summary product', 'X88Pro20', model == 'X88Pro20' if model else None)
    soc = re.search(r'^\s*SoC\s*id\s*:\s*(?:0x)?([0-9a-f]{8})\s*$', cpu, re.M | re.I)
    compare('cpuinfo SoC', 'RK3566 / 35662000', soc[1] == '35662000' if soc else None)
    for source, text, prefix in [('00_summary', summary, 'dt_'), ('devicetree_strings', dt, '')]:
        board = field(text, prefix + 'model')
        reference = 'Rockchip RK3566 BOX DEMO V10 ANDROID Board'
        compare(source + ' DT model', reference, board == reference if board else None)
        compatible = field(text, prefix + 'compatible').split()
        expected = 'rockchip,rk3566-box-demo-v10'
        compare(source + ' compatible', expected, expected in compatible if compatible else None)
    sectors = re.search(r'^== /sys/block/mmcblk2 size_sectors=([0-9]+)\b', mmc, re.M)
    compare('mmc_storage mmcblk2', '244277248 sectors', sectors[1] == '244277248' if sectors else None)
    ids = re.findall(r'^SDIO_ID=([A-F0-9]{4}:[A-F0-9]{4})$', sdio.upper(), re.M)
    ids.extend(f'{v}:{d}' for v, d in re.findall(
        r'^== \S+ VENDOR=0X([A-F0-9]{4}) DEVICE=0X([A-F0-9]{4})\b', sdio.upper(), re.M))
    compare('sdio_bus RTL8821CS', '024C:C821', '024C:C821' in ids if ids else None)
    print('- PCB revision UNKNOWN: inspect board markings. DT identifies a reference design.')

    print('\n## DRAM')
    top = memory_top(props)
    compare('devicetree_props memory end', '0x180000000 (6 GiB inferred)',
            top == 6 * 2**30 if top else None)
    if top:
        print(f'- Highest exclusive address: 0x{top:x}; ranges may contain holes.')
    total = field(mem, 'MemTotal') or field(summary, 'mem_total').removeprefix('MemTotal:').strip()
    kb = re.fullmatch(r'([0-9]{1,9})\s+kB', total)
    if zones:
        print(f'- Zone accounting: present={zones[0]} KiB managed={zones[1]} KiB')
        if kb:
            print(f'- MemTotal minus managed: {int(kb[1]) - zones[1]:+d} KiB')
    else:
        print('- Zone accounting: UNKNOWN')
    compare('meminfo / summary MemTotal', 'stock 7887496 kB, unreliable',
            int(kb[1]) == 7887496 if kb else None)
    if kb and top and int(kb[1]) * 1024 > top:
        print('- CONFLICT: MemTotal exceeds DT memory end. Do not infer capacity from MemTotal.')
    print('- Type UNKNOWN (DDR3 reported only). Timing tables cannot identify installed chips.\n'
          '- Bootloader work blocked pending chip markings or UART DDR banner.')

    print('\n## Display, GPU, media and Bluetooth')
    hdmi = re.search(r'^== /sys/class/drm/card\d+-HDMI[^\n]*\nstatus: (connected|disconnected)$', drm, re.M)
    compare('drm_display HDMI', 'connected on test TV', hdmi[1] == 'connected' if hdmi else None)
    if hdmi:
        connector = drm[hdmi.end():].split('\n== ', 1)[0].split('edid_hex:', 1)[0]
        modes = re.findall(r'^([0-9]{3,4}x[0-9]{3,4})$', connector, re.M)
        compare('drm_display offered mode', '3840x2160', '3840x2160' in modes if modes else None)
    for line in display.splitlines():
        if 'DisplayDeviceInfo{' not in line:
            continue
        active = re.search(r'\bmodeId (\d+)\b', line)
        if active:
            ui = re.search(r'\{id=' + active[1] + r', width=(\d+), height=(\d+), fps=(\d{1,3}(?:\.\d+)?)\b', line)
            if ui:
                compare('dumpsys_display first reported active mode', '1920x1080 at ~60 Hz',
                        (ui[1], ui[2]) == ('1920', '1080') and 59.9 <= float(ui[3]) <= 60.1)
                break
    else:
        print('- dumpsys_display active mode: UNKNOWN')
    mode = re.search(r'\bmode:\s*(\d{3,4}x\d{3,4}[pi@]\d{2,3})\b', debug, re.I)
    compare('drm_debug mode hint', '3840x2160p30', mode[1].lower() == '3840x2160p30' if mode else None)
    mali = re.search(r'\bMali[- ](G\d+)\b', gpu, re.I)
    compare('gpu / surfaceflinger', 'Mali-G52', mali[1].upper() == 'G52' if mali else None)
    bluetooth_evidence(bt, kernel_logs)
    for label, text, pattern in [
        ('gpu kbase', gpu, r'^module (?:bifrost|mali)_kbase:'),
        ('gpu G52 ID', gpu, r'^gpuinfo: .*\b0x7402\b'),
        ('media_vpu MPP', media, r'^c\S+ .* /dev/mpp_service$'),
        ('bluetooth HAL 1.0', bt, r'android\.hardware\.bluetooth@1\.0::IBluetoothHci'),
    ]:
        print(f"- {label}: {'seen' if re.search(pattern, text, re.M | re.I) else 'UNKNOWN'}")
    declarations = {name.lower() for name in re.findall(
        r'<MediaCodec\s+[^>]*?name="OMX\.rk\.video_decoder\.(\w+)"', codecs, re.I)}
    for codec in ('avc', 'hevc', 'vp9', 'av1'):
        verdict = 'declared' if codec in declarations else 'UNKNOWN'
        if codec == 'av1' and codec in declarations:
            verdict = 'DIFF (unexpected declaration)'
        print(f'- media_codecs_xml Rockchip OMX {codec.upper()}: {verdict}')
    print('- Verify active HDMI refresh vs UI cadence, playback, and BT version/function separately.\n'
          '- Missing signals do not prove absence. Review privately before sharing.')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path, help='collector directory containing sections/')
    folder = parser.parse_args().inventory
    sections = folder / 'sections'
    if folder.is_symlink() or sections.is_symlink() or not sections.is_dir():
        print('Expected an inventory directory containing a real sections/ directory.', file=sys.stderr)
        return 2
    summarize(folder)
    return 0


if __name__ == '__main__':
    sys.exit(main())
