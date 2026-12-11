# Examples: how a solution can be written up

Read this after you have tried the task yourself. These files show one way to
record decisions and measure a change. They are not the only correct answer,
and the solution code itself is not included.

```
examples/
  adr/
    ADR-001-restore-version.md        step 2: decisions for restoreVersion
    ADR-002-improved-file-search.md   step 3: why search is slow and what to change
  perf-test/
    SearchPerfTest.java               step 3: a benchmark to run before and after
    pom-perf-profile.xml              Maven changes that keep it out of normal runs
```

## ADR examples (`adr/`)

An ADR (architecture decision record) is a short note: the context, the
decisions with a reason for each, the rejected options and the consequences.
In an interview it does two jobs. It makes you decide before the AI writes
code, and it gives you something concrete to say when you explain your work.

- **ADR-001** covers step 2: who may restore a version, who pays the quota,
  which exceptions are thrown and in which order the checks run. It ends with
  a test plan, so the tests are named before the code exists.
- **ADR-002** covers step 3: it names the bottleneck (search scans every item
  of every user), compares options and lists the tests that pin the current
  behavior before the rewrite.

A useful format for an interview is a table of decisions with one line of
rationale each. Half a page is enough.

## Step 3: add a performance test (`perf-test/`)

Step 3 says search gets slow for users with many files. Before you change
anything, measure. A small benchmark gives you a number "before", tells you
whether the change helped, and turns "I think it's faster" into a check.

`SearchPerfTest` builds two systems. Alice's own data is the same in both:
10 matching files and 40 others. Only other users' data grows, from 10,000 to
100,000 files. The test compares Alice's median search time in the two systems.
If search depended only on what Alice can see, the ratio would stay near 1.
The test fails when the ratio is 3 or more.

How to plug it in:

1. Copy `perf-test/SearchPerfTest.java` to `src/test/java/com/boxlite/`.
2. Merge `perf-test/pom-perf-profile.xml` into `pom.xml`. The test is tagged
   `perf`, so a plain `mvn test` skips it and stays fast.
3. Run it on the current code: `mvn test -Pperf`.

On the unchanged project it fails, and that is the point: it shows the
problem. Example output (numbers vary by machine):

```
others=10000   median=0.607 ms
others=100000  median=7.287 ms   ratio=12.00
search slows down with other users' data: ratio=12.000...
```

After the improvement, run the same command and compare. Then run the normal
`mvn test` as well: a faster search that returns different results is not an
improvement. ADR-002 lists the behavior tests to write before the rewrite for
this reason.

Things to keep in mind when you write your own benchmark:

- Change one thing at a time. Here only other users' data grows, so a change
  in time points at the cost that depends on total system size.
- Warm up before timing and take the median of several runs, not one run.
- Compare a ratio, not absolute milliseconds. Absolute numbers depend on the
  machine; the ratio shows how cost grows.
- Keep it out of the default test run. A slow or noisy test that runs on every
  build gets ignored.
