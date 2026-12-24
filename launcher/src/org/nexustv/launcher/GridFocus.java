package org.nexustv.launcher;

/** D-pad focus for a row-major app grid. Indices follow reading order. */
public final class GridFocus {
    public enum Direction { LEFT, RIGHT, UP, DOWN }

    private int index = -1;
    private int preferredColumn;
    private int count;
    private int columns;

    public int index() { return index; }

    /** Pass the relocated index of the previously focused app, or -1 if removed. */
    public int update(int size, int width, int retainedIndex) {
        if (size < 0 || width < 1 || retainedIndex < -1 || retainedIndex >= size) {
            throw new IllegalArgumentException("Invalid grid or retained index");
        }
        count = size;
        columns = width;
        index = retainedIndex >= 0 ? retainedIndex : Math.min(size - 1, Math.max(0, index));
        preferredColumn = index < 0 ? 0 : index % columns;
        return index;
    }

    /** Edges hold focus. Moving back from a short row restores the preferred column. */
    public int move(Direction direction, boolean rtl) {
        if (index < 0) return -1;
        int column = index % columns;
        int start = index - column;
        if (direction == Direction.LEFT || direction == Direction.RIGHT) {
            int step = (direction == Direction.RIGHT) != rtl ? 1 : -1;
            if (column + step >= 0 && column + step < columns && index + step < count) {
                index += step;
                preferredColumn = column + step;
            }
        } else {
            long row = (long) start + (direction == Direction.UP ? -columns : columns);
            if (row >= 0 && row < count) index = (int) Math.min(count - 1, row + preferredColumn);
        }
        return index;
    }
}
