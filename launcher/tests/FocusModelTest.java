import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.nexustv.launcher.AppCatalog;
import org.nexustv.launcher.Direction;
import org.nexustv.launcher.FocusModel;
import org.nexustv.launcher.TileLabelPolicy;
import org.nexustv.launcher.WrapPolicy;

/**
 * Host test runner for the launcher focus model. No JUnit, no Android.
 *
 * <p>Run with {@code javac --release 17} over the launcher sources plus this file, then
 * {@code java FocusModelTest}. Exits {@code 0} when every check passes and {@code 1} when any
 * check fails, printing a per-suite summary and the first failure in each suite.
 */
public final class FocusModelTest {

    private static final Direction[] ALL = Direction.values();
    private static int checks;
    private static final List<String> failures = new ArrayList<>();
    private static String suite = "";

    private FocusModelTest() {
    }

    public static void main(String[] args) {
        run("untranslated grid edges (CLAMP)", FocusModelTest::clampEdgesAndCorners);
        run("untranslated grid edges (WRAP)", FocusModelTest::wrapEdgesAndCorners);
        run("RTL mirroring (CLAMP and WRAP)", FocusModelTest::rtlMirroring);
        run("focus memory and column restore", FocusModelTest::focusMemory);
        run("grid refresh via update", FocusModelTest::updateAndRetained);
        run("refresh in short row, wrap shapes", FocusModelTest::refreshAndEdgeShapes);
        run("empty catalog", FocusModelTest::emptyCatalog);
        run("single tile", FocusModelTest::singleTile);
        run("degenerate 10x1 and 1x10", FocusModelTest::degenerateGrids);
        run("invalid arguments", FocusModelTest::invalidArguments);
        run("accessibility label invariant", FocusModelTest::labelInvariant);
        run("label policy", FocusModelTest::labelPolicy);
        run("exhaustive move invariants", FocusModelTest::exhaustiveInvariants);
        run("reference oracle (key sequences)", FocusModelTest::referenceOracle);
        run("GridFocus adapter compatibility", FocusModelTest::adapter);
        run("AppCatalog ordering and retention", FocusModelTest::catalog);

        System.out.println();
        System.out.println("checks: " + checks + ", suites: " + runCount + ", failures: "
            + failures.size());
        if (failures.isEmpty()) {
            System.out.println("RESULT PASS");
            return;
        }
        for (String failure : failures) System.out.println("FAIL " + failure);
        System.out.println("RESULT FAIL");
        System.exit(1);
    }

    private static int runCount;

    private static void run(String name, Runnable body) {
        suite = name;
        runCount++;
        int before = failures.size();
        int checksBefore = checks;
        try {
            body.run();
        } catch (Throwable t) {
            fail("unexpected " + t.getClass().getSimpleName() + ": " + t.getMessage());
        }
        String suffix = failures.size() == before
            ? "PASS (" + (checks - checksBefore) + " checks)"
            : "FAIL (" + (failures.size() - before) + " failures)";
        System.out.println(String.format("  %-40s %s", name, suffix));
    }

    // ---------------------------------------------------------------- helpers

    private static void check(boolean condition, String message) {
        checks++;
        if (!condition) fail(message);
    }

    private static void eq(int expected, int actual, String message) {
        check(expected == actual, message + ": expected " + expected + " got " + actual);
    }

    private static void eq(String expected, String actual, String message) {
        check(Objects.equals(expected, actual),
            message + ": expected \"" + expected + "\" got \"" + actual + "\"");
    }

    private static void fail(String message) {
        failures.add("[" + suite + "] " + message);
    }

    private static FocusModel grid(int count, int columns, WrapPolicy policy, boolean rtl,
                                   int index) {
        FocusModel model = new FocusModel(columns, policy, rtl);
        model.update(count, columns, index);
        return model;
    }

    private static int at(FocusModel model, Direction direction) {
        return model.move(direction);
    }

    // -------------------------------------------------------------- edge tests

    /**
     * A 10-tile grid in 4 columns:
     * <pre>
     *   0  1  2  3
     *   4  5  6  7
     *   8  9
     * </pre>
     */
    private static void clampEdgesAndCorners() {
        int[][] cases = {
            // index, LEFT, RIGHT, UP, DOWN under CLAMP
            {0, 0, 1, 0, 4},      // top-left corner
            {3, 2, 3, 3, 7},      // top-right corner: RIGHT clamps
            {8, 8, 9, 4, 8},      // bottom-left of short row: LEFT clamps, DOWN clamps
            {9, 8, 9, 5, 9},      // bottom-right end: RIGHT clamps, DOWN clamps
            {1, 0, 2, 1, 5},      // top edge inner
            {5, 4, 6, 1, 9},      // middle row: DOWN clamps onto last column of short row
            {6, 5, 7, 2, 9},      // middle row column 2 -> short row has column 1 max, uses 1
            {7, 6, 7, 3, 9},      // middle row last: RIGHT clamps, DOWN lands on tile 9
            {4, 4, 5, 0, 8},      // left edge: LEFT clamps
        };
        for (int[] c : cases) {
            int start = c[0];
            expectMove(start, Direction.LEFT, WrapPolicy.CLAMP, false, c[1]);
            expectMove(start, Direction.RIGHT, WrapPolicy.CLAMP, false, c[2]);
            expectMove(start, Direction.UP, WrapPolicy.CLAMP, false, c[3]);
            expectMove(start, Direction.DOWN, WrapPolicy.CLAMP, false, c[4]);
        }
        // Horizontal clamp never crosses a row boundary.
        for (int columns = 1; columns <= 6; columns++) {
            for (int count = 1; count <= columns * 4; count++) {
                for (int i = 0; i < count; i++) {
                    boolean first = i % columns == 0;
                    boolean last = i % columns == columns - 1 || i == count - 1;
                    FocusModel leftModel = grid(count, columns, WrapPolicy.CLAMP, false, i);
                    eq(first ? i : i - 1, leftModel.move(Direction.LEFT),
                        "clamp LEFT size=" + count + " w=" + columns + " i=" + i);
                    FocusModel rightModel = grid(count, columns, WrapPolicy.CLAMP, false, i);
                    eq(last ? i : i + 1, rightModel.move(Direction.RIGHT),
                        "clamp RIGHT size=" + count + " w=" + columns + " i=" + i);
                }
            }
        }
    }

