# SHERLOCK Identity Relationship Contract

This contract defines identity, ownership, lifecycle, and compatibility across
the UI, Firestore, Cloud Storage, Admin SDK functions, and cleanup.

## Canonical Relationship

For schema version 1:

```text
authenticated user
  -> many cases
      -> exactly one project namespace per case
          -> many sources and artifacts
          -> derived Chronos and workspace state
          -> many investigations
```

- `caseId` is the user-facing identity.
- `projectId` is the persistence namespace identity.
- For version 1, `projectId == caseId`.
- One project cannot belong to multiple cases, and one case cannot be
  reassigned to another project.
- A version 1 project parent is required.
- A case/project pair is created atomically. Neither half is valid alone.
- A case can exist without evidence, but not without its relationship parent.
- A project cannot be created without its paired case.

## Required Schemas

### Case: `users/{uid}/cases/{caseId}`

```text
name
owner
status
projectId
createdAt
updatedAt
schemaVersion: 1
```

`owner`, `projectId`, `createdAt`, and `schemaVersion` are immutable.

### Project parent: `users/{uid}/projects/{projectId}`

```text
ownerId
caseId
projectId
status
createdAt
updatedAt
schemaVersion: 1
```

The parent is an immutable relationship anchor. Derived project data remains in
its subcollections. The client may create the parent only in the same atomic
batch as its case; later relationship writes are backend-controlled.

### Investigation: `investigations/{investigationId}`

New investigations bind:

```text
investigationId
userId
ownerId
caseId
projectId
sourceIds
artifactIds
status
createdAt
updatedAt
schemaVersion: 1
```

The owner/case/project tuple is immutable. `sourceIds` and `artifactIds`
describe the evidence scope at creation. Investigation evidence documents are
snapshots and may outlive source deletion only when retained deliberately;
the current source-deletion flow removes the deterministic source
investigation. Workspace reset removes every investigation owned by the
case/project pair.

## Identifier Authority

| Context | Authority |
|---|---|
| Authentication and ownership | `request.auth.uid`; never a client owner field |
| UI navigation and active workspace | `caseId` |
| Evidence persistence path | `projectId`, resolved from the case relationship |
| Relationship anchor | immutable project parent plus paired case |
| Source | `sourceId` within owner/project, with matching source `caseId` |
| Artifact | `artifactId` within owner/project |
| Investigation | `investigationId` plus immutable owner/case/project fields |
| Cleanup | verified owner/case/project tuple; source cleanup also verifies `sourceId` |
| Historical compatibility | explicit legacy project constant only |

Client-supplied IDs select a resource; they never establish ownership. Admin SDK
handlers resolve the case/project pair and verify source or investigation scope
before reading, writing, or deleting.

## Creation Lifecycle and Failure Behavior

1. Firebase Authentication supplies `uid`.
2. The profile heartbeat creates or updates the user profile.
3. The browser allocates one ID and atomically creates the case and project
   parent with that ID.
4. Upload bytes are written below that project namespace.
5. The source record is created with the paired `caseId`.
6. A queued job may be created only after both project and source exist.
7. Ingestion creates artifacts and derived Chronos data in the same project.
8. Automatic and Ask Sherlock investigations bind the verified tuple and
   evidence scope.

Atomic creation prevents a half-created relationship. A failed upload may leave
an unused empty case/project pair, which is safe and can be reset. Job retries
use independent job IDs while source identity remains stable. A mismatched or
missing relationship fails closed rather than creating or repairing records.

Cloud Storage authorization is owner/path-scoped. The following Firestore
source write must match the version 1 case/project parent; a failed Firestore
intake cannot enter processing and its owner-scoped Storage object is cleanup
eligible.

## Read and Query Contract

| Surface | Query root and scope |
|---|---|
| Mission Control jobs | top-level `jobs`, filtered by authenticated `uid` and active `projectId` |
| Sources, Chronos, Pocket Watch, workspace state | authenticated user's active project path |
| Chambers/artifact preview | active project `artifacts`; `scanResults` is consulted only for legacy-only sources or missing historical previews |
| Agent terminal | active project `agentTelemetry` |
| Ask Sherlock retrieval | backend verifies owner/case/project, then searches that project only |
| Investigation and synthesis | investigation ID after immutable owner/case/project verification |

Project parent existence is required for new source and job writes. Owner reads
remain path-scoped so historical descendants can still be inspected.

## Deletion Graph

Source deletion verifies owner, case, project, and source, then removes:

- source record and Storage prefix;
- source artifacts;
- compatibility scan result;
- source signals and source-linked timeline events;
- project-scoped queued/processing jobs for that source;
- the deterministic source investigation and its descendants.

Project aggregates such as buckets and sessions are derived and may be rebuilt
after source removal. They must not be treated as evidence.

Workspace reset is case/project-scoped. It removes:

- sources, artifacts, `scanResults`, Chronos and state descendants;
- only jobs with the same `uid` and `projectId`;
- investigations with the same `userId` and `projectId`;
- the project Storage prefix;
- the verified case record and version 1 project parent.

It must not traverse another case's project. Case deletion is implemented by
this reset flow; direct client case deletion is denied to prevent orphans.

## Historical Compatibility

Schema version 0 consists of case records without `projectId` or
`schemaVersion`, whose data may live under `project_sherlock_live` without a
parent project document.

- These records remain path-readable.
- Their case metadata may be updated only without changing its legacy shape.
- Backend relationship resolution accepts only the exact
  `project_sherlock_live` fallback for such a case.
- No project parent is fabricated and no one-to-one mapping is guessed.
- A legacy workspace with several case records is inherently ambiguous.
  Preserve it until an operator-reviewed backfill can identify a deterministic
  mapping; otherwise quarantine it from automatic migration.
- All newly created data uses version 1. There is no broad production backfill
  in this milestone.

## Versioning and Future Migration

Relationship-critical case, project, and investigation records use integer
`schemaVersion: 1`. Sources continue to carry `caseId`; artifacts inherit source
and project scope. A future version must be migrated atomically across rules,
callables, cleanup, tests, and documentation.

The controlled `scanResults` migration uses the already resolved case/project
relationship. Artifacts are authoritative per source; scan-only historical
sources retain deterministic fallback without guessed identities or backfill.
