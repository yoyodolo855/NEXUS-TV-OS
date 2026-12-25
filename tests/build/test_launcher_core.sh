#!/usr/bin/env bash
# Host-only checks for the launcher focus model and tile selectors.
# Needs a JDK 17+ (javac and java on PATH) and Python 3. No Android SDK, device or network.
set -euo pipefail
cd "$(dirname "$0")/../../launcher"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
javac -J-Xmx128m --release 17 -Xlint:all -Werror -d "$work" \
  src/org/nexustv/launcher/Direction.java \
  src/org/nexustv/launcher/WrapPolicy.java \
  src/org/nexustv/launcher/FocusModel.java \
  src/org/nexustv/launcher/TileLabelPolicy.java \
  src/org/nexustv/launcher/GridFocus.java \
  src/org/nexustv/launcher/AppCatalog.java \
  tests/FocusModelTest.java tests/GridFocusTest.java
java -Xmx64m -cp "$work" FocusModelTest
python3 tests/test_tile_focus.py