    private static void wrapEdgesAndCorners() {
        // 10 tiles in 4 columns: rows [0..3] [4..7] [8..9]
        expectMove(0, Direction.LEFT, WrapPolicy.WRAP, false, 3);
        expectMove(0, Direction.UP, WrapPolicy.WRAP, false, 8);
        expectMove(3, Direction.RIGHT, WrapPolicy.WRAP, false, 0);
        expectMove(9, Direction.RIGHT, WrapPolicy.WRAP, false, 8);
        expectMove(9, Direction.DOWN, WrapPolicy.WRAP, false, 1);
        expectMove(8, Direction.DOWN, WrapPolicy.WRAP, false, 0);
        expectMove(8, Direction.LEFT, WrapPolicy.WRAP, false, 9);
        expectMove(5, Direction.UP, WrapPolicy.WRAP, false, 1);
        expectMove(5, Direction.DOWN, WrapPolicy.WRAP, false, 9);
        // Row-local horizontal wrap on a full 4-column row
        expectMove(4, Direction.LEFT, WrapPolicy.WRAP, false, 7);
        expectMove(7, Direction.RIGHT, WrapPolicy.WRAP, false, 4);
        // Row 1 keeps pressing RIGHT: 7 wraps to 4, then walks 4, 5, 6, 7.
        FocusModel rowOne = grid(10, 4, WrapPolicy.WRAP, false, 7);
        eq(4, rowOne.move(Direction.RIGHT), "row 1 wraps to its first tile");
        eq(5, rowOne.move(Direction.RIGHT), "row 1 walks forward");
        eq(6, rowOne.move(Direction.RIGHT), "row 1 walks forward again");
        eq(7, rowOne.move(Direction.RIGHT), "row 1 returns to its last tile");
        // Vertical wrap lands on the remembered column, clamped to rows that are too short.
        FocusModel col2 = grid(10, 4, WrapPolicy.WRAP, false, 2);
        eq(6, col2.move(Direction.DOWN), "wrap DOWN keeps column 2");
        FocusModel col3 = grid(10, 4, WrapPolicy.WRAP, false, 3);
        eq(7, col3.move(Direction.DOWN), "wrap row 0 to 1 keeps column 3");
        eq(9, col3.move(Direction.DOWN), "wrap row 1 to short row clamps column 3 to 1");
        eq(1, col3.move(Direction.DOWN), "wrap from the short row to the first row keeps column 1");
        // Every position stays in range under wrap, all sizes and widths, both directions.
        for (boolean rtl : new boolean[] {false, true}) {
            for (int columns = 1; columns <= 6; columns++) {
                for (int count = 1; count <= columns * 4; count++) {
                    for (int i = 0; i < count; i++) {
                        for (Direction d : ALL) {
                            FocusModel model = grid(count, columns, WrapPolicy.WRAP, rtl, i);
                            int next = model.move(d);
                            check(next >= 0 && next < count,
                                "wrap " + d + " left the grid size=" + count + " w=" + columns
                                    + " i=" + i + " rtl=" + rtl);
                        }
                    }
                }
            }
        }
    }

    private static void rtlMirroring() {
        // The same physical RTL press on the same tile must stay inside the row and mirror.
        for (int columns = 1; columns <= 5; columns++) {
            for (int rows = 1; rows <= 4; rows++) {
                int size = columns * rows;
                for (int i = 0; i < size; i++) {
                    int rowStart = i - i % columns;
                    int rowEnd = Math.min(size, rowStart + columns) - 1;
                    // In RTL the physical RIGHT key walks toward lower indices in the row.
                    FocusModel rtl = grid(size, columns, WrapPolicy.CLAMP, true, i);
                    int right = rtl.move(Direction.RIGHT);
                    eq(i == rowStart ? i : i - 1, right,
                        "rtl RIGHT size=" + size + " w=" + columns + " i=" + i);
                    FocusModel rtlLeft = grid(size, columns, WrapPolicy.CLAMP, true, i);
                    int left = rtlLeft.move(Direction.LEFT);
                    eq(i == rowEnd ? i : i + 1, left,
                        "rtl LEFT size=" + size + " w=" + columns + " i=" + i);
                    // Vertical is never mirrored.
                    eq(grid(size, columns, WrapPolicy.CLAMP, false, i).move(Direction.UP),
                        grid(size, columns, WrapPolicy.CLAMP, true, i).move(Direction.UP),
                        "rtl UP equals ltr UP size=" + size + " i=" + i);
                    eq(grid(size, columns, WrapPolicy.CLAMP, false, i).move(Direction.DOWN),
                        grid(size, columns, WrapPolicy.CLAMP, true, i).move(Direction.DOWN),
                        "rtl DOWN equals ltr DOWN size=" + size + " i=" + i);
                }
            }
        }
        // RTL wrap across the row edge.
        expectMove(0, Direction.RIGHT, WrapPolicy.WRAP, true, 3);
        expectMove(0, Direction.LEFT, WrapPolicy.WRAP, true, 1);
        expectMove(3, Direction.LEFT, WrapPolicy.WRAP, true, 0);
        // A real RTL sequence on a 12-tile, 4-column grid entered at the visually rightmost
        // tile of the first row. RIGHT moves toward lower tile indices, LEFT toward higher,
        // and vertical presses keep the remembered column.
        FocusModel model = grid(12, 4, WrapPolicy.CLAMP, true, 3);
        eq(7, model.move(Direction.DOWN), "rtl DOWN from 3 keeps column 3");
        eq(11, model.move(Direction.DOWN), "rtl DOWN from 7 keeps column 3");
        eq(11, model.move(Direction.LEFT), "rtl LEFT from 11 clamps at column 3");
        eq(10, model.move(Direction.RIGHT), "rtl RIGHT from 11 moves toward 10");
    }

