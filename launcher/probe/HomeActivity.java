package org.nexustv.launcher;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.ResolveInfo;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.os.Bundle;
import android.view.View;
import android.view.KeyEvent;
import android.widget.Button;
import android.widget.GridLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** Minimal permission-free Android TV home. Android supplies the installed app inventory. */
public final class HomeActivity extends Activity {
    private static final String STATE_PACKAGE = "focused_package";
    private static final String STATE_ACTIVITY = "focused_activity";
    private static final int COLUMNS = 4;
    private static final int FOCUSED_TEXT = 0xff0b1321;
    private static final int FOCUSED_FILL = 0xff7cf0cf;
    private static final int TILE_TEXT = 0xffffffff;
    private static final int TILE_FILL = 0xff22324b;
    private static final int[][] TILE_STATES = new int[][] {{android.R.attr.state_focused}, {}};
    private static final ColorStateList TILE_COLORS = new ColorStateList(TILE_STATES,
        new int[] {FOCUSED_TEXT, TILE_TEXT});
    private final GridFocus focus = new GridFocus();
    private final AppCatalog catalog = new AppCatalog();
    private final List<ResolveInfo> apps = new ArrayList<>();
    private final List<Button> tiles = new ArrayList<>();
    private TextView status;
    private GridLayout grid;
    private String pendingPackage;
    private String pendingActivity;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        pendingPackage = state == null ? null : state.getString(STATE_PACKAGE);
        pendingActivity = state == null ? null : state.getString(STATE_ACTIVITY);
        setContentView(buildScreen());
    }

    @Override protected void onResume() {
        super.onResume();
        if (pendingPackage == null && focus.index() >= 0 && focus.index() < apps.size()) {
            pendingPackage = apps.get(focus.index()).activityInfo.packageName;
            pendingActivity = apps.get(focus.index()).activityInfo.name;
        }
        loadApps(pendingPackage, pendingActivity);
        pendingPackage = null;
        pendingActivity = null;
    }

    private View buildScreen() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(11, 19, 33));
        int gap = Math.round(12 * getResources().getDisplayMetrics().density);
        root.setPadding(gap * 3, gap * 2, gap * 3, gap * 2);

        TextView title = new TextView(this);
        title.setText("NEXUS");
        title.setTextColor(Color.WHITE);
        title.setTextSize(28);
        root.addView(title, new LinearLayout.LayoutParams(-1, -2));
        status = new TextView(this);
        status.setText("Installed TV apps");
        status.setTextColor(0xffc4d0df);
        status.setTextSize(16);
        root.addView(status, new LinearLayout.LayoutParams(-1, -2));

        ScrollView scroll = new ScrollView(this);
        grid = new GridLayout(this);
        grid.setColumnCount(COLUMNS);
        grid.setUseDefaultMargins(false);
        scroll.addView(grid, new ScrollView.LayoutParams(-1, -2));
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        return root;
    }

    private void loadApps(String previousPackage, String previousActivity) {
        Intent query = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER);
        List<ResolveInfo> found;
        if (android.os.Build.VERSION.SDK_INT >= 33) {
            found = getPackageManager().queryIntentActivities(query,
                android.content.pm.PackageManager.ResolveInfoFlags.of(0));
        } else {
            found = getPackageManager().queryIntentActivities(query, 0);
        }
        List<AppCatalog.App> source = new ArrayList<>();
        for (ResolveInfo app : found) {
            source.add(new AppCatalog.App(app.activityInfo.packageName, app.activityInfo.name,
                label(app).toString()));
        }
        List<AppCatalog.App> ordered = catalog.order(source);
        found.sort(Comparator.comparing((ResolveInfo app) -> label(app).toString(),
            String.CASE_INSENSITIVE_ORDER).thenComparing(app -> app.activityInfo.packageName)
            .thenComparing(app -> app.activityInfo.name));
        apps.clear();
        apps.addAll(found);
        int gap = Math.round(4 * getResources().getDisplayMetrics().density);
        while (tiles.size() < apps.size()) {
            int index = tiles.size();
            Button tile = new Button(this);
            tile.setId(View.generateViewId());
            // Keep styling tied to actual focus, including across a refresh with no focus event.
            StateListDrawable states = new StateListDrawable();
            states.addState(TILE_STATES[0], background(FOCUSED_FILL));
            states.addState(TILE_STATES[1], background(TILE_FILL));
            tile.setBackground(states);
            tile.setTextColor(TILE_COLORS);
            GridLayout.LayoutParams params = new GridLayout.LayoutParams(
                GridLayout.spec(index / COLUMNS, 1f), GridLayout.spec(index % COLUMNS, 1f));
            params.width = 0;
            params.height = Math.round(112 * getResources().getDisplayMetrics().density);
            params.setMargins(gap, gap, gap, gap);
            grid.addView(tile, params);
            tiles.add(tile);
        }
        for (int i = 0; i < apps.size(); i++) {
            ResolveInfo app = apps.get(i);
            Button tile = tiles.get(i);
            CharSequence appLabel = label(app);
            tile.setText(appLabel);
            // TalkBack announcement: policy guarantees non-empty, bounded, whitespace-collapsed.
            tile.setContentDescription(FocusModel.labelFor(appLabel.toString(),
                app.activityInfo.name));
            android.graphics.drawable.Drawable icon = app.loadIcon(getPackageManager());
            int iconSize = Math.round(40 * getResources().getDisplayMetrics().density);
            icon.setBounds(0, 0, iconSize, iconSize);
            tile.setCompoundDrawables(null, icon, null, null);
            tile.setCompoundDrawablePadding(10);
            tile.setTextSize(16);
            tile.setFocusable(true);
            tile.setClickable(true);
            tile.setVisibility(View.VISIBLE);
            tile.setOnClickListener(view -> launch(app));
        }
        for (int i = apps.size(); i < tiles.size(); i++) grid.removeView(tiles.get(i));
        while (tiles.size() > apps.size()) tiles.remove(tiles.size() - 1);
        int retained = previousPackage == null ? -1
            : catalog.retainedIndex(ordered, previousPackage, previousActivity);
        int selected = focus.update(apps.size(), COLUMNS, retained);
        if (selected < 0) {
            status.setText("No installed apps expose a TV launcher activity");
        } else {
            status.setText(apps.size() + " installed TV apps · arrows to move · OK to open");
            tiles.get(selected).requestFocus();
        }
    }

    private CharSequence label(ResolveInfo app) {
        CharSequence text = app.loadLabel(getPackageManager());
        return text == null || text.length() == 0 ? app.activityInfo.packageName : text;
    }

    private static GradientDrawable background(int fill) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(fill);
        drawable.setCornerRadius(18);
        return drawable;
    }

    private void launch(ResolveInfo app) {
        try {
            pendingPackage = app.activityInfo.packageName;
            pendingActivity = app.activityInfo.name;
            Intent intent = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER)
                .setClassName(app.activityInfo.packageName, app.activityInfo.name);
            startActivity(intent);
        } catch (RuntimeException error) {
            status.setText("Could not open " + label(app));
        }
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        if (focus.index() >= 0 && focus.index() < apps.size()) {
            state.putString(STATE_PACKAGE, apps.get(focus.index()).activityInfo.packageName);
            state.putString(STATE_ACTIVITY, apps.get(focus.index()).activityInfo.name);
        }
        super.onSaveInstanceState(state);
    }

    @Override public boolean onKeyDown(int key, KeyEvent event) {
        Direction direction;
        switch (key) {
            case KeyEvent.KEYCODE_DPAD_LEFT: direction = Direction.LEFT; break;
            case KeyEvent.KEYCODE_DPAD_RIGHT: direction = Direction.RIGHT; break;
            case KeyEvent.KEYCODE_DPAD_UP: direction = Direction.UP; break;
            case KeyEvent.KEYCODE_DPAD_DOWN: direction = Direction.DOWN; break;
            default: return super.onKeyDown(key, event);
        }
        if (focus.index() >= 0) {
            // Layout direction comes from the device locale; Left and Right are mirrored for RTL.
            boolean rtl = grid.getLayoutDirection() == View.LAYOUT_DIRECTION_RTL;
            tiles.get(focus.move(direction, rtl)).requestFocus();
        }
        return true;
    }
}
