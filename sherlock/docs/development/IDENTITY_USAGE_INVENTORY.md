# SHERLOCK Active Identifier Usage Inventory

This is the implementation-oriented companion to
`../architecture/IDENTITY_RELATIONSHIPS.md`. Line references identify the audited implementation
at the relationship-contract milestone and may move in later edits.

| Identifier | Representative file/line | Collection/path or context | Creator / writer | Reader | Required / duplicated / derived | Client trust and parent validation |
|---|---|---|---|---|---|---|
| `uid` / `userId` | `firestore.rules:18`; `functions/identityRelationships.js:12` | `users/{uid}`, jobs, investigation owner | Firebase Auth is authoritative; profile client and backend records duplicate it | Rules and Admin SDK validators | Required ownership identity; duplicated for queryability | Never trust client owner input; compare with `request.auth.uid` |
| `caseId` | `src/dashboardSync.js:288`; `firestore.rules:79` | `users/{uid}/cases/{caseId}` and relationship fields | Browser allocates case document ID in atomic batch | Navigation, sources, callables, cleanup | Required v1; user-facing; duplicated on project/source/investigation | Version 1 rules/backend validate same-ID project parent |
| `projectId` | `src/dashboardSync.js:275`; `src/uploader.js:54` | `users/{uid}/projects/{projectId}` | Same atomic batch as case | All project listeners, ingestion, search, cleanup | Required v1 persistence identity; equals `caseId` | Client supplies selector; rules/backend verify owner/case parent |
| `sourceId` | `src/uploader.js:57`; `functions/index.js:1107` | `.../sources/{sourceId}` | Browser auto/document ID | Ingestion, artifacts, Chronos, delete, investigation scope | Required within project; duplicated in derived records | Source creation checks parent/case; callable deletion re-reads source |
| `artifactId` | `functions/ingestion/artifactWriter.js:58`; `functions/index.js:329` | `.../artifacts/{artifactId}` | Backend deterministic identity | Chambers, Chronos, search, investigations | Canonical evidence ID; copied into investigation snapshot scope | Backend-derived; client cannot write |
| `investigationId` | `functions/dispatchAgents.js:8`; `functions/telemetryMirror.js:58` | `investigations/{investigationId}` | Automatic source pipeline or Ask Sherlock backend | Agents, synthesis, client listener | Required aggregate identity; not an ownership source by itself | Backend verifies immutable owner/case/project binding |

## Active Relationship Decisions by Call Site

| File/line | Decision |
|---|---|
| `src/dashboardSync.js:288` | Case and project parent are created atomically with one ID. |
| `src/app.js:104-108` | Upload state receives the resolved active `projectId`; it is not inferred independently. |
| `src/dashboardSync.js:2116` | Ask Sherlock sends active case/project selectors for backend verification. |
| `firestore.rules:221-249` | Standalone/mismatched parents and wrong-case sources are denied. |
| `firestore.rules:307` | A queued job requires an owned existing project and source. |
| `functions/identityRelationships.js:12-99` | Admin SDK relationship and source validation; exact legacy fallback only. |
| `functions/telemetryMirror.js:58` | Existing investigation bindings cannot be reassigned; new records require a case. |
| `functions/chronosMapper.js:411-414` | Automatic investigation dispatch carries the source's case and project. |
| `functions/index.js:164-175` | Ask Sherlock verifies case/project and any supplied investigation before retrieval. |
| `functions/index.js:1107` | Source deletion verifies owner/case/project/source before inventory or mutation. |
| `functions/userDataManager.js:170-331` | Source/reset deletion remains project-scoped and removes the paired relationship on reset. |

## Former Ambiguities Resolved

- `caseId` and `projectId` are equal for schema version 1 but have different
  semantic roles; code does not treat arbitrary values as interchangeable.
- `projectId` is resolved from the stored case during restoration, not inferred
  from display state.
- Parent existence is required for all new source/job writes.
- Investigation ownership is insufficient by itself; owner/case/project must
  match for relationship-aware calls.
- Jobs and deletion queries include project scope, preventing same-user
  cross-case traversal.
- Historical cases without relationship fields use only the explicit
  `project_sherlock_live` fallback. Multiple possible mappings are not guessed.
