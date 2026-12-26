"""Offline checks for the Android tile selectors; no Android runtime required."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'probe/HomeActivity.java').read_text()
FOCUS = (ROOT / 'src/org/nexustv/launcher/FocusModel.java').read_text()
LABELS = (ROOT / 'src/org/nexustv/launcher/TileLabelPolicy.java').read_text()


def luminance(rgb):
    channels = [(rgb >> shift & 255) / 255 for shift in (16, 8, 0)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
              for v in channels]
    return sum(c * w for c, w in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(a, b):
    lo, hi = sorted((luminance(a), luminance(b)))
    return (hi + 0.05) / (lo + 0.05)


class TileFocusTest(unittest.TestCase):
    def test_selectors(self):
        # Focus must win over the wildcard even when a reused tile keeps focus.
        compact = ''.join(SOURCE.split())
        self.assertIn('newint[][]{{android.R.attr.state_focused},{}}', compact)
        self.assertIn('newColorStateList(TILE_STATES,newint[]{FOCUSED_TEXT,TILE_TEXT})', compact)
        self.assertIn('states.addState(TILE_STATES[0],background(FOCUSED_FILL));'
                      'states.addState(TILE_STATES[1],background(TILE_FILL));', compact)
        self.assertIn('tile.setBackground(states)', compact)
        self.assertIn('tile.setTextColor(TILE_COLORS)', compact)
        self.assertEqual(1, SOURCE.count('tile.setTextColor('))
        self.assertEqual(1, SOURCE.count('tile.setBackground('))
        self.assertNotIn('tile.setOnFocusChangeListener', SOURCE)

    def test_contrast(self):
        colors = {name: int(value, 16) for name, value in re.findall(
            r'\b(\w+)\s*=\s*0xff([0-9a-fA-F]{6});', SOURCE)}
        for state in ('FOCUSED', 'TILE'):
            self.assertGreaterEqual(contrast(colors[state + '_TEXT'], colors[state + '_FILL']), 4.5)
        self.assertGreaterEqual(contrast(colors['FOCUSED_FILL'], colors['TILE_FILL']), 3)

    def test_focus_model_is_android_free(self):
        # The model must stay compilable and testable on a plain JDK.
        for path in sorted((ROOT / 'src/org/nexustv/launcher').glob('*.java')):
            if path.name == 'AppCatalog.java':
                continue
            self.assertNotRegex(path.read_text(), r'^\s*import\s+android\.',
                                f'{path.name} must not import Android')

    def test_focus_contract_is_documented(self):
        for phrase in ('WrapPolicy', 'rtl', 'placeholder'):
            self.assertIn(phrase.lower(), (FOCUS + LABELS).lower())
        self.assertIn('enum WrapPolicy', (ROOT / 'src/org/nexustv/launcher/WrapPolicy.java').read_text())
        self.assertIn('CLAMP', (ROOT / 'src/org/nexustv/launcher/WrapPolicy.java').read_text())
        self.assertIn('WRAP', (ROOT / 'src/org/nexustv/launcher/WrapPolicy.java').read_text())

    def test_activity_wires_focus_and_labels(self):
        compact = ''.join(SOURCE.split())
        # D-pad keys reach the model and the layout direction reaches every move.
        self.assertIn('focus.move(direction,rtl)', compact)
        self.assertIn('getLayoutDirection()==View.LAYOUT_DIRECTION_RTL', compact)
        # TalkBack gets the policy label, never a raw nullable label.
        self.assertIn('tile.setContentDescription(FocusModel.labelFor(', compact)
        self.assertNotIn('tile.setContentDescription(appLabel)', compact)
        # Focus is restored by stable identity, not by index.
        self.assertIn('catalog.retainedIndex(ordered,previousPackage,previousActivity)', compact)


if __name__ == '__main__':
    unittest.main()
