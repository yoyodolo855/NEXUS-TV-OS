#!/usr/bin/env bash
# Regression test for scripts/host/collect-inventory.sh (bug found 2026-12-20).
#
# Bug: "adb shell" read the sections file from the shared stdin, so the run
# stopped after the first section. This test puts a fake "adb" first on PATH.
# The fake adb reads all of its stdin, like the real one can. The test then
# checks that every non-root section still produced an output file.
# No real device or adb is needed; nothing outside a temp folder is written.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d) || exit 1
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$TMP/bin"
printf '#!%s\n' "$(command -v bash)" > "$TMP/bin/adb"
cat >> "$TMP/bin/adb" <<'EOF'
[ "${1:-}" = "-s" ] && shift 2
case "${1:-}" in
  get-state) echo device ;;
  get-serialno) echo FAKE0001 ;;
  devices) echo "FAKE0001 device" ;;
  version) echo "fake adb" ;;
  shell|exec-out)
    cat > /dev/null          # swallow stdin, like real adb may
    if [ "${2:-}" = "id -u" ]; then echo 2000; else echo "fake output"; fi ;;
  *) echo "fake adb: unexpected $*" >&2; exit 1 ;;
esac
EOF
chmod +x "$TMP/bin/adb"

PATH="$TMP/bin:$PATH" bash "$ROOT/scripts/host/collect-inventory.sh" --out "$TMP/out" < /dev/null > "$TMP/log" 2>&1
rc=$?
if [ $rc -ne 0 ]; then echo "FAIL: collector exit $rc"; cat "$TMP/log"; exit 1; fi

expected=$(awk '/^### /{n=$2; r=0; for(i=3;i<=NF;i++) if($i=="root") r=1; if(!r) print n}' \
  "$ROOT/scripts/device/inventory-sections.txt" | sort -u)
outdir=$(find "$TMP/out" -mindepth 1 -maxdepth 1 -type d | head -1)
missing=0
cmp "$ROOT/scripts/device/inventory-sections.txt" "$outdir/inventory-sections.txt" || exit 1
actual=$(awk '{print $1}' "$outdir/section-status.txt" | sort)
if [ "$actual" != "$expected" ]; then echo 'FAIL: unexpected or duplicate sections'; exit 1; fi
for n in $expected; do
  if [ ! -e "$outdir/sections/$n.txt" ] && [ ! -e "$outdir/sections/$n.bin" ]; then
    echo "FAIL: no output for section $n"; missing=1
  fi
done
total=$(printf '%s\n' "$expected" | grep -c .)
if [ $missing -eq 0 ]; then echo "PASS: all $total non-root sections ran"; exit 0; fi
exit 1