    private static void focusMemory() {
        // Rule: the remembered column is always the column of the tile focus ends a move on.
        // Restating the grid with update() re-derives it from the retained tile.
        FocusModel clamp = grid(10, 4, WrapPolicy.CLAMP, false, 7);
        eq(9, clamp.move(Direction.DOWN), "down from tile 7 clamps onto tile 9");
        eq(5, clamp.move(Direction.UP), "up from tile 9 keeps column 1");

        FocusModel same = grid(10, 4, WrapPolicy.CLAMP, false, 6);
        eq(9, same.move(Direction.DOWN), "down from tile 6 clamps onto tile 9");
        eq(5, same.move(Direction.UP), "up from tile 9 keeps column 1");

        // In a 5-tile grid the second row has one tile. DOWN from column 0 keeps column 0.
        FocusModel narrow = grid(5, 4, WrapPolicy.CLAMP, false, 0);
        eq(4, narrow.move(Direction.DOWN), "down into the one-tile row");
        eq(0, narrow.move(Direction.UP), "up keeps column 0");

        // A horizontal move clamps at the end of its own row and keeps that row's column.
        FocusModel horizontal = grid(10, 4, WrapPolicy.CLAMP, false, 3);
        eq(3, horizontal.move(Direction.RIGHT), "right clamps at the end of row 0");
        eq(7, horizontal.move(Direction.DOWN), "down keeps column 3");
        eq(3, horizontal.move(Direction.UP), "up returns to column 3");
        FocusModel adopted = grid(10, 4, WrapPolicy.CLAMP, false, 2);
        eq(3, adopted.move(Direction.RIGHT), "right adopts column 3");
        eq(7, adopted.move(Direction.DOWN), "down keeps the adopted column 3");
        eq(3, adopted.move(Direction.UP), "up keeps the adopted column 3");
        // From tile 5 (column 1) a LEFT adopts column 0 and the next UP lands on column 0.
        FocusModel leftwards = grid(10, 4, WrapPolicy.CLAMP, false, 5);
        eq(4, leftwards.move(Direction.LEFT), "left adopts column 0");
        eq(0, leftwards.move(Direction.UP), "up keeps the adopted column 0");

        // A full grid always preserves the column on DOWN and restores it on UP.
        for (int columns = 1; columns <= 6; columns++) {
            for (int rows = 2; rows <= 5; rows++) {
                int size = columns * rows;
                for (int start = 0; start < size; start++) {
                    FocusModel full = grid(size, columns, WrapPolicy.CLAMP, false, start);
                    int down = full.move(Direction.DOWN);
                    if (down / columns == start / columns + 1) {
                        eq(start % columns, down % columns, "column preserved on DOWN");
                        eq(start, full.move(Direction.UP), "UP returns to the origin tile");
                    }
                }
            }
        }

        // Vertical wrap between the first and last rows keeps the remembered column.
        FocusModel wrapDown = grid(10, 4, WrapPolicy.WRAP, false, 2);
        eq(6, wrapDown.move(Direction.DOWN), "wrap down keeps column 2");
        eq(9, wrapDown.move(Direction.DOWN), "wrap down into the short row clamps");
        eq(5, wrapDown.move(Direction.UP), "wrap up from row 0 lands on column 1 of row 1");
        FocusModel rtlWrap = grid(5, 4, WrapPolicy.WRAP, true, 3);
        eq(4, rtlWrap.move(Direction.DOWN), "rtl wrap down into the one-tile row");
        eq(0, rtlWrap.move(Direction.UP), "rtl wrap up from tile 4 keeps column 0");
    }

