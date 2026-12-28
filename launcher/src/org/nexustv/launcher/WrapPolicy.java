package org.nexustv.launcher;

/**
 * What the D-pad does when focus reaches the beginning or end of a row or of the grid.
 *
 * <p>The policy is a constructor argument rather than an implicit rule so that the behaviour
 * seen on a TV is the behaviour a test asserts. There is no "in-between" mode: every direction
 * either wraps or clamps, and both are covered by the host tests.
 *
 * <ul>
 *   <li>{@link #CLAMP}: focus stops at the edge. Pressing Left on the first tile, Right on the
 *       last tile, Up on the first row or Down on the last row leaves focus unchanged.</li>
 *   <li>{@link #WRAP}: focus continues at the opposite edge. Horizontal wrap stays inside the
 *       current row; vertical wrap moves between the first and last row. Wrapping keeps focus
 *       on the grid at all times, so there is never a focused-but-invisible state.</li>
 * </ul>
 */
public enum WrapPolicy {
    CLAMP,
    WRAP
}
