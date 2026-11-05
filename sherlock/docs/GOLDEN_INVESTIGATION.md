# Golden Investigation Certification

## Purpose

The golden investigation is SHERLOCK's constitutional reference case. It
certifies that the investigation pipeline continues to produce correct,
deterministic results after code changes.

This is not a unit test. It is an engineering certification that exercises
the complete evidence pipeline from ingestion through conclusion using a
canonical dataset.

## Directory Layout

```
test-data/golden-investigation/
  case/
    case-data.json           Case metadata (stable IDs, timestamps)
  evidence/
    email.txt                Simulated email correspondence
    notes.txt                Investigator's notes
    report-digest.txt        Sprint completion report
    meeting-notes.txt        Sprint kickoff meeting notes
    photo.png                Minimal valid PNG (1×1 transparent)
    invoice-reference.txt    Invoice reference document
  expected/
    artifacts.json           Canonical artifact inventory
    timeline.json            Canonical timeline events
    evidence-graph.json      Canonical evidence association graph
    claims.json              Canonical generated claims
    synthesis.json           Canonical investigation synthesis
    export-manifest.json     Canonical export manifest
```

## Execution

```bash
npm run test:golden
```

This runs the golden investigation certification tests using Node's built-in
test runner. The tests:

1. Load the canonical evidence files
2. Compute deterministic properties (checksums, classifications)
3. Derive expected pipeline outputs (inventory, timeline, claims, etc.)
4. Compare derived outputs against the version-controlled expected artifacts
5. Report any differences with path-level precision

## Normalization Rules

Before comparison, volatile fields are stripped from both sides:

- IDs (`id`, `_id`, `docId`, `eventId`, etc.)
- Timestamps (`createdAt`, `updatedAt`, `ts`, `timestamp`, etc.)
- Runtime values (`duration`, `runtime`, `version`)
- User/project identifiers (`uid`, `userId`, `ownerId`, `projectId`)
- Cryptographic hashes (`checksum`, `hash`)

This ensures comparisons focus on semantic content rather than
non-deterministic metadata.

## Updating Expectations

Expected outputs are version-controlled and must never be silently updated.

To regenerate expected outputs after an intentional architectural change:

```bash
GOLDEN_RECORD=1 npm run test:golden
```

This overwrites the expected output files in `test-data/golden-investigation/expected/`.
After recording, run the verification mode to confirm the new expectations pass:

```bash
npm run test:golden
```

## When Expectations May Legitimately Change

Expected outputs should only change when:

- A deliberate architectural decision changes the pipeline's output format
- New evidence types or classifications are added to the canonical dataset
- The comparison or normalization strategy is improved

**Do not update expectations to hide regressions.** If a change breaks the
golden investigation, the change should be fixed — not the baseline.

## Regression Review Process

When the golden investigation fails:

1. Determine which section(s) differ (artifacts, timeline, claims, etc.)
2. Investigate whether the change is intentional or a regression
3. If intentional: document the architectural decision, update expectations
   via `GOLDEN_RECORD=1`, and commit the updated expectations alongside
   the code change
4. If a regression: fix the code, do not update expectations

## Verification Integration

The golden investigation is a required stage in `verify:demo`:

```
verify:fast   — Fast model tests only (no golden investigation)
verify:full   — Full suite including Firestore rules and Playwright
verify:demo   — Everything in full + golden investigation + smoke tests
```

It is also executed in CI on every push/PR to `main` as part of
the `frontend-verification` job.

## Dataset Design

The canonical case — "Project Delivery Verification" — is a realistic but
compact dispute scenario:

- A contractor (Alex Chen) claims completion of Sprint 12 deliverables
- The reviewer (Sarah Jones) has questions about deployment documentation
- Six evidence items cover correspondence, reports, meetings, and records

The dataset is:
- **Small**: ~5 KB total, 6 files
- **Human-readable**: plain text with structured content
- **Public-safe**: fictional characters, no copyrighted or sensitive material
- **Version-controlled**: checked into the repository as flat files
- **Self-contained**: no external network dependencies

## Exit Codes

- `0`: All sections match — certification passed
- `1`: One or more differences detected — certification failed

## Sample Success Output

```
✔ golden investigation: load case data
✔ golden investigation: load evidence files
✔ golden investigation: evidence checksums are deterministic
✔ golden investigation: artifact classification
✔ golden investigation: full pipeline deterministic
✔ golden investigation: compare against expected outputs
✔ golden investigation: pipeline output structure
✔ golden investigation: all evidence files have checksums
```

## Sample Failure Output

```
┌─────────────────────────────────────────────┐
│        GOLDEN INVESTIGATION FAILED          │
└─────────────────────────────────────────────┘

  claims:
    2 difference(s)
      claims[0].confidence: value mismatch (expected 0.91, got 0.85)
      claims[2].supportingEvidence: array length (expected 2, got 1)

  synthesis:
    1 difference(s)
      synthesis.keyFindings.length: array length (expected 5, got 3)

  3 total difference(s) detected.
```