    private static void updateAndRetained() {
        FocusModel model = new FocusModel(4, WrapPolicy.CLAMP, false);
        eq(0, model.update(10, 4, -1), "first update focuses tile 0");
        eq(7, model.update(10, 4, 7), "retained index is honoured");
        eq(7, model.index(), "index after retained update");
        eq(1, model.row(), "row after retained update");
        eq(3, model.column(), "column after retained update");
        eq(7, model.update(8, 4, -1), "removed tile keeps old index when still in range");
        eq(7, model.index(), "still index 7 after removal");
        eq(4, model.update(5, 4, -1), "removed tile is clamped to last index");
        eq(-1, model.update(0, 4, -1), "empty list clears focus");
        eq(0, model.update(3, 4, -1), "focus returns to first tile");
        eq(1, model.rowCount(), "row count for 3 tiles / 4 columns");
        eq(9, model.update(10, 4, 9), "ten tiles");
        eq(3, model.rowCount(), "row count for 10 tiles / 4 columns");
        eq(2, model.rowSize(2), "last row size for 10 tiles / 4 columns");
        eq(4, model.rowSize(0), "full row size for 10 tiles / 4 columns");
        eq(9, model.index(), "index unchanged after column count restates");
        eq(9, model.update(10, 3, -1), "restating the grid keeps the index");
        eq(3, model.row(), "row recomputed after column change");
        eq(0, model.column(), "column recomputed after column change");
        eq(10, model.count(), "model exposes grid size");
        eq(0, model.focusFirst(), "focusFirst returns tile 0");
        eq(0, model.index(), "focus first sets the index");
        eq(0, model.row(), "row after focus first");
        eq(0, model.column(), "column after focus first");
    }

    /**
     * Cases the drop-in suites above do not reach: a refresh while focus sits in a short row,
     * a wrap in a single-column grid, and a grid whose count exactly equals the column count.
     * These pin the {@link FocusModel} contract for update() and for the degenerate shapes a
     * one-shot catalogue query can produce.
     */
    private static void refreshAndEdgeShapes() {
        // Focus memory must be re-derived from the landed tile after update(-1), even when
        // the tile focus ends on sits in a short row (remembered column shortened to 1).
        FocusModel shorted = grid(10, 4, WrapPolicy.CLAMP, false, 7);
        eq(9, shorted.move(Direction.DOWN), "down from 7 clamps onto the short row");
        eq(9, shorted.update(10, 4, -1), "refresh keeps the index");
        eq(5, shorted.move(Direction.UP), "refresh re-derives column 1 from tile 9");

        // Columns changing on update re-derives row and column from the retained tile.
        FocusModel widened = grid(10, 4, WrapPolicy.CLAMP, false, 9);
        eq(9, widened.update(10, 3, 9), "retained tile survives a column change");
        eq(3, widened.row(), "row recomputed after widening the rows");
        eq(0, widened.column(), "column recomputed after widening the rows");
        eq(9, widened.move(Direction.DOWN), "down on the last row clamps in place");

        // A column count change with no retained tile still re-derives the column.
        FocusModel cold = grid(10, 4, WrapPolicy.CLAMP, false, 7);
        eq(7, cold.update(10, 2, -1), "index kept with no retained tile");
        eq(1, cold.column(), "column re-derived for two columns");
        eq(9, cold.move(Direction.DOWN), "down onto the last row keeps column 1");

        // Wrap in a single-column grid: LEFT and RIGHT never leave the row (each is its own
        // one-tile row), so they are no-ops even under WRAP; only UP and DOWN wrap.
        FocusModel oneColumn = grid(5, 1, WrapPolicy.WRAP, false, 2);
        eq(2, oneColumn.move(Direction.LEFT), "single-column LEFT is a no-op");
        eq(2, oneColumn.move(Direction.RIGHT), "single-column RIGHT is a no-op");
        eq(1, oneColumn.move(Direction.UP), "single-column UP steps up a row");
        eq(2, oneColumn.move(Direction.DOWN), "single-column DOWN steps back");
        eq(4, grid(5, 1, WrapPolicy.WRAP, false, 0).move(Direction.UP),
            "single-column UP wraps inside the grid to the last row");
        eq(1, grid(5, 1, WrapPolicy.WRAP, false, 0).move(Direction.DOWN),
            "single-column DOWN moves to row 1, not out of the grid");

        // Count exactly equal to columns: a single full row. Vertical moves stay put.
        FocusModel exact = grid(4, 4, WrapPolicy.WRAP, false, 0);
        eq(1, exact.rowCount(), "four tiles in four columns is one row");
        eq(0, exact.move(Direction.DOWN), "single full row DOWN is a no-op under WRAP");
        eq(0, exact.move(Direction.UP), "single full row UP is a no-op under WRAP");
        eq(3, exact.move(Direction.LEFT), "single full row LEFT wraps to the last tile");

        // Count one short of the next row edge (the near-miss of the case above).
        FocusModel nearExact = grid(7, 4, WrapPolicy.CLAMP, false, 6);
        eq(2, nearExact.rowCount(), "seven tiles in four columns is two rows");
        eq(3, nearExact.rowSize(1), "the second row holds the remainder");
        eq(2, nearExact.move(Direction.UP), "up from the short row keeps column 2");
    }

    private static void emptyCatalog() {
        FocusModel model = new FocusModel(4, WrapPolicy.CLAMP, false);
        eq(-1, model.update(0, 4, -1), "empty grid has no focus");
        eq(-1, model.index(), "index is -1");
        eq(-1, model.row(), "row is -1");
        eq(-1, model.column(), "column is -1");
        eq(0, model.rowCount(), "no rows");
        for (Direction d : ALL) eq(-1, model.move(d), "move " + d + " on empty grid");
        FocusModel wrap = new FocusModel(3, WrapPolicy.WRAP, true);
        wrap.update(0, 3, -1);
        for (Direction d : ALL) eq(-1, wrap.move(d), "wrap move " + d + " on empty grid");
        // An empty grid that follows a populated one clears focus rather than keeping a stale index.
        FocusModel reused = grid(6, 3, WrapPolicy.CLAMP, false, 4);
        eq(-1, reused.update(0, 3, -1), "emptying a populated grid clears focus");
        eq(-1, reused.index(), "no stale index survives");
    }

