#!/usr/bin/env bash
# Local build only: unsigned test artifact, no device or release key access.
set -euo pipefail
cd "$(dirname "$0")/../.."
tools=$HOME/.cache/nexus-android
out=${1:?new output directory required}
mkdir -p "$(dirname "$out")"
mkdir "$out"
out=$(realpath "$out")
echo "802de40af3f2967e56c4d1e9b75a19963815bf4b6c73ce2bbd24ecd9f7561e10  $tools/android.jar" | sha256sum -c -
echo "a26ee56252adcff6752c379ae255a0ad538ebec60189e078ec6855487107637d  $tools/extracted/data/data/com.termux/files/usr/share/java/d8.jar" | sha256sum -c -
aapt2 link -I "$tools/android.jar" --manifest launcher/probe/AndroidManifest.xml -o "$out/base.apk"
proot-distro login ubuntu --bind "$PWD/launcher:/launcher" --bind "$tools:/sdk" --bind "$out:/build" -- bash -se <<'JAVA'
cd /build
mkdir classes
javac -J-Xmx160m -Xlint:all -Werror --release 17 -cp /sdk/android.jar -d classes \
  /launcher/src/org/nexustv/launcher/GridFocus.java /launcher/src/org/nexustv/launcher/AppCatalog.java \
  /launcher/src/org/nexustv/launcher/Direction.java /launcher/src/org/nexustv/launcher/WrapPolicy.java \
  /launcher/src/org/nexustv/launcher/FocusModel.java /launcher/src/org/nexustv/launcher/TileLabelPolicy.java \
  /launcher/probe/HomeActivity.java
jar cf code.jar -C classes .
java -Xmx256m -cp /sdk/extracted/data/data/com.termux/files/usr/share/java/d8.jar \
  com.android.tools.r8.D8 --min-api 30 --lib /sdk/android.jar --output . code.jar
JAVA
cd "$out"
python3 - <<'PY'
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from pathlib import Path
import struct
with ZipFile('base.apk', 'a') as apk:
    apk.writestr(ZipInfo('classes.dex'), Path('classes.dex').read_bytes(), compress_type=ZIP_DEFLATED)
with ZipFile('base.apk') as apk:
    if apk.testzip() or not apk.read('classes.dex').startswith(b'dex\n'):
        raise SystemExit('Invalid APK or DEX')
    res = apk.getinfo('resources.arsc')
    offset = res.header_offset + 30 + sum(struct.unpack_from('<HH', Path('base.apk').read_bytes(), res.header_offset + 26))
    if res.compress_type or offset % 4:
        raise SystemExit('Unaligned resources')
PY
aapt2 dump badging base.apk > badging.txt
grep -F "package: name='org.nexustv.launcher'" badging.txt
grep -F "leanback-launchable-activity: name='org.nexustv.launcher.HomeActivity'" badging.txt
if grep -q '^uses-permission' badging.txt; then echo 'Unexpected permission' >&2; exit 1; fi
aapt2 dump xmltree base.apk --file AndroidManifest.xml > manifest-tree.txt
grep -F 'android.intent.action.MAIN' manifest-tree.txt
grep -F 'android.intent.category.LEANBACK_LAUNCHER' manifest-tree.txt
mv base.apk grid-unsigned.apk
sha256sum grid-unsigned.apk
