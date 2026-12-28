package org.nexustv.launcher;

/**
 * Direction of a D-pad press in <em>physical</em> screen terms, not logical order.
 *
 * <p>The remote's Left and Right buttons always point the same physical way. Text runs the
 * other way in right-to-left locales, so {@link FocusModel} mirrors Left/Right against the
 * tile order when the layout is RTL. Keeping both concepts separate is what makes RTL testable
 * without a device: a test states the physical key and the direction flag and asserts the
 * resulting tile.
 */
public enum Direction {
    LEFT,
    RIGHT,
    UP,
    DOWN
}