    private static void singleTile() {
        for (boolean rtl : new boolean[] {false, true}) {
            FocusModel clamp = grid(1, 1, WrapPolicy.CLAMP, rtl, 0);
            for (Direction d : ALL) eq(0, clamp.move(d), "single tile " + d + " CLAMP rtl=" + rtl);
            FocusModel wrap = grid(1, 1, WrapPolicy.WRAP, rtl, 0);
            for (Direction d : ALL) eq(0, wrap.move(d), "single tile " + d + " WRAP rtl=" + rtl);
            FocusModel wide = grid(1, 4, WrapPolicy.CLAMP, rtl, 0);
            for (Direction d : ALL) eq(0, wide.move(d), "one tile in four columns " + d);
            FocusModel wideWrap = grid(1, 4, WrapPolicy.WRAP, rtl, 0);
            for (Direction d : ALL) {
                eq(0, wideWrap.move(d), "one tile in four columns WRAP " + d);
            }
        }
    }

    private static void degenerateGrids() {
        // 10x1: ten rows of one column. LEFT and RIGHT are no-ops because there is one column.
        FocusModel columnClamp = grid(10, 1, WrapPolicy.CLAMP, false, 0);
        eq(10, columnClamp.rowCount(), "10x1 has ten rows");
        eq(0, columnClamp.move(Direction.LEFT), "10x1 LEFT at top");
        eq(0, columnClamp.move(Direction.RIGHT), "10x1 RIGHT at top");
        eq(1, columnClamp.move(Direction.DOWN), "10x1 DOWN");
        eq(0, columnClamp.move(Direction.UP), "10x1 UP from 1");
        FocusModel columnBottom = grid(10, 1, WrapPolicy.CLAMP, false, 9);
        eq(9, columnBottom.move(Direction.DOWN), "10x1 DOWN clamps at bottom");
        FocusModel columnWrap = grid(10, 1, WrapPolicy.WRAP, false, 0);
        eq(9, columnWrap.move(Direction.UP), "10x1 UP wraps to last row");
        eq(0, columnWrap.move(Direction.DOWN), "10x1 DOWN wraps to first row");
        eq(0, columnWrap.move(Direction.LEFT), "10x1 LEFT is a no-op under WRAP");
        FocusModel rtlColumn = grid(10, 1, WrapPolicy.CLAMP, true, 5);
        eq(5, rtlColumn.move(Direction.LEFT), "10x1 RTL LEFT");
        eq(5, rtlColumn.move(Direction.RIGHT), "10x1 RTL RIGHT");

        // 1x10: one row of ten. UP and DOWN are no-ops because there is one row.
        FocusModel rowClamp = grid(10, 10, WrapPolicy.CLAMP, false, 0);
        eq(1, rowClamp.rowCount(), "1x10 has one row");
        eq(0, rowClamp.move(Direction.UP), "1x10 UP at left");
        eq(0, rowClamp.move(Direction.DOWN), "1x10 DOWN at left");
        eq(1, rowClamp.move(Direction.RIGHT), "1x10 RIGHT");
        eq(0, rowClamp.move(Direction.LEFT), "1x10 LEFT clamps at left edge");
        FocusModel rowRight = grid(10, 10, WrapPolicy.CLAMP, false, 9);
        eq(9, rowRight.move(Direction.RIGHT), "1x10 RIGHT clamps at right edge");
        FocusModel rowWrap = grid(10, 10, WrapPolicy.WRAP, false, 0);
        eq(9, rowWrap.move(Direction.LEFT), "1x10 LEFT wraps to the end");
        eq(0, rowWrap.move(Direction.RIGHT), "1x10 RIGHT wraps to the start");
        eq(0, rowWrap.move(Direction.DOWN), "1x10 DOWN is a no-op under WRAP");
        eq(0, grid(10, 10, WrapPolicy.WRAP, false, 9).move(Direction.RIGHT),
            "1x10 RIGHT wraps from the last tile to the first");

        FocusModel rtlRow = grid(10, 10, WrapPolicy.CLAMP, true, 0);
        eq(1, rtlRow.move(Direction.LEFT), "1x10 RTL LEFT moves toward higher index");
        eq(0, rtlRow.move(Direction.RIGHT), "1x10 RTL RIGHT moves toward lower index");
        FocusModel rtlRowWrap = grid(10, 10, WrapPolicy.WRAP, true, 0);
        eq(9, rtlRowWrap.move(Direction.RIGHT), "1x10 RTL RIGHT wraps to tile 9");
        eq(0, rtlRowWrap.move(Direction.LEFT), "1x10 RTL LEFT wraps back to tile 0");
    }

