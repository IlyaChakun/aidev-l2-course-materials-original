package com.boxlite;

public record FileVersion(int version, byte[] content, String authorId) {
    public int size() {
        return content.length;
    }
}
