package com.boxlite;

import static com.boxlite.TestSupport.*;
import static org.junit.jupiter.api.Assertions.*;

import com.boxlite.Errors.ConflictException;
import com.boxlite.Errors.NotFoundException;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FilesTest {
    StorageService svc;
    long aliceRoot;

    @BeforeEach
    void setUp() {
        svc = newService();
        aliceRoot = svc.rootOf("alice");
    }

    @Test
    void uploadAndDownload() {
        long fid = svc.upload("alice", aliceRoot, "a.txt", bytes("hello"));
        assertArrayEquals(bytes("hello"), svc.download("alice", fid));
    }

    @Test
    void versions() {
        long fid = svc.upload("alice", aliceRoot, "a.txt", bytes("v1"));
        assertEquals(2, svc.uploadNewVersion("alice", fid, bytes("v2")));
        assertArrayEquals(bytes("v2"), svc.download("alice", fid));
        assertArrayEquals(bytes("v1"), svc.download("alice", fid, 1));
        assertThrows(NotFoundException.class, () -> svc.download("alice", fid, 3));
    }

    @Test
    void duplicateName() {
        svc.upload("alice", aliceRoot, "a.txt", bytes("x"));
        assertThrows(ConflictException.class,
                () -> svc.upload("alice", aliceRoot, "a.txt", bytes("y")));
    }

    @Test
    void resolveAndList() {
        long docs = svc.createFolder("alice", aliceRoot, "docs");
        long fid = svc.upload("alice", docs, "cv.pdf", bytes("pdf"));
        assertEquals(fid, svc.resolve("alice", "/docs/cv.pdf"));
        assertEquals(docs, svc.resolve("alice", "/docs/"));
        assertEquals(List.of("docs"), svc.listFolder("alice", aliceRoot));
    }

    @Test
    void deleteFolderRecursively() {
        long docs = svc.createFolder("alice", aliceRoot, "docs");
        long fid = svc.upload("alice", docs, "a.txt", bytes("x"));
        svc.delete("alice", docs);
        assertThrows(NotFoundException.class, () -> svc.download("alice", fid));
        assertEquals(List.of(), svc.listFolder("alice", aliceRoot));
    }
}