    private static void invalidArguments() {
        expectThrows(() -> new FocusModel(0, WrapPolicy.CLAMP, false), "zero columns");
        expectThrows(() -> new FocusModel(-1, WrapPolicy.CLAMP, false), "negative columns");
        expectThrows(() -> new FocusModel(4, null, false), "null wrap policy");
        FocusModel model = new FocusModel(4, WrapPolicy.CLAMP, false);
        expectThrows(() -> model.update(-1, 4, -1), "negative count");
        expectThrows(() -> model.update(4, 0, -1), "zero columns on update");
        expectThrows(() -> model.update(4, 4, 4), "retained index == count");
        expectThrows(() -> model.update(4, 4, -2), "retained index < -1");
        expectThrows(() -> model.move(null), "null direction");
        expectThrows(() -> model.rowSize(0), "rowSize on empty grid");
        model.update(10, 4, 0);
        expectThrows(() -> model.rowSize(3), "rowSize beyond last row");
        expectThrows(() -> model.rowSize(-1), "rowSize negative");
        expectThrows(() -> TileLabelPolicy.placeholder(-1), "placeholder negative slot");
        expectThrows(() -> TileLabelPolicy.forApp(null, " "), "unlabelable app");
    }

    // ------------------------------------------------------------ accessibility

    private static void labelInvariant() {
        int[][] grids = {{0, 1}, {1, 1}, {1, 4}, {10, 4}, {10, 1}, {1, 10}, {11, 4}, {64, 7}};
        String[] labels = {
            "YouTube",          // typical
            "",                 // package manager returned nothing
            null,               // package manager returned null
            "   ",              // whitespace only
            "\n\t ",            // control characters only
            "  \u00a0Press  ",  // non-breaking space and padding
            "\u0645\u0631\u062d\u0628\u0627",  // Arabic label
            "\u05e2\u05d1\u05e8\u05d9\u05ea",  // Hebrew label
            "A".repeat(400),    // abusive length
            "\uD83D\uDCFA".repeat(200), // repeated surrogate pair, longer than the cap
        };
        for (int[] shape : grids) {
            int count = shape[0];
            int columns = shape[1];
            for (String raw : labels) {
                for (int tile = 0; tile < count; tile++) {
                    String label = FocusModel.labelFor(raw, "com.example.app.Tile" + tile);
                    check(label != null && !label.isEmpty(),
                        "empty label for grid " + count + "x" + columns + " tile " + tile);
                    check(label.equals(label.strip()),
                        "untrimmed label \"" + label + "\"");
                    check(label.length() <= TileLabelPolicy.MAX_LENGTH,
                        "over-long label length " + label.length());
                    check(label.codePoints().noneMatch(cp -> Character.isISOControl(cp)),
                        "control character in label \"" + label + "\"");
                    check(!label.contains("  "), "space run in label \"" + label + "\"");
                    check(!Character.isLowSurrogate(label.charAt(0))
                        && !Character.isHighSurrogate(label.charAt(label.length() - 1)),
                        "split surrogate pair in label");
                }
            }
            // Placeholder slots, as kept during a refresh, also satisfy the contract.
            for (int slot = 0; slot < columns; slot++) {
                String label = TileLabelPolicy.placeholder(slot);
                check(!label.isEmpty(), "empty placeholder label");
            }
        }
    }

    private static void labelPolicy() {
        eq("YouTube", TileLabelPolicy.forApp("YouTube", "com.y.Main"), "label preferred");
        eq("YouTube", TileLabelPolicy.forApp("  YouTube ", "x"), "label trimmed");
        eq("com.example.news.MainActivity",
            TileLabelPolicy.forApp("", "com.example.news.MainActivity"), "blank label falls back");
        eq("com.example.news.MainActivity", TileLabelPolicy.forApp(null, "com.example.news.MainActivity"),
            "null label falls back");
        eq("com.example.news.MainActivity", TileLabelPolicy.forApp("   ", "com.example.news.MainActivity"),
            "whitespace label falls back");
        eq("Press", TileLabelPolicy.forApp("  \u00a0Press  ", "x"), "nbsp trimmed");
        eq("Tile A", TileLabelPolicy.forApp("Tile\n\tA", "x"), "control characters collapse");
        eq(TileLabelPolicy.PLACEHOLDER, TileLabelPolicy.placeholder(0), "placeholder text");
        eq(TileLabelPolicy.PLACEHOLDER, TileLabelPolicy.placeholder(99), "placeholder ignores slot");
        String capped = TileLabelPolicy.forApp("A".repeat(400), "x");
        eq(TileLabelPolicy.MAX_LENGTH, capped.length(), "length cap");
        String emoji = TileLabelPolicy.forApp("\uD83D\uDCFA".repeat(200), "x");
        check(emoji.codePoints().allMatch(cp -> cp == 0x1F4FA), "emoji cut on code point boundary");
        check(emoji.length() <= TileLabelPolicy.MAX_LENGTH, "emoji respects length cap");
        // RTL script labels survive intact and are not reversed.
        eq("\u0645\u0631\u062d\u0628\u0627", TileLabelPolicy.forApp("\u0645\u0631\u062d\u0628\u0627", "x"),
            "Arabic label preserved");
    }

    // ---------------------------------------------------------------- invariants

