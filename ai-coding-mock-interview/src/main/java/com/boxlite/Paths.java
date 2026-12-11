package com.boxlite;

import java.util.ArrayList;
import java.util.List;

public final class Paths {
    private Paths() {}

    /**
     * Split "/a/b/c.txt" into [a, b, c.txt].
     * Leading, trailing and repeated slashes are ignored. "/" -> [].
     */
    public static List<String> split(String path) {
        if (!path.startsWith("/")) {
            throw new IllegalArgumentException("path must be absolute: " + path);
        }
        List<String> parts = new ArrayList<>();
        for (String part : path.split("/")) {
            if (!part.isEmpty()) {
                parts.add(part);
            }
        }
        return parts;
    }
}
