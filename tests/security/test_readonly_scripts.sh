#!/usr/bin/env bash
# NEXUS TV OS: static audit that device-side and inventory scripts are read-only.
#
# Scans:
#   scripts/device/**, scripts/diagnostics/**   (commands that run ON the TV box)
#   scripts/host/collect-inventory.{sh,ps1}     (which adb subcommands are used)
#
# Fails (exit 1) on any write-capable command or redirect to a file.
# This is a conservative pattern check; it does not replace human review.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
fail=0
count=0

# Commands that must never appear in a command position in device-side code.
FORBIDDEN='(^|[;&|(`[:space:]])(setprop|resetprop|settings[[:space:]]+(put|delete|reset)|pm[[:space:]]+(install|uninstall|clear|disable|disable-user|enable|grant|revoke|hide|unhide|suspend|set-[a-z-]+|trim-caches|reset-permissions)|cmd[[:space:]]+[a-z_]+[[:space:]]+(set[a-z-]*|put|enable|disable|reset|clear|connect|disconnect|start|stop|force[a-z-]*)|svc|reboot|shutdown|poweroff|halt|dd|mount|umount|remount|rm|rmdir|mv|cp|ln|chmod|chown|chcon|restorecon|touch|mkdir|truncate|tee|sed[[:space:]]+-i|input|am[[:space:]]+(start|startservice|broadcast|force-stop|kill|instrument|stop)|wm[[:space:]]+(size|density|overscan)|monkey|fastboot|rkdeveloptool|upgrade_tool|flash_image|uncrypt|vdc|sgdisk|sfdisk|parted|fdisk|mkfs[.a-z0-9]*|mke2fs|make_f2fs|blkdiscard|insmod|rmmod|modprobe|kill|killall|pkill|start|stop|setenforce|wipe|nc|curl|wget|ping)([[:space:]]|;|$)'
FUSE='efuse|otp_write|oem[[:space:]]+(lock|unlock)|flashing[[:space:]]+(lock|unlock)'

# One awk pass per file (fast even on slow shells).
audit_device_file() {
  awk -v F="$1" -v FORB="$FORBIDDEN" -v FUSE="$FUSE" '
    function rep(msg) { printf "FAIL: %s:%d: %s\n      > %s\n", F, NR, msg, $0; bad=1 }
    /^[[:space:]]*(#|$)/ { next }
    {
      c=$0
      gsub(/[0-9]?>&[0-9]/, "", c)            # 2>&1
      gsub(/[0-9]?>[[:space:]]*\/dev\/null/, "", c)
      gsub(/\047[^\047]*\047/, "", c)          # single-quoted literals
      gsub(/"[^"$]*"/, "", c)                 # double-quoted literals w/o expansion
      gsub(/->|=>/, "", c)
      if (c ~ />/) rep("output redirect to a file (device scripts must not write)")
      if (c ~ FORB) rep("write-capable or state-changing command")
      if (tolower($0) ~ FUSE) rep("fuse/lock related operation")
    }
    END { exit bad }' "$1" || fail=1
}

while IFS= read -r -d '' f; do
  audit_device_file "$f"; count=$((count+1))
done < <(find "$ROOT/scripts/device" "$ROOT/scripts/diagnostics" -type f \
           -not -path '*/__pycache__/*' -not -name '*.pyc' -print0 2>/dev/null)

# Host collectors: forbid adb subcommands that change the device.
for f in "$ROOT/scripts/host/collect-inventory.sh" "$ROOT/scripts/host/collect-inventory.ps1"; do
  if [ ! -f "$f" ]; then echo "FAIL: missing $f"; fail=1; continue; fi
  count=$((count+1))
  awk -v F="$f" '
    /^[[:space:]]*#/ { next }
    {
      if (match($0, /(ADB\[@\]\}"|adbExe["` ]|Adb @\(|(^|[^A-Za-z_])adb)[[:space:]]*"?(push|install|install-multiple|uninstall|sideload|reboot|remount|disable-verity|enable-verity|tcpip|forward|reverse)([^A-Za-z-]|$)/)) {
        printf "FAIL: %s:%d: forbidden adb subcommand\n      > %s\n", F, NR, $0; bad=1
      }
    }
    END { exit bad }' "$f" || fail=1
done

if [ "$fail" -ne 0 ]; then
  echo "READ-ONLY AUDIT: FAIL ($count files checked)"
  exit 1
fi
echo "READ-ONLY AUDIT: PASS ($count files checked)"
