# Replay Certification

## Purpose

Replay certification proves that SHERLOCK's production investigation pipeline
is **deterministic** — running the same investigation twice against identical
evidence produces identical normalized outputs.

This is one of SHERLOCK's constitutional principles:

> Every investigation must be reproducible.

Without replay certification, there is no guarantee that investigative outputs
are stable. Non-determinism erodes trust, complicates audit, and makes it
impossible to verify that a fix for one case does not silently change another.

---

## Replay Architecture

```
┌─────────────────────────────────────────────┐
│            Run Investigation #1              │
│  • seed mock Firestore                       │
│  • classify evidence                         │
│  • generate claims                           │
│  • synthesize                                │
│  • capture all outputs                       │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│            Runtime Reset                     │
│  • clear mock Firestore docs                │
│  • clear findings array                     │
│  • reset jest mock call counts              │
│  • reset claim registry                     │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│            Run Investigation #2              │
│  (identical sequence)                        │
│  • capture all outputs                       │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│            Normalize & Compare               │
│  • strip approved volatile fields            │
│  • deep-compare every section                │
│  • report differences                        │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
          PASS or FAIL
```

The runner executes in a single process using Jest's `jest.mock()` to
intercept firebase-admin/firestore, modelRouter, modelExecutor, and other
external boundaries. Both runs exercise the **same production code** — no
simulated or alternate paths.

---

## Sections Compared

| Section         | Source                          |
|-----------------|---------------------------------|
| artifacts       | `fileClassifier.classifyFile()` |
| timeline        | Firestore `timeline` collection |
| evidence graph  | Firestore `graph` collection    |
| claims          | `claimEngine.getClaims()`       |
| findings        | Firestore `findings` collection |
| citations       | Firestore `citations` coll.     |
| synthesis       | `sherlockSynthesis.synthesize()`|
| export manifest | Firestore `exports` collection  |

---

## Normalization Policy

Only explicitly-approved volatile fields are stripped before comparison:

### Allowed (stripped)

| Category       | Fields                                                      |
|----------------|-------------------------------------------------------------|
| Temporal       | `createdAt`, `updatedAt`, `ts`, `timestamp`, `lastModified` |
| Identity       | `id`, `_id`, `docId`, `synthesisId`, `investigationId`,    |
|                | `planId`, `claimId`, `revision`, `revisionCount`,           |
|                | `currentRevision`, `uid`, `userId`, `ownerId`, `projectId`, |
|                | `caseId`                                                    |
| Runtime        | `runtime`, `duration`, `sequence`, `eventId`, `telemetryId` |
| Version        | `version`, `checksum`, `hash`                               |
| Mock artifacts | `_isServerTimestamp`                                        |

### Not Allowed (must match)

- Claim ordering (by statement hash)
- Evidence ordering (alphabetical by fileName)
- Graph edges
- Confidence scores
- Citations
- Findings
- Conclusions
- Synthesis structure
- Evidence quality
- Domain classifications

The replay **must** fail if any substantive output changes.

---

## No-Duplicate Verification

In addition to cross-run identity, replay certifies that each run
produces exactly one copy of each logical entity:

- claims are not duplicated within a run
- artifacts are not duplicated within a run
- graph edges are not duplicated within a run
- timeline events are not duplicated within a run
- export manifests are stable across runs

---

## Debugging Guide

### Replay Certification Failed

If the certification reports differences:

1. **Check the section label** — the diff output shows which section
   (artifacts, timeline, claims, etc.) contains the mismatch.

2. **Inspect the diff lines** — each diff includes `path`, `reason`,
   `actual` (run 2) and `expected` (run 1):
   ```
   claims[3].confidence
     Expected: 0.91
     Actual:   0.88
   ```

3. **Common causes**:
   - **Non-deterministic ID generation** — if a module generates IDs
     using `Date.now()`, `crypto.randomUUID()`, or similar, it must be
     mocked or made deterministic.
   - **Collection ordering** — Firestore queries with no explicit
     `orderBy` may return documents in an unstable order. The replay
     mock returns docs in insertion order, but any change in the
     pipeline's write order will surface as a diff.
   - **Leaked state** — if a module holds a singleton cache or
     registry that is not cleared by `resetRuntime()`, Run 2 will
     observe state from Run 1.
   - **Clock-dependent logic** — `Date.now()`, `new Date()`, and
     `serverTimestamp()` produce different values on each call.
     The replay normalizer strips timestamps, but logic that selects
     different branches based on the current time is non-deterministic.

4. **Isolate the section** — temporarily comment out all sections
   except the failing one to narrow the cause.

5. **Add diagnostic output** — insert `console.log(JSON.stringify(...))`
   before normalization to inspect raw outputs.

---

## CI Integration

Replay certification runs as part of `verify:demo`:

```
Golden Investigation Certification
         ↓
  Replay Certification         ←  HERE
         ↓
  Recovery Inventory Audit
```

It does **not** run in `verify:fast` or `verify:full` unless explicitly
requested via `npm run test:replay`.

### Required Commands

```bash
# Run golden investigation
npm run test:golden

# Run replay certification
npm run test:replay

# Run full demo verification (includes both)
npm run verify:demo
```

---

## Constitutional Rationale

Replayability is a foundational property of any trustworthy investigation
system:

1. **Auditability** — an investigation result must be reproducible on
   demand. Without replay, a result could be an artifact of a particular
   moment in time rather than a property of the evidence.

2. **Defensibility** — if two analysts run the same investigation on
   the same evidence and get different results, neither result can be
   trusted. Replay certification prohibits this.

3. **Regression prevention** — a code change that silently alters the
   output of an existing investigation is a regression. The replay
   certification catches these changes automatically.

4. **Scientific method** — reproducibility is the cornerstone of the
   scientific method. SHERLOCK's investigative outputs must meet the
   same standard as any experimental result.

---

## File Location

| Path | Purpose |
|------|---------|
| `tests/golden/goldenReplay.test.js` | Replay runner |
| `jest.config.cjs` | Jest config for root-level test resolution |
| `functions/package.json` | `test:replay` npm script |
| `tools/verification/stages.mjs` | `verify:demo` stage definition |
| `docs/REPLAY_CERTIFICATION.md` | This document |
