package org.nexustv.launcher;

/**
 * Backwards-compatible holder around {@link FocusModel}, used by the Android activity.
 *
 * <p>Historically this class owned the focus arithmetic. That logic now lives in
 * {@link FocusModel}, which is pure Java and unit-tested on a workstation. This class keeps
 * the activity's call sites ({@code update(size, width, retained)} and
 * {@code move(direction, rtl)}) compiling and forwards them using the
 * {@link WrapPolicy#CLAMP} policy, which is the behaviour the activity shipped with.
 *
 * <p>The activity passes the layout direction with every move, while {@link FocusModel} fixes
 * it at construction. The adapter therefore keeps two models, one per direction, and copies
 * the focused index into the other before each move. New code should construct
 * {@link FocusModel} directly and choose the direction once, which removes that bookkeeping.
 */
public final class GridFocus {
    private FocusModel ltr = new FocusModel(1, WrapPolicy.CLAMP, false);
    private FocusModel rtl = new FocusModel(1, WrapPolicy.CLAMP, true);
    private int lastColumns = 1;
    private boolean lastRtl;

    /** Focused tile index, or {@code -1} for an empty grid. */
    public int index() {
        return lastRtl ? rtl.index() : ltr.index();
    }

    /** Pass the relocated index of the previously focused app, or -1 if removed. */
    public int update(int size, int width, int retainedIndex) {
        if (width >= 1) lastColumns = width;
        int result = ltr.update(size, lastColumns, retainedIndex);
        rtl.update(size, lastColumns, result);
        return result;
    }

    /** Edges hold focus. Moving back from a short row restores the preferred column. */
    public int move(Direction direction, boolean rtlLayout) {
        if (direction == null) throw new IllegalArgumentException("direction is required");
        FocusModel source = rtlLayout ? rtl : ltr;
        FocusModel other = rtlLayout ? ltr : rtl;
        if (source.index() >= 0) other.update(source.count(), source.columns(), source.index());
        lastRtl = rtlLayout;
        return source.move(direction);
    }

    /** Column count used by the last update. */
    public int columns() {
        return lastColumns;
    }

    /** Whether the last move was told to mirror Left and Right. */
    public boolean lastRtl() {
        return lastRtl;
    }
}
