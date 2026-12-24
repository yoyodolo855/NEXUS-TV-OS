import org.nexustv.launcher.GridFocus;
import static org.nexustv.launcher.GridFocus.Direction.*;

public final class GridFocusTest {
    private static void expect(int expected, int actual) {
        if (expected != actual) throw new AssertionError(expected + " != " + actual);
    }

    public static void main(String[] args) {
        GridFocus grid = new GridFocus();
        expect(-1, grid.update(0, 4, -1));
        expect(-1, grid.move(RIGHT, false));
        expect(0, grid.update(10, 4, -1));
        expect(7, grid.update(10, 4, 7));
        expect(7, grid.move(RIGHT, false));
        expect(9, grid.move(DOWN, false));
        expect(7, grid.move(UP, false));
        expect(6, grid.move(RIGHT, true));
        expect(7, grid.move(LEFT, true));
        expect(4, grid.update(5, 3, -1));
        expect(1, grid.update(8, 3, 1));
        for (int size = 1; size <= 100; size++) {
            for (int width = 1; width <= 12; width++) {
                for (int i = 0; i < size; i++) {
                    grid.update(size, width, i);
                    expect(i % width == 0 ? i : i - 1, grid.move(LEFT, false));
                    grid.update(size, width, i);
                    expect(i % width == width - 1 || i == size - 1 ? i : i + 1,
                           grid.move(LEFT, true));
                    grid.update(size, width, i);
                    if (grid.move(DOWN, false) != i) expect(i, grid.move(UP, false));
                }
            }
        }
        System.out.println("GridFocus PASS: 60,600 positions plus empty, resize and removal cases");
    }
}
