# Controlled scanResults Migration

## Status

`artifacts` is the sole canonical recovered-evidence model. `scanResults` is a
read-only historical compatibility surface plus an explicitly scoped cleanup
surface for the backend. No production `scanResults`
document is deleted or automatically backfilled by this migration.

## Dependency Inventory and Migration Matrix

| Dependency | Previous behavior | Migration action | Classification |
|---|---|---|---|
| Ordinary text ingestion | Wrote only `scanResults` | Writes canonical `{sourceId}_source` artifact only | Critical production |
| Archive ingestion | Wrote artifacts and a source scan result | Writes canonical child artifacts, or a source artifact when the archive has no children | Critical production |
| Chronos mapper | Used all artifacts or all scan results | Selects artifacts per source and adds only legacy-only scan sources | Critical production |
| Chronos summaries | Used all artifacts or all scan results | Uses the same per-source selection contract | Critical production |
| Ask Sherlock search | Artifact metadata plus scan source payloads | Hydrates artifact content first; searches only legacy-only scans | Critical production |
| Investigation dispatch | Loaded extracted content from scan result | Uses source artifacts first; legacy scan only if no source artifact exists | Critical production |
| Mission Control / Pocket Watch / Chronos | Switched globally when any artifact existed | Adds scan records only for sources with no canonical artifact | Critical production |
| Chambers preview | Could use scan content when artifact preview was absent | Artifact preview/payload remains first; historical fallback retained | Compatibility |
| Source deletion | Deletes source artifacts and keyed scan result | Retained for explicitly requested scoped deletion | Compatibility cleanup |
| Workspace/user reset | Traverses artifacts and scan results | Retained for explicitly requested scoped deletion | Compatibility cleanup |
| Firestore rules | Owner read, backend write | Retained for historical access; no client write added | Security compatibility |
| `migrateConversationContent.js` | Updates a named historical scan result | Retained as an operator-only historical helper | Historical migration |
| Nested `artifact.scanResults` parser fields | Reads older artifact shapes | Retained after canonical top-level fields | Shape compatibility |
| Historical milestone references | Describe then-current behavior | Preserved as history | Documentation |

Hosted `public/src/` files mirror the corresponding `src/` implementation and
are not independent dependencies.

## Canonical Artifact Fields

Every new ordinary text source now produces an artifact with immutable
`uid`/`caseId`/`projectId`/`sourceId`, deterministic ID `{sourceId}_source`,
type/provider and file metadata, Storage provenance, timestamps, checksum,
character count, preview, and extracted content under the existing inline or
externalized artifact payload contract.

Conversation and mixed-file artifacts already carry the corresponding identity,
provenance, preview, checksum, temporal, and payload fields. No new collection
or duplicate metadata layer was introduced.

## Deterministic Dual Read

For each subsystem:

1. Read canonical artifacts.
2. Build the set of source IDs represented by those artifacts.
3. Ignore any scan result for a represented source.
4. Add a scan result only when its source has no artifact.
5. Record the compatibility source IDs and subsystem.

This preserves scan-only historical projects and mixed repositories without
allowing `scanResults` to override or duplicate canonical evidence.

Compatibility use is recorded under:

```text
users/{uid}/projects/{projectId}/state/scanResultsCompatibility
users/{uid}/projects/{projectId}/state/scanResultsCompatibility/subsystems/{subsystem}
```

Telemetry failure never blocks evidence retrieval.

## Writes and Cleanup

Production ingestion no longer creates or enriches `scanResults`. Every newly
processed source is represented by canonical artifacts. Archive imports use
their conversation or mixed-file artifacts and create a source artifact only
when no child artifact exists, avoiding aggregate/child content duplication.

Source deletion and full reset continue to delete the matching compatibility
record because those are explicit user-requested destructive workflows. The
migration itself never scans production for deletion and never removes
historical compatibility records.

## Retirement Requirements

Compatibility may be removed only after every machine and review gate in
`./SCANRESULTS_RETIREMENT_READINESS.md` passes. That includes a 90-day
observation window, zero Version 1 hits, classified historical sources,
validated recovery tooling, retired callers and cleanup dependencies, a
separate security review, and administrator approval.
