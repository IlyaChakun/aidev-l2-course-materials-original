package com.boxlite;

import static com.boxlite.TestSupport.*;
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

/**
 * Baseline for search performance. Alice's data is fixed; only other users'
 * data grows. Search time should not depend on how much data others have.
 * Run with: mvn test -Pperf
 */
@Tag("perf")
class SearchPerfTest {

    private static final int ALICE_REPORTS = 10;
    private static final int ALICE_PHOTOS = 40;
    private static final int OTHER_USERS = 100;
    private static final int WARMUP_RUNS = 3;
    private static final int TIMED_RUNS = 7;

    @Test
    void searchTimeDoesNotGrowWithOtherUsersData() {
        StorageService small = build(10_000);
        assertEquals(ALICE_REPORTS, small.search("alice", "report").size());
        double smallMs = medianMillis(small);

        StorageService large = build(100_000);
        assertEquals(ALICE_REPORTS, large.search("alice", "report").size());
        double largeMs = medianMillis(large);

        double ratio = largeMs / smallMs;
        System.out.printf("others=10000   median=%.3f ms%n", smallMs);
        System.out.printf("others=100000  median=%.3f ms   ratio=%.2f%n", largeMs, ratio);

        assertTrue(ratio < 3.0, "search slows down with other users' data: ratio=" + ratio);
    }

    /** Builds a system where alice has fixed data and other users hold otherFiles in total. */
    private static StorageService build(int otherFiles) {
        StorageService svc = new StorageService();
        svc.createUser("alice", Long.MAX_VALUE);
        long aliceRoot = svc.rootOf("alice");
        for (int i = 0; i < ALICE_REPORTS; i++) {
            svc.upload("alice", aliceRoot, "report_" + i + ".txt", new byte[0]);
        }
        for (int i = 0; i < ALICE_PHOTOS; i++) {
            svc.upload("alice", aliceRoot, "photo_" + i + ".jpg", new byte[0]);
        }

        int perUser = otherFiles / OTHER_USERS;
        for (int u = 0; u < OTHER_USERS; u++) {
            String name = "user_" + u;
            svc.createUser(name, Long.MAX_VALUE);
            long root = svc.rootOf(name);
            for (int n = 0; n < perUser; n++) {
                // Half the names match the query but are not visible to alice.
                String file = (n % 2 == 0 ? "report_" : "photo_") + n + ".txt";
                svc.upload(name, root, file, new byte[0]);
            }
        }
        return svc;
    }

    private static double medianMillis(StorageService svc) {
        for (int i = 0; i < WARMUP_RUNS; i++) {
            svc.search("alice", "report");
        }
        long[] nanos = new long[TIMED_RUNS];
        for (int i = 0; i < TIMED_RUNS; i++) {
            long start = System.nanoTime();
            svc.search("alice", "report");
            nanos[i] = System.nanoTime() - start;
        }
        Arrays.sort(nanos);
        return nanos[TIMED_RUNS / 2] / 1_000_000.0;
    }
}
