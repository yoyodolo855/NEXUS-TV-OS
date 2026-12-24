"""Offline checks for the Android tile selectors; no Android runtime required."""
from pathlib import Path
import re
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / 'probe/HomeActivity.java').read_text()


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


if __name__ == '__main__':
    unittest.main()
