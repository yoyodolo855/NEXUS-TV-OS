#!/usr/bin/env bash
# NEXUS TV OS: read-only eMMC backup over ADB (Phase 2, method A in
# docs/recovery/BACKUP_PLAN.md).
#
# Needs: adb connected to the box with root (adb root on a userdebug build).
# On the box it only READS block devices (dd if=..., sha256sum). Nothing is
# written to the box. Output goes to OUTDIR on this host (keep it private:
# images contain serial, MAC and secure-storage data; never commit them).
#
# Usage: backup-emmc-adb.sh -s SERIAL OUTDIR [item ...]
#   items: partition names from /dev/block/by-name, or "head" (sectors
#   0-16383: GPT + idblock) or "tail" (last 33 sectors: backup GPT).
#   Default items: head tail uboot trust security misc dtbo vbmeta boot
#   recovery baseparameter logo metadata mmcblk2boot0 mmcblk2boot1 backup cache
#
# Each item is saved as ITEM.img.gz. The box-side SHA-256 must equal the
# host-side SHA-256 of the decompressed stream, or the item is retried once
# and then reported FAIL. Results are appended to OUTDIR/MANIFEST.txt.
set -u
SERIAL=""
if [ "${1:-}" = "-s" ]; then SERIAL=$2; shift 2; fi
OUT=${1:?usage: $0 -s SERIAL OUTDIR [item ...]}; shift
[ -n "$SERIAL" ] || { echo "ERROR: -s SERIAL required" >&2; exit 1; }
ITEMS=${*:-head tail uboot trust security misc dtbo vbmeta boot recovery baseparameter logo metadata mmcblk2boot0 mmcblk2boot1 backup cache}
A=(adb -s "$SERIAL")
mkdir -p "$OUT"; chmod 700 "$OUT"
umask 077

[ "$("${A[@]}" shell id -u </dev/null | tr -d '\r')" = "0" ] || { echo "ERROR: adb is not root" >&2; exit 2; }
total=$("${A[@]}" shell cat /sys/class/block/mmcblk2/size </dev/null | tr -d '\r')

# Box-side read command for an item (read-only dd).
src_cmd() {
  case "$1" in
    head) echo "dd if=/dev/block/mmcblk2 bs=512 count=16384" ;;
    tail) echo "dd if=/dev/block/mmcblk2 bs=512 skip=$((total-33)) count=33" ;;
    *)    echo "dd if=/dev/block/by-name/$1 bs=1048576" ;;
  esac
}

rc=0
for it in $ITEMS; do
  cmd=$(src_cmd "$it")
  ok=0
  for try in 1 2; do
    boxsum=$("${A[@]}" shell "$cmd 2>/dev/null | sha256sum" </dev/null | awk '{print $1}')
    "${A[@]}" exec-out "$cmd 2>/dev/null" </dev/null | gzip -6 > "$OUT/$it.img.gz"
    gzsum=$(gzip -dc "$OUT/$it.img.gz" | sha256sum | awk '{print $1}')
    bytes=$(gzip -dc "$OUT/$it.img.gz" | wc -c)
    if [ -n "$boxsum" ] && [ "$boxsum" = "$gzsum" ]; then ok=1; break; fi
    echo "retry $it (box=$boxsum host=$gzsum)" >&2
  done
  if [ $ok = 1 ]; then
    printf '%s PASS bytes=%s sha256=%s\n' "$it" "$bytes" "$boxsum" | tee -a "$OUT/MANIFEST.txt"
  else
    printf '%s FAIL\n' "$it" | tee -a "$OUT/MANIFEST.txt"; rc=1
  fi
done
exit $rc
