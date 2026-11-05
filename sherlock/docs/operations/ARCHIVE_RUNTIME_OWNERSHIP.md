# Archive Runtime Ownership and Metric Lineage

## Authority boundaries

Archive exposes three independent objects. Their values must never be mixed:

| Owner | Firestore path | Purpose |
| --- | --- | --- |
| Published canonical inventory | `users/{uid}/projects/{projectId}/state/artifactRecoveryInventory` and `recoveryArtifacts/*` | Artifact totals, exhaustive categories, duplicate relationships, revision groups, inventory cards |
| Recovery backfill job | `users/{uid}/projects/{projectId}/recoveryJobs/artifactRecoveryBackfill` | Raw artifact records examined, skipped raw records, processing warnings, lifecycle/checkpoint |
| Archive export job | `users/{uid}/projects/{projectId}/recoveryJobs/artifactArchiveExport` | Reconstruction documents processed/packaged, reconstruction warnings, archive bytes, download readiness |

Duplicate and revision values describe relationships among canonical inventory
items. They are not categories and must not be added to category totals.

## Displayed metric lineage

| Displayed value | UI binding | View model | Repository/backend read | Firestore source | Runtime producer | Stage |
| --- | --- | --- | --- | --- | --- | --- |
| Headline recovered | `artifactInventory.render` | `canonicalInventoryMetrics.total` | `queryRecoveryInventory` | `state/artifactRecoveryInventory.total` | `refreshProjectRecoveryGroups` | Published canonical inventory |
| Category cards | `summaryHtml` | `canonicalInventoryMetrics.byType` | `queryRecoveryInventory` | `state/artifactRecoveryInventory.byType` | `summarizeRecoveryItems` | Classification/canonical inventory |
| Exact duplicate relationships | `summaryHtml` relationship card | `summary.exactDuplicates` | `queryRecoveryInventory` | `state/artifactRecoveryInventory.exactDuplicates` | `groupRecoveryItems` / `summarizeRecoveryItems` | Duplicate resolution |
| Revision groups | `summaryHtml` relationship card | `summary.revisionGroups` | `queryRecoveryInventory` | `state/artifactRecoveryInventory.revisionGroups` | `groupRecoveryItems` / `summarizeRecoveryItems` | Revision grouping |
| Inventory cards | `listHtml` | `result.items` | `queryRecoveryInventory` | `recoveryArtifacts/*` | `replaceRecoveryItemsForArtifact`, then grouping | Canonical inventory |
| Result count on current page | `inventory-results-meta` | `result.items.length` | `queryRecoveryInventory` | Current bounded query result | Query layer | Inventory browsing |
| Bounded records examined by query | `inventory-results-meta` | `result.scanCount` | `queryRecoveryInventory` | Current bounded query scan | Query layer | Inventory browsing |
| Raw records examined | `progressHtml` | `recoveryJobPresentation.recordsExamined` | direct listener | backfill job `processedCount` | `processBackfillBatch` | Recovery detection/backfill |
| Raw records without recoverable work | `progressHtml` | `recoveryJobPresentation.skippedRecords` | direct listener | backfill job `skippedCount` | `processBackfillBatch` | Recovery detection/backfill |
| Recovery processing warnings | `progressHtml` | `recoveryJobPresentation.warnings` | direct listener | backfill job `warningCount` | `processBackfillBatch` | Recovery detection/backfill |
| Export documents processed | `exportHtml` | `exportJobPresentation.processedDocuments` | direct listener | export job `processedCount` | `processExportBatch` | Reconstruction |
| Export documents packaged | `exportHtml` | `exportJobPresentation.exportedDocuments` | direct listener | export job `exportedCount` | `packageArchive` | Export packaging |
| Export warnings | `exportHtml` | `exportJobPresentation.warnings` | direct listener | export job `warningCount` | reconstruction/export | Reconstruction |
| Archive size | `exportHtml` | `exportJobPresentation.archiveBytes` | direct listener | export job `archiveBytes` | `packageArchive` | Export packaging |

## Runtime-state ownership

Recovery backfill is the only producer of its job states:

```text
running / preparing_recovery
running / examining_archive
queued / waiting_for_next_batch
complete[_with_warnings] / recovery_complete
failed | timed_out | cancelled
```

