package com.boxlite;

import static com.boxlite.TestSupport.*;
import static org.junit.jupiter.api.Assertions.*;

import com.boxlite.Errors.QuotaExceededException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class QuotaTest {
    StorageService svc;
    long aliceRoot;

    @BeforeEach
    void setUp() {
        svc = newService();
        aliceRoot = svc.rootOf("alice");
    }

    @Test
    void quotaExceeded() {
        svc.upload("alice", aliceRoot, "a.bin", ofSize(60));
        assertThrows(QuotaExceededException.class,
                () -> svc.upload("alice", aliceRoot, "b.bin", ofSize(41)));
    }

    @Test
    void quotaCanBeFilledExactly() {
        svc.upload("alice", aliceRoot, "a.bin", ofSize(100));
        assertEquals(100, svc.getUser("alice").getUsedBytes());
    }

    @Test
    void quotaChargedToFolderOwner() {
        long shared = svc.createFolder("alice", aliceRoot, "shared");
        svc.share("alice", shared, "bob", Role.EDITOR);
        svc.upload("bob", shared, "from_bob.txt", ofSize(10));
        assertEquals(10, svc.getUser("alice").getUsedBytes());
        assertEquals(0, svc.getUser("bob").getUsedBytes());
    }

    @Test
    void deleteFreesQuota() {
        long fid = svc.upload("alice", aliceRoot, "a.bin", ofSize(80));
        svc.delete("alice", fid);
        assertDoesNotThrow(() -> svc.upload("alice", aliceRoot, "b.bin", ofSize(80)));
    }
}
