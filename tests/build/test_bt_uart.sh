#!/usr/bin/env bash
# Use only two pinned source files. Leave the caller's source untouched.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
src=${1:?path to Hardkernel 3d9a2eac source required}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
file=drivers/bluetooth/btrtl.c
mkdir -p "$tmp/drivers/bluetooth"
cp "$src/$file" "$tmp/$file"
grep -E '^#define HCI_(USB|UART)[[:space:]]' "$src/include/net/bluetooth/hci.h" > "$tmp/bus.h"
cd "$tmp"
echo "f6b9d02e9e6666a0afe7d65daef0c3cad84ee70dfe3fa0357ddd82ffed9e9112  $file" | sha256sum -c -
check_match() {
    # Keep the original IC_INFO flags, full table and first-match loop together.
    cat bus.h > matcher.h
    sed -n '/^#define RTL_CHIP_8723CS_CG/,/^}$/p' "$file" >> matcher.h
    nice -n 19 cc -std=c11 -I. "$@" "$root/kernel/bluetooth/match.c" -o match
    ./match
}
check_match -DBASELINE
git apply "$root/kernel/bluetooth/rtl8821cs-uart.patch"
check_match
