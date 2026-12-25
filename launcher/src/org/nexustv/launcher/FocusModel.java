package org.nexustv.launcher;

/**
 * Deterministic D-pad focus model for a row-major tile grid.
 *
 * <p>This class is pure Java: it imports nothing and references no Android type, so it is
 * compiled and exercised on a workstation with {@code javac} and {@code java} alone. The
 * Android activity owns the views; this model owns the decision of which tile is focused.
 *
 * <h2>Coordinate system</h2>
 * <p>Tiles are laid out in rows of {@code columns()} tiles, index {@code 0} first in reading
 * order (top-left for LTR, top-right for RTL). The model never stores an x/y pair; it derives
 * the row and column from the index so there is one source of truth. Row {@code r} holds
 * indices {@code [r * columns, min(count, (r + 1) * columns))} and the last row may be short.
 *
 * <h2>Direction</h2>
 * <p>{@link Direction} names the physical key. With {@code rtl == false}, {@code RIGHT} visits
 * the next index and {@code LEFT} the previous one. With {@code rtl == true} they are mirrored:
 * the tile visually to the right of another is the one with the <em>lower</em> index. Up and
 * Down are never mirrored.
 *
 * <h2>Focus memory</h2>
 * <p>Moving vertically attempts to keep the tile's column. If a row is short, that column may
 * not exist; the row then keeps the rightmost tile it has. The remembered column is always the
 * column of the tile focus ends a move on: a vertical move that lands on a shorter row shortens
 * it for the next vertical move, and a horizontal move sets it to the new tile's column. This
 * makes every move reversible where the grid allows it (DOWN then UP, or RIGHT then LEFT inside
 * a row) and never leaves a stored column that does not exist on screen. Restating the grid with
 * {@link #update} re-seats focus at the retained tile or, when that tile disappeared, at the
 * nearest surviving index; the remembered column is then re-derived from that position.
 *
 * <h2>Empty and degenerate grids</h2>
 * <p>With zero tiles there is nothing to focus: {@link #index()} is {@code -1} and
 * {@link #move(Direction)} returns {@code -1} for every key. A single tile, a {@code 10x1}
 * column or a {@code 1x10} row are valid grids and behave according to the wrap policy.
 *
 * <p>The instance is not thread-safe; a TV UI drives it from one thread, as an activity does.
 */
public final class FocusModel {

    private final WrapPolicy policy;
    private final boolean rtl;
    private int columns;
    private int count;
    private int index = -1;
    private int verticalColumn;

    /**
     * Creates an empty model.
     *
     * @param columns tile count per row, at least {@code 1}
     * @param wrap what happens at the grid edges
     * @param rtl {@code true} when Left/Right must be mirrored for a right-to-left layout
     * @throws IllegalArgumentException if {@code columns < 1}
     */
    public FocusModel(int columns, WrapPolicy wrap, boolean rtl) {
        if (columns < 1) throw new IllegalArgumentException("columns must be >= 1: " + columns);
        if (wrap == null) throw new IllegalArgumentException("wrap policy is required");
        this.columns = columns;
        this.policy = wrap;
        this.rtl = rtl;
        this.count = 0;
    }

    /** Number of tiles per row. */
    public int columns() {
        return columns;
    }

    /** Number of tiles in the grid. */
    public int count() {
        return count;
    }

    /** Wrap or clamp policy passed at construction. */
    public WrapPolicy policy() {
        return policy;
    }

    /** Whether Left and Right are mirrored for a right-to-left layout. */
    public boolean isRtl() {
        return rtl;
    }

    /** Focused tile index in reading order, or {@code -1} when the grid is empty. */
    public int index() {
        return index;
    }

    /** Row of {@link #index()}, or {@code -1} when nothing is focused. */
    public int row() {
        return index < 0 ? -1 : index / columns;
    }

    /** Column of {@link #index()} in reading order, or {@code -1} when nothing is focused. */
    public int column() {
        return index < 0 ? -1 : index % columns;
    }

    /**
     * Number of tiles in a row.
     *
     * @param row row index, {@code 0} to {@link #rowCount() rowCount() - 1}
     * @throws IndexOutOfBoundsException if the row does not exist
     */
    public int rowSize(int row) {
        if (row < 0 || row >= rowCount()) {
            throw new IndexOutOfBoundsException("row " + row + " of " + rowCount());
        }
        return Math.min(columns, count - row * columns);
    }

    /** Number of rows; a final short row counts as one. */
    public int rowCount() {
        return count == 0 ? 0 : (count + columns - 1) / columns;
    }

