package com.boxlite;

import java.nio.charset.StandardCharsets;

final class TestSupport {
    private TestSupport() {}

    static StorageService newService() {
        StorageService s = new StorageService();
        s.createUser("alice", 100);
        s.createUser("bob", 100);
        return s;
    }

    static byte[] bytes(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] ofSize(int n) {
        return new byte[n];
    }
}