`queued` is an inactive checkpoint between client-driven batches. It must never
be rendered with the present-tense “Examining archive” label.

Archive export independently owns:

```text
running / preparing_archive
queued / reconstructing_documents
running / generating_metadata
running / packaging_archive
complete[_with_warnings] / archive_complete
failed | timed_out | cancelled
```

## Pipeline ownership

```text
Uploaded source
  -> artifacts/*                         raw canonical evidence
  -> recovery backfill job               raw-record progress only
  -> recovery detection                  candidate extraction per artifact
  -> recoveryArtifacts/*                 canonical recovered work records
  -> revision/duplicate grouping         relationships on canonical records
  -> artifactRecoveryInventory           published totals and categories
  -> archive export job                  reconstruction/packaging progress
  -> Storage SHERLOCK-Archive.zip         downloadable result
```

During a multi-batch rebuild, grouping may operate on working records, but the
published `artifactRecoveryInventory` summary is updated only at terminal
completion. While the job is `running` or `queued`, inventory queries return
that last published summary with `inventoryUpdating: true` and do not expose
working cards. The last complete inventory therefore remains the UI authority
until the replacement is ready.

## Production investigation: 2026-07-18

The reported `2968 recovered` came from
`artifactRecoveryBackfill.recoveredCount`. Code tracing proves that the field
was copied from `summary.total` after the previous 75-artifact batch. It was not
chunk telemetry, reconstruction attempts, or a cumulative event counter. It
was a stale snapshot of a transitional recovery collection incorrectly stored
and displayed as job telemetry.

The reported headline `54` came from an earlier
`artifactRecoveryInventory.total` snapshot held in the inventory query result.
The UI did not subscribe the headline to job state, so it remained 54 while the
job listener advanced independently. The visible category subset summed to 53;
the UI placed one exact-duplicate relationship beside categories, making the
display appear to total 54 while hiding other real category types.

At read-only inspection time, production had an active backfill at 675 raw
records examined, a last-published summary of 2,968, and 7,170 working
`recoveryArtifacts` documents mid-batch. This confirms three different
pipeline moments were visible simultaneously; it does not make the working
document count an authoritative published total.

## “CONFLICT DETECTED”

The global mission badge was production code in `dashboardSync.js`. It searched
the text of the last 200 telemetry/thought messages for the word
`contradiction`. It did not compare Archive datasets and did not represent
current structured contradiction state. Historical prose could therefore hold
the badge active indefinitely.

Mission status now reports only workspace processing (`PROCESSING`, `STABLE`,
or `IDLE`). Structured contradictions remain owned and rendered by the
investigation workspace/drawer rather than inferred from telemetry strings.

## Live progress and reconstruction continuation

Recovery checkpoints persist `totalRecords`, `processedCount`, `currentBatch`,
`totalBatches`, `continuationState`, `heartbeatAt`, skipped records, and warning
counts after each bounded batch. The existing Firestore job listener restores
these values after refresh. They remain operational telemetry and never replace
the published canonical inventory.

Archive export uses a 50-artifact worker batch. The former value `500` was a
hard product ceiling in `MAX_EXPORT_ITEMS`, the processed-count guard, the
manifest item query limit, and the frontend product copy. That ceiling has been
removed from full-case exports. A separate 500-ID validation bound remains only
for the non-product selected-mode parser; paid exports reject selected mode.

Each export checkpoint stores its deterministic document-ID cursor, totals,
batch state, heartbeat, warning categories, and lease. The browser requests the
next batch immediately, while `scheduledArchiveExportContinuation` resumes
queued work independently of browser state. Item documents use the recovery ID,
so a retry overwrites the same result instead of creating a duplicate.

## Structured integrity comparisons

Working recovery totals are never compared with the published inventory.
Conflicts are evaluated only at matching terminal lifecycle points:

- canonical inventory `total` equals the sum of every canonical category;
- export `processedCount` equals `exportedCount + skippedCount`;
- terminal `exportedCount` equals `packagedCount`;
- terminal `packagedCount` equals `manifestCount`.

Historical telemetry prose is not an integrity input.

## Export warning taxonomy

The export job persists and displays warning-code counts. Duplicate notices are
informational; fragment, confidence, formatting, and unavailable-source
warnings are recoverable; reconstruction exceptions are artifact-level
failures; terminal worker/package exceptions are job-level failures.
