package org.nexustv.launcher;

/**
 * Label policy for the tile grid, shared by TalkBack and the activity.
 *
 * <h2>Why a policy object</h2>
 * <p>A screen reader announces whatever {@code contentDescription} a view carries. A launcher
 * can ship a tile with an empty description by accident (a package whose label never resolved,
 * a placeholder slot kept during a refresh). TalkBack then reads only "Button" or nothing at
 * all, and a blind user cannot tell which app would start. The policy makes the label a
 * computed value with a stated fallback chain, so the same input always yields a non-empty,
 * bounded, announcement-safe string and the property can be asserted on a workstation.
 *
 * <h2>Policy</h2>
 * <ol>
 *   <li>If the resolved app label contains any non-whitespace character, use that label with
 *       surrounding whitespace removed.</li>
 *   <li>Otherwise use the activity class name of the app, e.g.
 *       {@code com.example.news.MainActivity}. A missing label is never replaced by
 *       {@link #PLACEHOLDER}; the package and class still identify the target.</li>
 *   <li>For an empty slot that has no app at all, use {@link #PLACEHOLDER}.</li>
 * </ol>
 *
 * <h2>Announcement rules</h2>
 * <ul>
 *   <li>The label is trimmed, so no leading or trailing whitespace reaches the reader.</li>
 *   <li>Control characters and any run of whitespace collapse to one space, which keeps one
 *       announcement line and avoids pathological verbosity.</li>
 *   <li>The label is capped at {@link #MAX_LENGTH} characters, cut on a character boundary so
 *       no half pair survives (an emoji or an Arabic letter is never split). This bounds a
 *       malicious or malformed manifest label without removing information from normal ones.</li>
 *   <li>The result is never empty.</li>
 * </ul>
 *
 * <h2>Contract on the model</h2>
 * <p>{@link FocusModel} exposes {@link FocusModel#labelFor(int)} which delegates here. The
 * invariant "every tile in a non-empty grid has a non-empty label" is checked in the host test
 * suite for empty, single-tile, full, short-last-row and {@code 10x1}/{@code 1x10} grids.
 *
 * <p>This class is pure Java, imports nothing and is safe to call from any thread.
 */
public final class TileLabelPolicy {

    /** Maximum characters in a tile label. */
    public static final int MAX_LENGTH = 120;

    /** Label used for a tile slot that holds no app. */
    public static final String PLACEHOLDER = "Empty tile";

    private TileLabelPolicy() {
    }

    /**
     * Label for an app tile.
     *
     * @param label resolved application label, nullable or blank
     * @param activityName fully qualified activity class name, nullable
     * @return a non-empty, trimmed, whitespace-collapsed label of at most {@link #MAX_LENGTH}
     *     characters
     * @throws IllegalArgumentException if both inputs are null or blank, because such a tile
     *     cannot be labelled at all; callers with a truly empty slot must use
     *     {@link #placeholder(int)} instead
     */
    public static String forApp(String label, String activityName) {
        String normalised = normalise(label);
        if (!normalised.isEmpty()) return cap(normalised);
        String activity = normalise(activityName);
        if (!activity.isEmpty()) return cap(activity);
        throw new IllegalArgumentException("app tile needs a label or an activity name");
    }

    /** Label for an empty slot; the slot index is validated so a negative index is a bug. */
    public static String placeholder(int slot) {
        if (slot < 0) throw new IllegalArgumentException("slot must be >= 0: " + slot);
        return PLACEHOLDER;
    }

    /**
     * Collapses control characters and whitespace runs into single spaces and trims.
     *
     * @param text nullable input
     * @return the normalised text, possibly empty, never {@code null}
     */
    public static String normalise(String text) {
        if (text == null) return "";
        StringBuilder out = new StringBuilder(Math.min(text.length(), MAX_LENGTH));
        boolean pendingSpace = false;
        for (int i = 0; i < text.length(); ) {
            int cp = text.codePointAt(i);
            i += Character.charCount(cp);
            boolean space = Character.isWhitespace(cp) || Character.isSpaceChar(cp)
                || Character.isISOControl(cp);
            if (space) {
                pendingSpace = out.length() > 0;
                continue;
            }
            if (pendingSpace) {
                out.append(' ');
                pendingSpace = false;
            }
            out.appendCodePoint(cp);
        }
        return out.toString();
    }

    private static String cap(String text) {
        if (text.length() <= MAX_LENGTH) return text;
        int end = MAX_LENGTH;
        if (Character.isHighSurrogate(text.charAt(end - 1))) end--;
        return text.substring(0, end).stripTrailing();
    }
}
