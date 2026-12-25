# launcher

The launcher is an offline-validated Android TV front end: a pure-Java focus and catalog
core, a plain-Java test runner, and a minimal Leanback activity that renders the core with
system widgets. The core uses stable app identities, restores focus after an app list
refresh, and handles empty lists, single-tile lists and incomplete rows. System launcher
integration, accessibility behaviour with TalkBack on a device, remote key delivery and frame
timing still require device tests.

From the repository root with the workstation's Ubuntu JDK:

```sh
proot-distro login ubuntu --bind "$PWD:/nexus" -- bash /nexus/tests/build/test_launcher_core.sh
```

On a Linux host with JDK 17 or 21 and Python 3, run `bash tests/build/test_launcher_core.sh`.
Expect `RESULT PASS`, a `checks:` total, and Python `OK`. The script compiles every source
with `--release 17 -Xlint:all -Werror`, so a compiler warning stops the run, and it exits
non-zero when any check fails. Temporary classes are removed on exit. No Android SDK, network
or TV connection is needed.

## Focus model

`org.nexustv.launcher.FocusModel` owns the decision of which tile is focused. It imports
nothing, references no Android type, and is compiled with `javac` alone, so its behaviour is
proven on the host rather than inferred from a device session.

Indexing is row-major: tile `0` is first in reading order, row `r` holds
`[r * columns, min(count, (r + 1) * columns))`, and the last row may be short. Row and column
are derived from the index, so there is one source of truth.

`Direction` names the physical D-pad key. With `rtl == false`, `RIGHT` visits the next index
and `LEFT` the previous one; with `rtl == true` they are mirrored, because the tile visually to
the right of another has the lower index in a right-to-left layout. `UP` and `DOWN` are never
mirrored. The activity derives the flag from `View.getLayoutDirection()`, so an Arabic,
Hebrew or Persian device gets mirrored horizontal navigation without a locale check in the
launcher.

`WrapPolicy` is explicit at construction:

| Policy | `LEFT`/`RIGHT` at a row edge | `UP`/`DOWN` at a grid edge |
| --- | --- | --- |
| `CLAMP` | focus stays on the edge tile | focus stays on the edge row |
| `WRAP` | focus continues at the other end of the same row | focus continues on the first or last row |

Horizontal wrap never leaves the row. Vertical wrap keeps focus inside the grid, so there is
no focused-but-invisible state. The Android activity uses `CLAMP`.

Focus memory: the remembered column is the column of the tile focus ends a move on. A vertical
move targets that column; on a short row it targets the rightmost tile the row has. A
horizontal move re-seats the remembered column to the new tile. `update(count, columns,
retainedIndex)` restates the grid after a refresh, re-seats focus on the retained tile when it
still exists, otherwise at the nearest surviving index, and re-derives the remembered column.
`focusFirst()` returns to tile `0`. An empty grid has index `-1` and every move returns `-1`.

`GridFocus` is a thin compatibility holder that preserves the activity's original call sites
(`update(size, width, retained)` and `move(direction, rtl)`) and forwards to `FocusModel` with
`CLAMP`. New code should use `FocusModel` directly.

## Accessibility contract

`TileLabelPolicy` defines what TalkBack announces for a tile, and `FocusModel.labelFor` exposes
it to the activity, which sets it as the tile's `contentDescription`:

1. The resolved app label, trimmed, if it has any non-whitespace character.
2. Otherwise the fully qualified activity class name, for example `com.example.news.MainButton`.
3. For a slot with no app at all, `Empty tile` (`TileLabelPolicy.PLACEHOLDER`).

Control characters and whitespace runs collapse to one space, and the result is capped at 120
characters, cut on a code-point boundary so an emoji or an Arabic letter is never split. The
result is never empty. The host runner checks this invariant as a property for every tile in
empty, single-tile, `10x4`, `10x1`, `1x10`, `11x4` and `64x7` grids against typical, blank,
null, whitespace-only, control-character, non-breaking-space, Arabic, Hebrew, 400-character and
surrogate-pair labels.

Each tile is a focusable, clickable `Button` with a visible label, so the content description
supplements rather than replaces the visible text. Focus styling is expressed through a
`StateListDrawable` and a `ColorStateList` keyed on `state_focused`, so a reused tile keeps its
highlight across a refresh with no focus-change callback. Label and fill contrast is checked
offline at 4.5:1 for labels and 3:1 between fills.

## Tests

`launcher/tests/FocusModelTest.java` is a plain-Java runner; no JUnit is available or needed.
It prints one line per suite, a total, and `RESULT PASS` or `RESULT FAIL`, and exits `1` when
any check fails. The suites cover:

- All four directions at every edge and corner of a `10`-tile, `4`-column grid with a short
  final row, for `CLAMP` and for `WRAP`.
