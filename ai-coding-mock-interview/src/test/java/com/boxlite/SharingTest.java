package com.boxlite;

import static com.boxlite.TestSupport.*;
import static org.junit.jupiter.api.Assertions.*;

import com.boxlite.Errors.PermissionDeniedException;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class SharingTest {
    StorageService svc;
    long aliceRoot;

    @BeforeEach
    void setUp() {
        svc = newService();
        aliceRoot = svc.rootOf("alice");
    }

    @Test
    void noAccessByDefault() {
        long fid = svc.upload("alice", aliceRoot, "secret.txt", bytes("s"));
        assertThrows(PermissionDeniedException.class, () -> svc.download("bob", fid));
    }

    @Test
    void viewerCanReadNotWrite() {
        long fid = svc.upload("alice", aliceRoot, "doc.txt", bytes("d"));
        svc.share("alice", fid, "bob", Role.VIEWER);
        assertArrayEquals(bytes("d"), svc.download("bob", fid));
        assertThrows(PermissionDeniedException.class,
                () -> svc.uploadNewVersion("bob", fid, bytes("hacked")));
    }

    @Test
    void grantOnFolderAppliesToChildren() {
        long team = svc.createFolder("alice", aliceRoot, "team");
        long fid = svc.upload("alice", team, "plan.txt", bytes("p"));
        svc.share("alice", team, "bob", Role.VIEWER);
        assertArrayEquals(bytes("p"), svc.download("bob", fid));
    }

    @Test
    void onlyOwnerCanShare() {
        long fid = svc.upload("alice", aliceRoot, "doc.txt", bytes("d"));
        svc.share("alice", fid, "bob", Role.EDITOR);
        svc.createUser("carol", 100);
        assertThrows(PermissionDeniedException.class,
                () -> svc.share("bob", fid, "carol", Role.VIEWER));
    }

    @Test
    void searchRespectsPermissions() {
        long a = svc.upload("alice", aliceRoot, "Report-2026.txt", bytes("r"));
        svc.upload("alice", aliceRoot, "notes.txt", bytes("n"));
        assertEquals(List.of(a), svc.search("alice", "report"));
        assertEquals(List.of(), svc.search("bob", "report"));
    }
}
