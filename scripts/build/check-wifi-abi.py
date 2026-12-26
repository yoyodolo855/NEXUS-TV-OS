#!/usr/bin/env python3
"""Check the pinned RTL8821CS module set against existing kernel outputs."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys


DEPS = {
    'rtw_core': set(),
    'rtw_sdio': {'rtw_core'},
    'rtw_8821c': {'rtw_core'},
    'rtw_8821cs': {'rtw_sdio', 'rtw_8821c'},
}
ALIAS = 'sdio:c*v024CdC821*'
FIRMWARE = 'rtw88/rtw8821c_fw.bin'
FW_SHA256 = '2ef409bc418549fcf294061dd0cae1fc22fd9da79b60524950b25de18732f3f0'
SYMBOL = r'[A-Za-z_][A-Za-z_0-9]*'


def inspect(path, *command):
    result = subprocess.run([*command, str(path)], capture_output=True, text=True)
    if result.returncode or result.stderr:
        raise ValueError(f'{path}: {command}: {result.stderr.strip() or result.returncode}')
    return result.stdout


def symbols(text, source, *, manifest=False):
    rows = {}
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split()
        where = f'{source}:{number}'
        if len(fields) not in ((4, 5) if manifest else (2,)):
            raise ValueError(f'{where}: malformed row: {line!r}')
        crc, name = fields[:2]
        if (not re.fullmatch(r'0x[0-9a-fA-F]{8}', crc) or crc == '0x00000000'
                or not re.fullmatch(SYMBOL, name)):
            raise ValueError(f'{where}: invalid CRC or symbol: {line!r}')
        if name in rows:
            raise ValueError(f'{where}: duplicate symbol {name}')
        if manifest:
            if (not re.fullmatch(r'[A-Za-z0-9_.+/-]*[A-Za-z0-9_+-]', fields[2])
                    or fields[3] not in ('EXPORT_SYMBOL', 'EXPORT_SYMBOL_GPL')
                    or (len(fields) == 5 and not re.fullmatch(SYMBOL, fields[4]))):
                raise ValueError(f'{where}: malformed export: {line!r}')
            rows[name] = (crc.lower(), Path(fields[2]).name)
        else:
            rows[name] = crc.lower()
    if not rows:
        raise ValueError(f'{source}: empty symbol table')
    return rows


def metadata(path, name, release):
    def field(key):
        values = inspect(path, 'modinfo', '-F', key).splitlines()
        if len(values) != 1:
            raise ValueError(f'{path}: expected one {key} field, got {values}')
        return values[0]

    if field('name') != name:
        raise ValueError(f'{path}: wrong module name')
    depends = field('depends')
    if sorted(depends.split(',') if depends else []) != sorted(DEPS[name]):
        raise ValueError(f'{path}: unexpected module dependencies')
    firmware = inspect(path, 'modinfo', '-F', 'firmware').splitlines()
    if firmware != ([FIRMWARE] if name == 'rtw_8821c' else []):
        raise ValueError(f'{path}: unexpected firmware declaration')
    magic = field('vermagic').split()
    if magic[:1] != [release] or 'modversions' not in magic or 'aarch64' not in magic:
        raise ValueError(f'{path}: expected {release} modversions aarch64, got {magic}')
    if name == 'rtw_8821cs' and field('alias').lower() != ALIAS.lower():
        raise ValueError(f'{path}: expected alias {ALIAS}')
    return magic


def check(kernel, wifi):
    candidate = wifi / 'firmware' / Path(FIRMWARE).name
    if (candidate.parent.is_symlink() or candidate.is_symlink() or not candidate.is_file()
            or candidate.stat().st_size != 139472
            or hashlib.sha256(candidate.read_bytes()).hexdigest() != FW_SHA256):
        raise ValueError('missing or unexpected RTL8821C firmware in driver export')
    release = (kernel / 'include/config/kernel.release').read_text().removesuffix('\n')
    if not re.fullmatch(r'[0-9][A-Za-z0-9._+-]{0,63}', release):
        raise ValueError(f'invalid kernel release: {release!r}')
    kernel_file, wifi_file = kernel / 'Module.symvers', wifi / 'Module.symvers'
    base = symbols(kernel_file.read_text(), kernel_file, manifest=True)
    external = symbols(wifi_file.read_text(), wifi_file, manifest=True)
    overlap = base.keys() & external.keys()
    if overlap:
        raise ValueError(f'duplicate kernel/Wi-Fi exports: {sorted(overlap)}')
    if {owner for _, owner in external.values()} != set().union(*DEPS.values()):
        raise ValueError(f'{wifi_file}: missing or unexpected provider')
    reference = None
    report = []
    for name, dependencies in DEPS.items():
        path = wifi / f'{name}.ko'
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f'{path}: missing or empty module')
        magic = metadata(path, name, release)
        if reference is not None and magic != reference:
            raise ValueError(f'{path}: inconsistent vermagic')
        reference = magic
        expected = {s: crc for s, (crc, owner) in external.items() if owner == name}
        if expected:
            exports = symbols(inspect(path, 'modprobe', '--show-exports'), f'{path} exports')
            for symbol in sorted(exports.keys() | expected.keys()):
                if exports.get(symbol) != expected.get(symbol):
                    raise ValueError(f'{path}: export {symbol} disagrees with {wifi_file}')
        imports = symbols(inspect(path, 'modprobe', '--show-modversions'), f'{path} imports')
        if 'module_layout' not in imports or 'module_layout' not in base:
            raise ValueError(f'{path}: missing kernel module_layout')
        if not (imports.keys() & base.keys()) - {'module_layout'}:
            raise ValueError(f'{path}: missing kernel imports beyond module_layout')
        providers = set()
        peers = 0
        for symbol, crc in imports.items():
            if symbol in external:
                wanted, provider = external[symbol]
                providers.add(provider)
                peers += 1
            elif symbol in base:
                wanted, provider = base[symbol]
            else:
                raise ValueError(f'{path}: unresolved symbol {symbol}')
            if wanted != crc:
                raise ValueError(f'{path}: {symbol} has {crc}, {provider} exports {wanted}')
        if providers != dependencies:
            raise ValueError(f'{path}: expected providers {sorted(dependencies)}, got {sorted(providers)}')
        report.append(f'{name}: {len(imports) - peers} kernel, {peers} inter-module imports')
    return [*report, f'Wi-Fi ABI PASS: {release} {ALIAS} firmware={FIRMWARE} {FW_SHA256}']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kernel_out', type=Path)
    parser.add_argument('wifi_out', type=Path)
    args = parser.parse_args()
    try:
        print(*check(args.kernel_out.resolve(), args.wifi_out.resolve()), sep='\n')
    except (OSError, ValueError) as error:
        print(f'Wi-Fi ABI FAIL: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
