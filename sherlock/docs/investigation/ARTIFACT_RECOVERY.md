# Artifact Recovery

## Canonical boundary

Canonical evidence remains at
`users/{uid}/projects/{projectId}/artifacts/{artifactId}`. Recovery inventory
records are rebuildable projections at `recoveryArtifacts/{recoveryId}`. They
retain `sourceId`, canonical artifact ID/path, conversation ID/title, inclusive
zero-based message range, hashes, estimated date, origin, confidence, and a
bounded preview. Recovery never writes `scanResults`.

The reserved `recoveryArtifactEdits/{recoveryId}` overlay is separate from
canonical recovery data. The query/preview layer merges an existing overlay,
but version 1 keeps client overlay reads and writes denied until an editing
interface and strict validator ship together.

## Query contract

`queryRecoveryInventory` requires authenticated ownership and a valid Version 1
`caseId == projectId` relationship.

```js
{
  caseId,
  projectId,
  category,
  projectLabel,
  origin,
  duplicate,       // all | exact | unique
  revision,        // all | grouped | ungrouped
  confidence,      // all | high | medium | low
  unclassified,
  search,
  sort,            // newest | oldest | title | category | confidence | recovered
  pageSize,        // default 25, maximum 50
  cursor
}
```

The response contains `items`, `nextCursor`, `hasMore`, `appliedFilters`,
`totalEstimateOrSummary`, `queryVersion`, and `scanCount`. A page scans at most
500 ordered records and returns no more than 50 list projections. Cursors are
versioned opaque values and invalid cursors fail closed.

Search is deterministic metadata search over normalized title, category,
project metadata, origin, source conversation title, classification signals,
and the bounded recovery preview. It is not full-body or semantic search.

## Preview and source inspection

`getRecoveryArtifact` lazily reads one recovery record and one optional overlay.
`includeSource: true` additionally reads the canonical artifact/payload and
returns only the selected message range plus one surrounding message on each
side, capped to 4,000 characters per message. Missing canonical evidence is
reported explicitly and never falls back silently to `scanResults`.

Duplicate and revision records remain visible. Exact duplicates point to the
first deterministic representative. Revision groups retain every version and
show estimated order. No preferred version is inferred.

## Backfill lifecycle

The protected `runRecoveryBackfill` callable creates or resumes:

```text
users/{uid}/projects/{projectId}/recoveryJobs/artifactRecoveryBackfill
```

Lifecycle:

```text
queued -> running -> queued
                  -> complete
                  -> complete_with_warnings
failed | timed_out -> running (bounded retry)
any non-terminal -> cancelled
```

Each invocation:

- transactionally claims a four-minute lease
- rejects a duplicate live worker
- processes 75 canonical artifact records ordered by document ID
- checkpoints the last canonical artifact ID
- replaces deterministic recovery records for each processed artifact
- continues past bounded per-record classification warnings
- refreshes project duplicate/revision groups and the persisted summary
- releases the lease into `queued` or a terminal state

The maximum attempt count is three. Browser closure cannot erase progress; a
later invocation resumes at the persisted cursor. Duplicate delivery cannot
produce duplicate recovery IDs or double-count the persisted summary.

No model provider call occurs during classification, reconstruction, grouping,
backfill, query, preview, or source inspection. All behavior is deterministic,
so retries add no provider cost.

## Interface

The existing SHERLOCK navigation contains an `Archive` entry. The interface
provides:

- persisted recovery headline and category summary
- truthful job lifecycle and count progress
- combinable filters and bounded metadata search
- six supported sorts
- cursor pagination
- compact source-backed rows
- lazy accessible preview sheet
- canonical surrounding-context inspection
- explicit duplicate/revision relationships
- unclassified-only review
- accurate empty/error states

Presentation filters, page number, selected artifact, and preview intent are
stored per user/project in local storage. Inventory, summary, preview, source,
and job state always reload from persistence.

## Performance limits

- Initial interface: one callable page (at most 501 backend reads), one summary
  document within that call, and one job-document listener.
- Next page: same bounded callable scan; no collection listener.
- Preview: recovery record plus optional overlay.
- Source inspection: preview reads plus one canonical artifact/payload.
- Backfill: 75 canonical artifacts per invocation.
- Project grouping: capped at 10,000 recovery records.
- Recovery preview: 4,000 characters.
- No row listener, polling timer, or `renderAll()` integration.

## Cleanup and security

Source deletion removes matching recovery records, refreshes the summary, and
invalidates the aggregate recovery job. Workspace Reset removes recovery
records, reserved overlays, jobs, and state while preserving sibling cases
through the existing relationship validation.

Recovery records, summaries, and jobs are owner-readable and backend-write-only.
Edit overlays remain default denied. All callables independently revalidate
authentication, case ownership, project relationship, and Version 1 identity.

## Known limitations

- Metadata search is bounded rather than exhaustive full-text search.
- A page may scan more records than it returns when filters are selective.
- The 10,000-record project grouping cap is explicit and reported as truncated.
- Deterministic classification intentionally leaves uncertain material
  unclassified.
- Revision similarity is conservative and can miss renamed rewrites.

## Reconstruction and export

Artifact Preview and bulk export share the canonical reconstruction pipeline.
Recovery records identify source spans; reconstructed Markdown remains a
derived deliverable and never replaces evidence. Selected, filtered, and
complete inventory exports are documented in `../operations/ARCHIVE_EXPORT.md`.
