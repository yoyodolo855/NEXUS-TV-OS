#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../launcher"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
javac -J-Xmx128m --release 17 -Xlint:all -Werror -d "$work" \
  src/org/nexustv/launcher/GridFocus.java src/org/nexustv/launcher/AppCatalog.java tests/GridFocusTest.java
java -Xmx32m -cp "$work" GridFocusTest
python3 tests/test_tile_focus.py
