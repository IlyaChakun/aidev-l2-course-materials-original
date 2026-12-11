# ADR-002: Improved file search

- **Status:** Accepted (implementation in progress)
- **Date:** 2026-12-06
- **Component:** `StorageService.search`, `PermissionChecker`

## Context
`search(userId, query)` scans the global `items` map, which holds every item of every user. For each name match it calls `perms.can`. Its cost therefore grows with the total system size, not with what the user can see.

Baseline (`SearchPerfTest`, `mvn test -Pperf`): alice's data is fixed (10 matching files, 40 others). Other users' data grows from 10k to 100k files. Median search time rises from about 1 ms to about 8 ms, a ratio of 8-13x. The target is a ratio near 1x.

A related gap: `PermissionChecker` javadoc says grants are inherited from any ancestor folder, but the code only checked the item and its immediate parent. A file two levels below a shared folder was invisible to the grantee.

## Decisions

| Topic | Decision | Rationale |
|---|---|---|
| Search strategy | Walk only the user's visible tree: their own root, plus the subtrees of items granted to them | Cost becomes proportional to the user's visible items. No new text index to keep in sync. |
| Shared-folder visibility | Grants on a folder apply to its whole subtree (all ancestors) | Matches the `PermissionChecker` javadoc. Required for the walk to find nested shared files. |
| Matching semantics | Unchanged: case-insensitive substring on the file name | Tokenizing would change results (e.g. `port` would stop matching `report`). |
| Result order | Unchanged: sorted by file id | Existing callers and tests depend on it. |
| Stale grants | Skip ids that no longer exist in `items` | `delete` does not remove grants, so the walk must tolerate them. |
| Unknown user | Empty result, no exception | Matches current behavior. |

## Rejected options
- **Global token or trigram index:** still scales with other users' matches, and a token index changes substring semantics. Trigrams would fix the semantics but need more memory and more update paths.
- **Per-user inverted index:** the right scale-out path, but it needs index updates on upload, rename, delete and share. Too much risk for this step; recorded as the next step.
- **Cache of (user, query) results:** invalidation on every mutation is error-prone, and the first search stays slow.

## Design
- Add `Map<String, Set<Long>> sharedWith`: user -> ids of items granted to that user. Updated only in `share()`.
- `search`:
  1. Start points: the user's root id (if the user exists), plus `sharedWith.get(userId)`.
  2. Iterative depth-first walk over folders with a visited set. A shared folder can sit inside the user's own tree, so the set prevents double counting.
  3. Collect `BoxFile` ids whose lowercased name contains the lowercased query.
  4. Skip ids missing from `items`.
  5. Sort ids and return.

## Test plan
- `PermissionInheritanceTest`: grant on a folder reaches a file two levels down, can upload into a deep subfolder, and does not leak to a sibling branch.
- `SearchTest` (behavior pinned before the rewrite): case-insensitive substring match, sort by id, folders never returned, own files at any depth, other users' files excluded, direct share and deep share found, deleted shared file not returned, unknown user gets an empty result.
- `SearchPerfTest` (tagged `perf`): alice's search time must not grow with other users' data (ratio < 3.0).

## Consequences
- Search cost is O(items visible to the user) instead of O(all items).
- Shared-folder visibility changes: grantees now see files nested below a shared folder. This is an intended behavior change, documented here.
- `sharedWith` is one more piece of state to keep in sync. It is updated only on `share()`. Deleting an item leaves stale ids, which the walk skips.
- A per-user inverted index remains the next step if search needs to be sub-linear in the user's own item count.
