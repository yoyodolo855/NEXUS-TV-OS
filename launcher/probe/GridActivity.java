package org.nexustv.gridprobe;

import android.app.Activity;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.widget.Button;
import android.widget.GridLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.nexustv.launcher.GridFocus;

/** Development-only D-pad exercise with a deliberately incomplete last row. */
public final class GridActivity extends Activity {
    private final GridFocus focus = new GridFocus();
    private final Button[] tiles = new Button[10];
    private int columns;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        columns = getResources().getConfiguration().screenWidthDp >= 600 ? 4 : 3;
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xff0b1321);
        int gap = Math.round(6 * getResources().getDisplayMetrics().density);
        root.setPadding(5 * gap, 3 * gap, 5 * gap, 3 * gap);
        TextView title = new TextView(this);
        title.setText("NEXUS   /   Remote test");
        title.setTextSize(24);
        root.addView(title);
        TextView status = new TextView(this);
        status.setText("Move with the arrows. Press OK to select a tile.");
        status.setTextSize(15);
        root.addView(status);
        GridLayout grid = new GridLayout(this);
        grid.setColumnCount(columns);
        root.addView(grid, new LinearLayout.LayoutParams(-1, 0, 1));
        for (int i = 0; i < tiles.length; i++) {
            Button tile = tiles[i] = new Button(this);
            String label = Integer.toString(i + 1);
            tile.setText(label);
            tile.setTextSize(21);
            GradientDrawable background = new GradientDrawable();
            background.setCornerRadius(2 * gap);
            tile.setBackground(background);
            paint(tile, background, false);
            final int index = i;
            tile.setOnFocusChangeListener((view, active) -> {
                paint(tile, background, active);
                if (active && index != focus.index()) focus.update(tiles.length, columns, index);
            });
            tile.setOnClickListener(view -> status.setText("Selected tile " + label));
            GridLayout.LayoutParams params = new GridLayout.LayoutParams(
                GridLayout.spec(i / columns, 1f), GridLayout.spec(i % columns, 1f));
            params.width = params.height = 0;
            params.setMargins(gap, gap, gap, gap);
            grid.addView(tile, params);
        }
        focus.update(tiles.length, columns, state == null ? 0 : state.getInt("tile"));
        setContentView(root);
        tiles[focus.index()].requestFocus();
    }

    private static void paint(Button tile, GradientDrawable background, boolean active) {
        background.setColor(active ? 0xff7cf0cf : 0xff22324b);
        tile.setTextColor(active ? 0xff0b1321 : 0xffffffff);
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        state.putInt("tile", focus.index());
        super.onSaveInstanceState(state);
    }

    @Override public boolean onKeyDown(int key, KeyEvent event) {
        GridFocus.Direction direction;
        switch (key) {
            case KeyEvent.KEYCODE_DPAD_LEFT: direction = GridFocus.Direction.LEFT; break;
            case KeyEvent.KEYCODE_DPAD_RIGHT: direction = GridFocus.Direction.RIGHT; break;
            case KeyEvent.KEYCODE_DPAD_UP: direction = GridFocus.Direction.UP; break;
            case KeyEvent.KEYCODE_DPAD_DOWN: direction = GridFocus.Direction.DOWN; break;
            default: return super.onKeyDown(key, event);
        }
        boolean rtl = tiles[0].getLayoutDirection() == View.LAYOUT_DIRECTION_RTL;
        tiles[focus.move(direction, rtl)].requestFocus();
        return true;
    }
}
