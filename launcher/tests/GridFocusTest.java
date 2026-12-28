/**
 * Retired runner. The focus model moved to {@code org.nexustv.launcher.FocusModel} and is
 * covered by {@code launcher/tests/FocusModelTest.java}, which includes every case this file
 * asserted (grid edges, RTL mirroring, retained indices, catalog ordering) plus wrap policy,
 * focus memory, degenerate grids and the accessibility label invariant.
 *
 * <p>This class is kept so existing build scripts that named it do not fail obscurely; it
 * compiles the same sources and prints where the tests went.
 */
public final class GridFocusTest {
    private GridFocusTest() {
    }

    public static void main(String[] args) {
        System.out.println("GridFocusTest is retired. Run FocusModelTest instead.");
        FocusModelTest.main(args);
    }
}
