# ADR-001: Restore a previous file version

- **Status:** Proposed (awaiting review)
- **Date:** 2026-12-06
- **Component:** `StorageService`

## Context
Product wants users to roll a file back to an earlier version. We need `int StorageService.restoreVersion(String userId, long fileId, int version)`. It creates a NEW version whose content equals the given old version and returns the new version number. History is append-only: nothing is overwritten or removed.

Relevant existing behavior:
- `uploadNewVersion` requires EDITOR, charges the **file owner** in full, and appends `current().version() + 1`.
- Every version is charged in full (no dedup). `delete` refunds the sum of all versions to the owner.
- `download(userId, fileId, version)` throws `NotFoundException` for a missing version.
- `requireFile` throws `NotFoundException` (unknown id), `PermissionDeniedException` (insufficient role), `ConflictException` (item is a folder).

## Decisions

| Topic | Decision | Rationale |
|---|---|---|
| Who may restore | EDITOR or above | A restore is an upload of old content; consistent with `uploadNewVersion`. VIEWERs must not modify files. |
| Quota | Charge the **file owner** the full size of the restored content | The new version is a real extra copy. Keeps accounting balanced with `delete`, which refunds every version. Same rule as uploads (owner pays, not the caller). |
| Restoring the latest version | Allowed; creates a new version with identical content | No special case, predictable behavior; still charges quota. |
| Invalid version (missing, 0, negative) | `NotFoundException` | Consistent with `download(userId, fileId, version)`. |
| Author of the new version | The user who performed the restore | Matches `uploadNewVersion`; history shows who rolled back. |
| Check order | permission -> version exists -> quota | A VIEWER or stranger cannot probe which versions exist. Nothing is mutated on any failure. |
| Content copy | `clone()` the byte array | Each version owns its bytes; mutating a returned array cannot corrupt two versions. |

## Exceptions
- `NotFoundException`: unknown file id, or the version does not exist.
- `ConflictException`: the item is a folder, not a file.
- `PermissionDeniedException`: caller has less than EDITOR on the file.
- `QuotaExceededException`: charging the owner would exceed their quota (exact fill is allowed).

## Sketch
```java
public int restoreVersion(String userId, long fileId, int version) {
    BoxFile f = requireFile(fileId, userId, Role.EDITOR);
    FileVersion old = f.getVersions().stream()
            .filter(v -> v.version() == version).findFirst()
            .orElseThrow(() -> new NotFoundException("version " + version + " of file " + fileId));
    User owner = users.get(f.getOwnerId());
    charge(owner, old.size());
    FileVersion v = new FileVersion(f.current().version() + 1, old.content().clone(), userId);
    f.getVersions().add(v);
    return v.version();
}
```

## Test plan (`RestoreVersionTest`)
- Restore creates version `current + 1` with the old content; older versions stay downloadable.
- Restoring the latest version creates another identical version.
- Author of the restored version is the restorer.
- EDITOR (via shared folder) can restore; VIEWER and stranger get `PermissionDeniedException`.
- Unknown file -> `NotFoundException`; folder id -> `ConflictException`.
- Versions 0, -1, 99 -> `NotFoundException`.
- Quota: owner is charged the old version's size (not the editor); over quota -> `QuotaExceededException` with no state change; exact fill allowed.
- Delete after restore refunds all versions (`usedBytes` returns to 0).
- Restored content is a copy, not a shared array.

## Consequences
- Storage grows with every restore (full copy). Acceptable now; dedup of identical content would be a separate decision, and would require changing `delete` refund accounting.
- Rollback is non-destructive, so a restore can itself be undone by restoring a newer version.

## Rollout
1. Scaffold the method (throws `UnsupportedOperationException`) and write tests; confirm they fail.
2. Implement; confirm all tests pass.
