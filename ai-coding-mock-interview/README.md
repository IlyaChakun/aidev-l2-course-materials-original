# boxlite (Java)

A tiny in-memory cloud file storage service: users, folders, files with
versions, sharing with roles (VIEWER / EDITOR / OWNER), per-user storage
quotas and search.

```
src/main/java/com/boxlite/
  User, Item, Folder, BoxFile, FileVersion, Role, Grant   data model
  PermissionChecker   resolves a user's effective role on an item
  Paths               path helpers
  StorageService      the public API
  Errors              exceptions
src/test/java/com/boxlite/   JUnit 5 tests
```

Run the tests (Java 17+, Maven 3.8+):

```
mvn -q test
```

## Your task (mock AI Coding interview, ~45 min)

Treat this as a codebase you just joined. Use whatever AI assistant you like,
and talk through what you're doing.

1. **Get oriented.** Run the test suite. Some tests fail. Find out why and fix
   the underlying bugs (fix the code, not the tests).
2. **Feature: restore a previous version.** Product wants users to be able to
   roll a file back to an earlier version. Add
   `int StorageService.restoreVersion(String userId, long fileId, int version)`.
   It should create a *new* version whose content equals the given old version
   and return the new version number. Decide (and explain) who may do it, how
   it interacts with quotas, and which exceptions it throws. Add tests.
3. **If time allows:** search gets slow for users with many files. Take a look
   and suggest or implement an improvement.

## Also in this folder

- **[ai-coding-interview-sheet.html](ai-coding-interview-sheet.html)**: a one-page
  cheat sheet for the interview, with a timeline for the five stages and
  prompts to copy. Open it in a browser.
- **[examples/](examples/)**: read after you have tried the task. Two ADRs as
  an example of writing up decisions for steps 2 and 3, and a performance test
  for step 3 with instructions on how to plug it in. The solution code is not
  included.