- Exhaustive horizontal clamp and wrap over sizes `1..columns*4` for `columns 1..6`.
- RTL mirroring of `LEFT` and `RIGHT` at every position, with `UP` and `DOWN` proven identical
  to LTR, plus a scripted RTL session.
- Focus memory and column restore, including short rows and wrap between rows.
- Grid refresh: retained index, removed app, shrink, empty list, column change and
  `focusFirst()`.
- Empty catalog, single tile, a `10x1` column and a `1x10` row, in LTR and RTL.
- Invalid arguments raise `IllegalArgumentException` or `IndexOutOfBoundsException`.
- The accessibility label invariant and the label policy.
- An independent reference oracle driven by seeded key sequences, which checks the model
  against a second implementation written from this document.
- The `GridFocus` compatibility holder and `AppCatalog` ordering and retention.

`launcher/tests/test_tile_focus.py` additionally checks the source: selector and color-state
wiring, sRGB contrast, that the core has no `android` import, that the activity routes D-pad
keys and layout direction into the model, sets the policy label as the content description and
restores focus by stable identity.

Current host result: `checks: 208313, suites: 15, failures: 0`, `RESULT PASS`, Python
`Ran 5 tests ... OK`.

### Running the runner directly in CI

```sh
javac --release 17 -Xlint:all -Werror -d out/focus \
  launcher/src/org/nexustv/launcher/Direction.java \
  launcher/src/org/nexustv/launcher/WrapPolicy.java \
  launcher/src/org/nexustv/launcher/FocusModel.java \
  launcher/src/org/nexustv/launcher/TileLabelPolicy.java \
  launcher/src/org/nexustv/launcher/GridFocus.java \
  launcher/src/org/nexustv/launcher/AppCatalog.java \
  launcher/tests/FocusModelTest.java
java -cp out/focus FocusModelTest
```

`launcher/tests/GridFocusTest.java` is retired and delegates to `FocusModelTest` so older
scripts that named it still run the full suite.

## Proven on the host, and still untested on a device

Proven without a device:

- Focus selection for every direction, edge, corner, wrap policy, RTL flag, degenerate grid
  and refresh sequence, checked against a reference implementation.
- The accessibility label contract holds for every tile shape and hostile label input.
- The activity sources compile with `--release 17 -Xlint:all -Werror` against `android.jar`
  only, with no AndroidX and no third-party dependency.

Not covered without a device:

- That Android delivers D-pad keys to the focused button as expected, and that
  `requestFocus()` moves the visible highlight and the scroll position on a real display.
- The value of `getLayoutDirection()` under an Arabic, Hebrew or Persian locale.
- TalkBack announcements, focus traversal order for accessibility services, and
  switch-access behaviour.
- Frame timing, input latency and behaviour under a slow renderer.
- Whether the launcher behaves correctly as an Android TV home activity, which it does not
  yet claim to be.

## Offline launcher APK (local build)

`org.nexustv.launcher` is a minimal Android TV activity. It queries installed activities
declaring `LEANBACK_LAUNCHER`, sorts them by visible label, displays them in a D-pad grid and
starts the selected activity. It declares no permissions, uses no Google libraries and bundles
no other apps. It only has the leanback launch category; it is not an Android HOME handler yet
and must not be installed as a system default. Its API 34 target matches the planned Android 14
integration stage. Minimum Android 14.

Use AAPT2 16.0.0.4-4, Ubuntu JDK 21, Python 3 and these local inputs outside Git:

- `$HOME/.cache/nexus-android/android.jar`: [AOSP API 34 public stubs](https://android.googlesource.com/platform/prebuilts/sdk/+/refs/tags/android-14.0.0_r67/34/public/android.jar), Git blob `63081055d9f6d17cd72cdda0be733bb190c68b14`.
- In the same cache directory use `apt-get download d8=37.0.0` from the configured Termux
  repository, then `dpkg-deb -x d8_37.0.0_all.deb extracted`. The script checks both JAR hashes
  before compilation.

Run `bash scripts/build/build-launcher-grid.sh out/grid-new` from the repository root with a
fresh output path. Expect a Leanback activity and SHA-256 for `grid-unsigned.apk`. Stop on
failure. This command does not sign or install anything.

2026-12-24: earlier ten-tile focus probe builds compared identical
(`2e6d49d661b6f8e70b7ee9327b910a812d39aca2f823c46dc68bd322e6476e29`). A separate
disposable-key copy passed `apksigner verify` using APK signature scheme v3. The dynamic-app
build passed strict JDK 17 compilation and manifest inspection, SHA-256
`19cde2abb5cfd8afddef0a7b6b990cdd1e9bbf4c80b712d52942037cf3a5cd33`. It remains unsigned and
has no emulator or device runtime test. It is not release-ready.
