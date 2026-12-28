package org.nexustv.launcher;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** Stable, deterministic ordering and focus restoration for discovered TV activities. */
public final class AppCatalog {
    public static final class App {
        public final String packageName;
        public final String activityName;
        public final String label;

        public App(String packageName, String activityName, String label) {
            if (packageName == null || packageName.isEmpty() || activityName == null
                    || activityName.isEmpty() || label == null || label.isEmpty()) {
                throw new IllegalArgumentException("App identity and label must be non-empty");
            }
            this.packageName = packageName;
            this.activityName = activityName;
            this.label = label;
        }
    }

    public List<App> order(List<App> source) {
        if (source == null) throw new IllegalArgumentException("App list is required");
        List<App> result = new ArrayList<>(source);
        result.sort(Comparator.comparing((App app) -> app.label, String.CASE_INSENSITIVE_ORDER)
            .thenComparing(app -> app.packageName).thenComparing(app -> app.activityName));
        return result;
    }

    public int retainedIndex(List<App> apps, String packageName, String activityName) {
        if (apps == null) throw new IllegalArgumentException("App list is required");
        for (int i = 0; i < apps.size(); i++) {
            App app = apps.get(i);
            if (app.packageName.equals(packageName) && app.activityName.equals(activityName)) return i;
        }
        return -1;
    }
}