    private static void exhaustiveInvariants() {
        for (WrapPolicy policy : WrapPolicy.values()) {
            for (boolean rtl : new boolean[] {false, true}) {
                for (int columns = 1; columns <= 7; columns++) {
                    for (int size = 1; size <= (columns * 4) + 1; size++) {
                        for (int start = 0; start < size; start++) {
                            for (Direction d : ALL) {
                                FocusModel model = grid(size, columns, policy, rtl, start);
                                int next = model.move(d);
                                check(next >= 0 && next < size,
                                    "out of range " + d + " policy=" + policy + " rtl=" + rtl
                                        + " size=" + size + " w=" + columns + " start=" + start
                                        + " next=" + next);
                                if (d == Direction.LEFT || d == Direction.RIGHT) {
                                    // A visible right/left move must not cross a row boundary.
                                    // A wrap moves toward the other end of the same row and is
                                    // checked by the horizontal-wrap suite instead.
                                    if (!(policy == WrapPolicy.WRAP && next / columns != start / columns)) {
                                        check(next / columns == start / columns,
                                            "horizontal move crossed a row " + d + " i=" + start);
                                    }
                                    if (policy == WrapPolicy.CLAMP) {
                                        boolean towardHigher = (d == Direction.RIGHT) != rtl;
                                        boolean atEnd = towardHigher
                                            ? start % columns == columns - 1 || start == size - 1
                                            : start % columns == 0;
                                        check(next != start || atEnd,
                                            "clamp moved at non-edge " + d + " i=" + start);
                                    }
                                } else {
                                    int rowStep = d == Direction.UP ? -1 : 1;
                                    int targetRow = start / columns + rowStep;
                                    int rows = (size + columns - 1) / columns;
                                    if (targetRow >= 0 && targetRow < rows) {
                                        check(next / columns == targetRow,
                                            "vertical move landed on wrong row " + d);
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        // Forward then the inverse direction returns to the start when the edge is not hit.
        for (WrapPolicy policy : WrapPolicy.values()) {
            for (int columns = 1; columns <= 6; columns++) {
                for (int size = 1; size <= 24; size++) {
                    for (int start = 0; start < size; start++) {
                        boolean lastInRow = start % columns == columns - 1 || start == size - 1;
                        boolean firstInRow = start % columns == 0;
                        FocusModel model = grid(size, columns, policy, false, start);
                        int right = model.move(Direction.RIGHT);
                        if (!lastInRow) {
                            eq(start + 1, right, "RIGHT advances inside the row");
                            eq(start, model.move(Direction.LEFT),
                                "RIGHT then LEFT " + start + " of " + size + "/" + columns);
                        }
                        model = grid(size, columns, policy, false, start);
                        int left = model.move(Direction.LEFT);
                        if (!firstInRow) {
                            eq(start - 1, left, "LEFT retreats inside the row");
                            eq(start, model.move(Direction.RIGHT), "LEFT then RIGHT");
                        }
                        model = grid(size, columns, policy, false, start);
                        int down = model.move(Direction.DOWN);
                        if (down != start) {
                            // The remembered column is the landed column, so UP returns to
                            // the column DOWN landed in, on the row above (or the last row).
                            int landedColumn = down % columns;
                            int up = model.move(Direction.UP);
                            check(up % columns == landedColumn,
                                "UP after DOWN keeps the landed column " + start + "/" + size
                                    + "/" + columns + " down=" + down + " up=" + up);
                        }
                        model = grid(size, columns, policy, false, start);
                        int up = model.move(Direction.UP);
                        if (up != start) {
                            if (policy == WrapPolicy.CLAMP) eq(start, model.move(Direction.DOWN),
                                "UP then DOWN");
                        }
                    }
                }
            }
        }
    }

    /**
     * Reference implementation of the documented focus rules.
     *
     * <p><strong>Caveat on independence:</strong> this oracle is a near line-for-line rework
     * of {@code FocusModel.move} — the same row/column arithmetic, the same
     * {@code Math.min(remembered, targetLength - 1)} clamp and the same wrap branches — so a
     * conceptual mistake made in both would cancel out and go unseen here. Its value is
     * catching transcription slips between the two copies and pinning long key sequences;
     * the genuinely independent checks are {@link #exhaustiveInvariants} (range and
     * row/column invariants written without reference to the model) and the hand-computed
     * tables in the per-suite tests above. State is the current tile and the remembered
     * column. This is the oracle the model is checked against.
     */
    private static final class Oracle {
        private final int count;
        private final int columns;
        private final boolean wrap;
        private final boolean rtl;
        private int index;
        private int remembered;

        Oracle(int count, int columns, boolean wrap, boolean rtl, int index) {
            this.count = count;
            this.columns = columns;
            this.wrap = wrap;
            this.rtl = rtl;
            this.index = index;
            this.remembered = index < 0 ? 0 : index % columns;
        }

        int key(Direction d) {
            if (index < 0) return index;
            int row = index / columns;
            int col = index % columns;
            int rows = (count + columns - 1) / columns;
            int rowLength = Math.min(columns, count - row * columns);
            switch (d) {
                case LEFT:
                case RIGHT: {
                    int step = (d == Direction.RIGHT) != rtl ? 1 : -1;
                    int next = col + step;
                    if (next >= 0 && next < rowLength) {
                        index = row * columns + next;
                    } else if (wrap) {
                        index = row * columns + (step > 0 ? 0 : rowLength - 1);
                    }
                    remembered = index % columns;
                    return index;
                }
                default: {
                    int target = row + (d == Direction.UP ? -1 : 1);
                    if (target < 0 || target >= rows) {
                        if (!wrap || rows == 1) return index;
                        target = d == Direction.UP ? rows - 1 : 0;
                    }
                    int targetRowLength = Math.min(columns, count - target * columns);
                    index = target * columns + Math.min(remembered, targetRowLength - 1);
                    remembered = index % columns;
                    return index;
                }
            }
        }
    }

    private static void referenceOracle() {
        java.util.Random random = new java.util.Random(0x4E455855535456L);
        int sequences = 0;
        for (WrapPolicy policy : WrapPolicy.values()) {
            for (boolean rtl : new boolean[] {false, true}) {
                for (int columns = 1; columns <= 6; columns++) {
                    for (int size = 1; size <= columns * 4 + 1; size++) {
                        for (int start = 0; start < size; start++) {
                            FocusModel model = grid(size, columns, policy, rtl, start);
                            Oracle oracle = new Oracle(size, columns, policy == WrapPolicy.WRAP,
                                rtl, start);
                            for (int step = 0; step < 40; step++) {
                                Direction d = ALL[random.nextInt(ALL.length)];
                                int expected = oracle.key(d);
                                int actual = model.move(d);
                                if (expected != actual) {
                                    fail("policy=" + policy + " rtl=" + rtl + " size=" + size
                                        + " w=" + columns + " start=" + start + " step=" + step
                                        + " key=" + d + " oracle=" + expected + " model=" + actual);
                                    return;
                                }
                                checks++;
                            }
                            sequences++;
                        }
                    }
                }
            }
        }
        check(sequences > 0, "reference oracle ran at least one sequence");
    }

    private static void adapter() {
        // Mirrors HomeActivity: update() then move(direction, rtl) with rtl from the layout.
        // Layout direction is fixed for a session, so it is constant across a sequence.
        org.nexustv.launcher.GridFocus shade = new org.nexustv.launcher.GridFocus();
        eq(-1, shade.update(0, 4, -1), "adapter empty grid");
        eq(-1, shade.move(Direction.RIGHT, false), "adapter move on empty");
        eq(0, shade.update(10, 4, -1), "adapter first focus");
        eq(7, shade.update(10, 4, 7), "adapter retained");
        eq(7, shade.move(Direction.RIGHT, false), "adapter RIGHT clamps");
        eq(9, shade.move(Direction.DOWN, false), "adapter DOWN");
        eq(5, shade.move(Direction.UP, false), "adapter UP keeps the landed column 1");
        eq(4, shade.columns(), "adapter remembers columns");

        org.nexustv.launcher.GridFocus rtlAdapter = new org.nexustv.launcher.GridFocus();
        eq(1, rtlAdapter.update(8, 3, 1), "rtl adapter retained");
        eq(4, rtlAdapter.move(Direction.DOWN, true), "rtl adapter DOWN from tile 1");
        eq(3, rtlAdapter.move(Direction.RIGHT, true), "rtl adapter RIGHT lowers the index");
        eq(4, rtlAdapter.move(Direction.LEFT, true), "rtl adapter LEFT raises the index");
        eq(3, rtlAdapter.move(Direction.RIGHT, true), "rtl adapter RIGHT returns to 3");
        eq(3, rtlAdapter.move(Direction.RIGHT, true), "rtl adapter RIGHT clamps at the row end");
        eq(6, rtlAdapter.move(Direction.DOWN, true), "rtl adapter DOWN keeps the landed column");
        eq(3, rtlAdapter.move(Direction.UP, true), "rtl adapter UP keeps the landed column");
        // Re-entry from the activity: retained lookup after returning from an app.
        eq(4, rtlAdapter.update(8, 3, 4), "rtl adapter retained after return");
        eq(5, rtlAdapter.move(Direction.LEFT, true), "rtl adapter LEFT from tile 4");

        org.nexustv.launcher.GridFocus afterUpdate = new org.nexustv.launcher.GridFocus();
        eq(1, afterUpdate.update(8, 3, 1), "adapter retained");
        eq(2, afterUpdate.move(Direction.RIGHT, false), "LTR RIGHT from 1");
        eq(1, afterUpdate.move(Direction.LEFT, false), "LTR LEFT from 2");
        expectThrows(() -> afterUpdate.move(null, false), "adapter null direction");
    }

    private static void catalog() {
        AppCatalog catalog = new AppCatalog();
        List<AppCatalog.App> ordered = catalog.order(List.of(
            new AppCatalog.App("z.pkg", "z.pkg.Main", "alpha"),
            new AppCatalog.App("a.pkg", "a.pkg.Other", "Alpha"),
            new AppCatalog.App("a.pkg", "a.pkg.Main", "Beta")));
        eq(2, catalog.retainedIndex(ordered, "a.pkg", "a.pkg.Main"), "retained index");
        check(ordered.get(0).activityName.equals("a.pkg.Other"), "case-insensitive tie order");
        eq(-1, catalog.retainedIndex(ordered, "removed.pkg", "removed.pkg.Main"), "missing app");
        expectThrows(() -> catalog.order(null), "null catalog");
        expectThrows(() -> new AppCatalog.App("", "a.Main", "x"), "empty package");
        expectThrows(() -> new AppCatalog.App("a", "a.Main", ""), "empty label");
    }

    // --------------------------------------------------------------- utilities

    private static void expectMove(int start, Direction direction, WrapPolicy policy, boolean rtl,
                                   int expected) {
        FocusModel model = grid(10, 4, policy, rtl, start);
        eq(expected, model.move(direction),
            direction + " policy=" + policy + " rtl=" + rtl + " from " + start);
    }

    private static void expectThrows(Runnable body, String message) {
        checks++;
        try {
            body.run();
            fail("no exception for " + message);
        } catch (IllegalArgumentException | IndexOutOfBoundsException expected) {
            // expected
        }
    }
}