    /**
     * Replaces the grid contents and re-seats focus.
     *
     * <p>An app list refresh can remove or reorder tiles. The caller either passes the new
     * index of the previously focused app or {@code -1} when that app is gone; in the latter
     * case focus stays at its old index, moved inside the new bounds, because that is the tile
     * nearest to the user's attention.
     *
     * @param count new number of tiles, zero or more
     * @param columns new tile count per row, at least {@code 1}
     * @param retainedIndex new index of the previously focused tile, or {@code -1} if absent
     * @return the focused index after the update, or {@code -1} for an empty grid
     * @throws IllegalArgumentException if {@code count < 0}, {@code columns < 1}, or
     *     {@code retainedIndex} is not {@code -1} and not inside {@code [0, count)}
     */
    public int update(int count, int columns, int retainedIndex) {
        if (count < 0) throw new IllegalArgumentException("count must be >= 0: " + count);
        if (columns < 1) throw new IllegalArgumentException("columns must be >= 1: " + columns);
        if (retainedIndex < -1 || retainedIndex >= count) {
            throw new IllegalArgumentException(
                "retainedIndex " + retainedIndex + " outside [-1, " + count + ")");
        }
        this.count = count;
        this.columns = columns;
        if (count == 0) {
            index = -1;
            verticalColumn = 0;
        } else if (retainedIndex >= 0) {
            index = retainedIndex;
            verticalColumn = retainedIndex % columns;
        } else {
            index = Math.min(count - 1, Math.max(0, index));
            verticalColumn = index % columns;
        }
        return index;
    }

    /** Re-seats focus on the first tile, or clears it for an empty grid. */
    public int focusFirst() {
        if (count == 0) return update(0, columns, -1);
        return update(count, columns, 0);
    }

    /**
     * TalkBack label for an app tile, following {@link TileLabelPolicy}.
     *
     * <p>The activity passes each tile's resolved app label and activity name here, so the
     * announcement text cannot be empty even when the package manager returns no label.
     *
     * @param appLabel resolved application label, nullable or blank
     * @param activityName fully qualified activity class name, nullable
     * @return a non-empty label of at most {@link TileLabelPolicy#MAX_LENGTH} characters
     * @throws IllegalArgumentException if both inputs are null or blank
     */
    public static String labelFor(String appLabel, String activityName) {
        return TileLabelPolicy.forApp(appLabel, activityName);
    }

    /** TalkBack label for a tile slot that currently holds no app; never empty. */
    public static String placeholderLabel() {
        return TileLabelPolicy.PLACEHOLDER;
    }

    /**
     * Moves focus the way the named physical key would.
     *
     * <p>Left and Right are mirrored when {@code rtl}; Up and Down are not. A horizontal move
     * stays inside the current row: it advances one tile when there is a tile that way, and
     * otherwise clamps or wraps to the other end of the same row. It never lands on an index
     * past the end of a short final row. The remembered column is updated to the column of the
     * tile focus ends on, as described in the class documentation.
     *
     * @param direction physical D-pad direction
     * @return the focused index after the move, or {@code -1} for an empty grid
     * @throws IllegalArgumentException if {@code direction} is {@code null}
     */
    public int move(Direction direction) {
        if (direction == null) throw new IllegalArgumentException("direction is required");
        if (index < 0) return -1;
        switch (direction) {
            case LEFT:
                return moveHorizontal(rtl ? 1 : -1);
            case RIGHT:
                return moveHorizontal(rtl ? -1 : 1);
            case UP:
                return moveVertical(-1);
            case DOWN:
                return moveVertical(1);
            default:
                throw new AssertionError("unhandled direction " + direction);
        }
    }

    private int moveHorizontal(int step) {
        int rowStart = index / columns * columns;
        int target = index + step;
        int rowLength = Math.min(columns, count - rowStart);
        if (target - rowStart >= 0 && target - rowStart < rowLength) {
            index = target;
        } else if (policy == WrapPolicy.WRAP) {
            index = step > 0 ? rowStart : rowStart + rowLength - 1;
        }
        verticalColumn = index % columns;
        return index;
    }

    private int moveVertical(int rowStep) {
        int rows = rowCount();
        int row = index / columns;
        int target = row + rowStep;
        if (target < 0 || target >= rows) {
            if (policy != WrapPolicy.WRAP || rows == 1) return index;
            target = rowStep < 0 ? rows - 1 : 0;
        }
        int rowStart = target * columns;
        int targetLength = Math.min(columns, count - rowStart);
        index = rowStart + Math.min(verticalColumn, targetLength - 1);
        verticalColumn = index % columns;
        return index;
    }
}
