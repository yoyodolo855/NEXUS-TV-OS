#!/usr/bin/env python3
"""Compare a local Realtek config's UART fields with the stock reference."""

import argparse
import hashlib
import struct
import sys


HEADER = struct.Struct('<IH')
ENTRY = struct.Struct('<HB')
MAX_SIZE = HEADER.size + 0xffff
STOCK = (0x04928002, True)


def parse_config(data):
    if len(data) > MAX_SIZE:
        raise ValueError('config too large')
    if len(data) < HEADER.size:
        raise ValueError('truncated config header')
    magic, length = HEADER.unpack_from(data)
    if magic != 0x8723ab55 or length != len(data) - HEADER.size:
        raise ValueError('invalid signature or payload length')

    uart = None
    pos = HEADER.size
    while pos < len(data):
        if len(data) - pos < ENTRY.size:
            raise ValueError('truncated entry header')
        offset, size = ENTRY.unpack_from(data, pos)
        pos += ENTRY.size
        if size > len(data) - pos:
            raise ValueError('truncated entry payload')
        if offset == 0x000c:
            if uart is not None or size < 4:
                raise ValueError('duplicate or short UART entry')
            code, = struct.unpack_from('<I', data, pos)
            flow = size >= 13 and bool(data[pos + 12] & 0x04)
            uart = code, flow
        pos += size
    if uart is None:
        raise ValueError('missing UART entry')
    return uart


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', help='config file or - for standard input')
    args = parser.parse_args()
    try:
        if args.config == '-':
            data = sys.stdin.buffer.read(MAX_SIZE + 1)
        else:
            with open(args.config, 'rb') as source:
                data = source.read(MAX_SIZE + 1)
        code, flow = parse_config(data)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    match = (code, flow) == STOCK
    print(f'bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}')
    print(f"code=0x{code:08x} flow={'on' if flow else 'off'} "
          f"stock_uart={'match' if match else 'mismatch'}")
    return 0 if match else 1


if __name__ == '__main__':
    sys.exit(main())
