# SHERLOCK Firestore Data Model

Recovery Ticket delivery ownership is stored under
`users/{uid}/exportTicketLedgers/{caseId}` with permanent `runs`,
`artifactDeliveries`, and temporary `artifactReservations` subcollections.
These relationship records do not mutate canonical `recoveryArtifacts`.

Recovery Export payment and entitlement collections are documented in
[`PAYMENT_ENTITLEMENTS.md`](../development/PAYMENT_ENTITLEMENTS.md). Entitlements are
user-scoped, backend-written, case-bound purchase records; they are not feature
tiers and do not grant time-window access.

`sourceSignals/{sourceId}` is the live ingestion Chronos boundary. Its authoritative states are `queued`, `building`, `complete`, `complete_with_warnings`, `failed`, `timed_out`, and `cancelled`, guarded by an attempt number. It does not replace jobs, sources, or canonical artifacts. See `../lifecycle/CHRONOS_LIFECYCLE.md`.

`investigations/{investigationId}` is the owner/case/project-scoped investigation
authority. Its `plans`, `assignments`, `tasks`, `findings`, `decisions`, `evidence`,
`telemetry`, and `synthesis` subcollections remain the existing execution model.
Investigation evidence contains bounded working excerpts plus canonical artifact and
source references; it does not become a canonical evidence store. See
`../investigation/INVESTIGATION_WORKSPACE.md`.

This document describes the persisted model implemented by the current codebase.
It distinguishes user-facing concepts from physical Firestore paths and records
which data is canonical, derived, internal, or retained for compatibility.
`../operations/SECURITY_ACCESS.md` remains authoritative for client permissions.

## Vocabulary

| Term | Meaning |
|---|---|
| Case | The user-visible reconstruction context. A case record stores its identity and presentation metadata. |
| Project | The persistent namespace below a user. The current frontend normally uses one project namespace for case data; code does not currently require a project document to exist. |
| Source | One uploaded file and its immutable intake metadata. The file bytes live in Cloud Storage. |
| Artifact | The canonical normalized evidence unit recovered from a source. |
| Evidence class | A deterministic classification on an artifact: primary, secondary, or system. It is not a separate project collection. |
| Investigation evidence | A bounded snapshot or evidence window copied into an investigation. It is not the canonical artifact. |
| Chronos data | Deterministic cognition derived from artifacts: timeline/bucket/signal/narrative outputs, plus the population layer (nouns, ERIE state) and the temporal summary hierarchy. |
| Noun summary | A materialized noun record with occurrence/evidence counts and independent SUM and NOVEL scores. |
| ERIE state | Deterministic epistemic state derived from canonical evidence: events, projections (known / known_unknown / conflicted), dependencies, targets, criteria, commitments. |
| Temporal summary | A persistent DAY/WEEK/MONTH/YEAR compression of populated history with downward provenance. |
| WATSON generation | An immutable append-only premium report run; `generationId == reportId == exportId`. |
| Workspace state | A frontend projection assembled from snapshots. Most of it is not persisted as one document. |

## Persisted Firestore Inventory

“Owner” identifies the subsystem responsible for the record, not Firestore
Security Rules write authority. Backend-owned paths are written with the Admin
SDK.

| Path | Purpose | Created/written by | Read by | Classification | Lifecycle and removal contract |
|---|---|---|---|---|---|
| `users/{uid}` | Identity profile, heartbeat, tier, reset audit | Client profile heartbeat; workspace-reset backend | Client and reset backend | Canonical identity | Retain while the account exists. Client fields and backend fields have separate authority. |
| `users/{uid}/cases/{caseId}` | User-visible case identity and immutable project relationship | Atomic client relationship batch | Client and relationship validators | Canonical product record | Version 1 requires `projectId == caseId` and `schemaVersion: 1`; reset deletes the paired record. |
| `users/{uid}/projects/{projectId}` | Immutable ownership and case relationship parent plus descendant namespace | Atomic client relationship batch | Rules, callables, cleanup, descendant paths | Canonical relationship anchor | Required for version 1; `ownerId`, `caseId`, and `projectId` are immutable. Historical `project_sherlock_live` descendants may lack a parent. |
| `.../sources/{sourceId}` | Immutable upload intake metadata and backend processing status | Client creates; ingestion backend updates status | Client, ingestion, deletion | Canonical intake record | Delete with its source and derived descendants. File bytes are stored separately. |
| `jobs/{jobId}` | Global ingestion queue and processing lifecycle | Client creates a pristine queued request; ingestion/resiliency backend updates | Owner-filtered client listener; backend workers | Internal operational record | Delete with source/workspace. Not evidence and not a project descendant. |
| `.../artifacts/{artifactId}` | Normalized, checksum-addressed recovered evidence | Ingestion and maintenance backends | Chambers, search, Chronos, agents, diagnostics | Canonical evidence | Primary durable evidence record. Reprocessing a source may rebuild it deterministically. |
| `.../recoveryArtifacts/{recoveryId}` | Bounded inventory of document-like spans detected inside canonical artifacts | Ingestion recovery backend | Future Artifact Inventory, owner queries | Derived product projection | Deterministic identity, canonical path, message range, hashes, classification audit, origin signal, duplicate and revision links. Rebuild from artifacts without changing evidence. |
| `.../recoveryArtifactEdits/{recoveryId}` | Reserved owner overlay for title/category/preferred-version choices | Future Artifact Inventory | Future Artifact Inventory | User-authored projection | Default-denied until a strict validator and editing interface ship. Kept separate so reprocessing cannot erase user choices. |
| `.../recoveryJobs/artifactRecoveryBackfill` | Case-scoped checkpoint, lease, bounded counts, and terminal state for historical recovery | Protected recovery callable | Artifact Inventory progress | Internal operational state | Contains no filenames or evidence bodies. Delete on source invalidation or Workspace Reset. |
| `.../recoveryJobs/artifactArchiveExport` and `.../items/{recoveryId}` | Bounded export checkpoint plus body-free file metadata | Protected export backend | Artifact Inventory export progress | Temporary operational state | Maximum 500 items; owner-readable/backend-write-only; expires after 24 hours and is removed by source deletion or Workspace Reset. Bodies live only in private temporary Storage. |
| `.../scanResults/{sourceId}` | Source-level extraction result used by older deployments and scan-only historical sources | Historical/operator helpers only; production ingestion does not write it | Per-source fallback, scoped deletion/reset, compatibility telemetry | Legacy compatibility, non-authoritative | Never overrides an artifact for the same source. Do not remove production data in this milestone. |
| `.../timelineEvents/{eventId}` | Timestamp-bearing chronology events | Ingestion/Chronos backend | Dashboard and Pocket Watch | Derived | Rebuild from artifacts (or compatibility scan results). Delete/rebuild with the affected source or project. |
| `.../transcripts/{transcriptId}` | Normalized conversation transcripts with participants, timestamps, attachments, and source references | Narrative reconstruction backend | Project identity, narrative events, investigations | Derived, evidence-linked | Rebuild deterministically from canonical conversation artifacts. |
| `.../reconstructedProjects/{projectIdentityId}` | Stable project identities, aliases, evidence membership, and supported date bounds | Narrative reconstruction backend | Pocket Watch, project arcs, journey summary | Derived, evidence-linked | Rebuild from transcripts while preserving deterministic IDs. |
| `.../narrativeEvents/{eventId}` | Typed project events with confirmed/inferred/unresolved state and supporting evidence | Narrative reconstruction backend | Pocket Watch, project arcs, SHERLOCK | Derived, evidence-linked | Rebuild deterministically; mirrored into `timelineEvents` for Pocket Watch. |
| `.../projectArcs/{projectIdentityId}` | Evidence-backed project journey and turning points | Narrative reconstruction backend | SHERLOCK and historical overview | Derived, evidence-linked | Rebuild from narrative events. |
| `.../state/narrativeJourney` | Cross-project historical overview, event totals, and traceability roots | Narrative reconstruction backend | SHERLOCK and dashboard | Derived product projection | Rebuild from projects, arcs, and narrative events. |
| `.../chronology_buckets/{bucketId}` | Aggregated chronology buckets | Ingestion/Chronos backend | Dashboard | Derived | Rebuildable project output. The underscore is the implemented path spelling. |
| `.../candidateSessions/{sessionId}` | Gap-clustered activity sessions | Chronos backend | Dashboard and summary generation | Derived | Rebuildable project output. |
| `.../sourceSignals/{sourceId}` | Per-source temporal quality signals | Chronos backend | Chronos processing/deletion | Derived | Delete with source; rebuild from source artifacts. |
| `.../nounManifests/{noun}` | Noun existence shards: which nouns exist and in which artifacts | Noun summary backend (`nounSummary.js`) | Noun lookup, noun-layer retrieval descent | Derived, evidence-linked | Existence layer is complete — never top-N truncated. Rebuild deterministically from artifacts. |
| `.../nounSummaries/{noun}` | Materialized noun summaries with `occurrenceCount`, `evidenceCount`, `evidenceRefs`, `sumScore`, `novelScore` | Noun summary backend | Ask Sherlock noun-layer descent, observability | Derived, evidence-linked | Only the worthiness-qualified subset is materialized; existence always remains complete via manifests. SUM and NOVEL are independent dimensions, never a combined master score. |
| `.../state/nounSummary` | Noun build state: discovered/existence/materialized counts | Noun summary backend | Backend diagnostics, observability projection | Internal operational state | Rebuildable; delete with project reset. |
| `.../erieEvents/{eventId}` | Deterministic typed events (`ev_{hash}`) with subject, values, temporal signal, weekday, and bounded `evidenceRefs` | ERIE ledger backend (`erieLedger.js`) | ERIE projection assembly, dependencies, observability, opportunity dispatch | Derived, evidence-linked | Rebuild from artifacts. No model output. |
| `.../erieProjections/{projectionId}` | Epistemic projections (`proj_{hash}`) with object state `known` / `known_unknown` / `conflicted`, supporting event ids, resolution history (supersession) | ERIE ledger backend | ERIE observability, opportunity derivation, Ask Sherlock knowledge blocks | Derived, evidence-linked | Deterministic identity; rebuild preserves identities. Agents never mutate these records. |
| `.../erieEventDependencies/{dependencyId}` | Evidence-backed dependencies (`dep_{hash}`): `precedes`, `connected_to`, `contributes_to`, `causes`, with temporal/causal basis and evidence refs | ERIE ledger backend | Dependency chain reads, observability | Derived, evidence-linked | Rebuild from events. |
| `.../erieTargets/{targetId}` | Investigation targets with deterministic satisfaction state and criteria completeness | ERIE target backend (`erieTargets.js`) | Observability, Ask Sherlock targets block | Derived, evidence-linked | Satisfaction is evaluated deterministically; never declared by agents or models. |
| `.../erieCriteria/{criterionId}` | Target criteria with requirement strength, state, and satisfaction evidence refs | ERIE target backend | Observability, Ask Sherlock criteria block | Derived, evidence-linked | Same boundary as targets. |
| `.../erieCommitments/{commitmentId}` | Admitted commitments with actor, obligation, recipient, deadline, state, and `evaluationReason` | ERIE commitments backend (`erieCommitments.js` + admission gate) | Observability, Ask Sherlock commitments block | Derived, evidence-linked | Admission is a strict deterministic gate; zero defensible commitments is a valid outcome. |
| `.../state/erieLedger` | ERIE build state and counts | ERIE ledger backend | Backend diagnostics, observability projection | Internal operational state | Rebuildable; delete with project reset. |
| `.../temporalSummaries/{summaryId}` | Persistent temporal summary hierarchy: `day_{YYYY-MM-DD}`, `week_{YYYY-Www}`, `month_{YYYY-MM}`, `year_{YYYY}` | Chronos summary backend (`chronosSummaryGenerator.js`, period-scoped `temporalSummaryRefinement.js`) | Summary-first retrieval, Ask Sherlock, case-level decisions | Derived, evidence-linked | DAY built from evidence; WEEK from DAY; MONTH from WEEK; YEAR from MONTH — never a raw corpus rescan. Parents carry `childSummaryIds`; DAY carries `evidenceIds`. `sourceHash` makes builds diffable and idempotent; `refinement.status` records staleness on failure. UTC bucketing; undated evidence is excluded, never dated. |
| `.../chronosJobs/{jobId}` | Chronos/summary execution status | Chronos summary backend | Authorized owner diagnostics | Internal operational record | May be discarded after its operational/audit retention window. |
| `.../state/recoveryBrief` | Current project recovery summary and confidence signals | Chronos backend | Dashboard and smoke validation | Derived product projection | Rebuild from Chronos outputs. This exact document is the active recovery-brief path. |
| `.../state/chronosSummaryGeneration` | Temporal summary build status (complete/partial), counts, affected periods, failed periods | Chronos summary backend | Authorized owner diagnostics, observability projection | Internal operational state | Rebuildable/discardable status. |
| `.../state/scanResultsCompatibility` and `.../subsystems/{subsystem}` | Privacy-safe aggregate compatibility counters and observation window | Artifact-first backend readers | Internal report script | Internal observability | Contains counters, relationship mode, subsystem, timestamps, and hashed source identifiers only; never evidence content or filenames. |
| `.../agentTelemetry/{telemetryId}` | User-scoped mirror of investigation telemetry | Telemetry mirror backend | Live dashboard terminal | Derived audit projection | Source of truth remains investigation telemetry. Delete with workspace/reset. |
| `users/{uid}/watsonReportGenerations/{generationId}` | Append-only WATSON run record; `generationId` is the immutable per-run identity | WATSON report backend (`watsonReportGeneration.js`) | Report status, active-run guard | Canonical audit record | One generation per run; reruns create new generations. Legacy singleton `watsonReportGenerations/{caseId}` remains read-only for compatibility. |
| `users/{uid}/watsonReports/{caseId}/reports/{generationId}` | Immutable per-run WATSON report | WATSON report backend | Client report view, history | Canonical audit record | Never overwritten. Legacy `reports/current` remains read-only for compatibility; latest run is tracked by the entitlement `latestGenerationId`. |
| `users/{uid}/watsonExports/{generationId}` | Per-run export artifacts (including PDFs) keyed by generation identity | WATSON report backend | Client export view | Derived, per-run | Immutable per generation. Legacy `watsonExports/{caseId}` remains read-only for compatibility. |
| `investigations/{investigationId}` | Immutable owner/case/project binding, evidence scope, orchestration state, and outcome metadata | Investigation/Mycroft backends | Owned client/function flows and workers | Canonical investigation aggregate | Version 1 binds `ownerId`/`userId`, `caseId`, `projectId`, source/artifact IDs, and schema version; delete with its case/project reset. |
| `investigations/{id}/plans/{planId}` | Validated orchestration plan | Mycroft (`theco`) | Mycroft, synthesis | Internal audit record | Retain with investigation or rebuild only by starting a new plan. |
| `investigations/{id}/assignments/{assignmentId}` | Agent assignment and status | Mycroft assignment manager | Mycroft monitoring | Internal operational/audit record | Retain with investigation for traceability. |
| `investigations/{id}/tasks/{taskId}` | Executable dependency tasks; ERIE-driven tasks carry opportunity metadata (`metadata.opportunityId`, `metadata.erieProjectionId`, `metadata.subjectNoun`, `metadata.relation`) and a `result` block | Task manager | Workers and task manager | Internal operational/audit record | Retain with investigation for traceability. |
| `investigations/{id}/evidence/{evidenceId}` | Investigation-scoped evidence windows/snapshots | Dispatch and investigation backend | Specialist agents and synthesis | Derived investigation input | Not a replacement for artifacts. Delete with investigation. |
| `investigations/{id}/findings/{findingId}` | Specialist findings | Lestrade, Wiggins, Mycroft | Mycroft, primer, synthesis | Canonical investigation output | Retain with investigation as grounded audit output. |
| `investigations/{id}/decisions/{decisionId}` | Specialist/orchestration decisions, including ERIE-driven investigation decisions (`ERIE_UNKNOWN_INVESTIGATED` with evidence refs and result state) | Specialists, Mycroft, Wiggins ERIE investigations | Synthesis and audit flows | Canonical audit output | Retain with investigation. |
| `investigations/{id}/telemetry/{eventId}` | Detailed specialist and orchestration events | Workers, Mycroft, telemetry helpers | Mirror and audit flows | Internal canonical audit feed | Source for the project-scoped telemetry projection. |
| `investigations/{id}/llmCalls/{callId}` | Model call audit: provider, model, purpose, latency, token counts, estimated cost | Model executor | Backend audit/diagnostics | Internal audit record | Written only when the calling plan carries an investigation id. |
| `investigations/{id}/synthesis/latest` | Latest grounded answer and citations | Synthesis backend | Owned client/function flows, primer, Mycroft | Canonical investigation result | Retain with investigation. `latest` is overwritten by a newer synthesis for the same investigation. |
| `investigations/{id}/costBossDecisions/{id}` | Model-routing decision audit | Cost Boss telemetry | Backend audit/diagnostics | Internal audit record | Retain with investigation according to audit policy. |

Here and below, `...` means
`users/{uid}/projects/{projectId}`.

## Rule-Reserved Paths Without Production Persistence

The rules currently grant owner read/backend write contracts for
`.../agentLogs/{id}` and `.../recoveryBrief/{id}`. No production reader or
writer persists either collection. The live terminal uses in-memory
`agentLogs` assembled from `agentTelemetry` and recovery data; the persisted
brief is `.../state/recoveryBrief`.

These two paths are reserved compatibility surfaces, not active model entities.
Removing their rule clauses belongs in a dedicated security-rules migration
after confirming no deployed older client uses them.

The string `scanResults_legacy` is a backend diagnostic `readPath` label. It is
not a Firestore collection.

## Cloud Storage

Source bytes are stored under:

```text
users/{uid}/projects/{projectId}/sources/{sourceId}/{timestamp}_{fileName}
```

Large extracted payloads may be stored under project-scoped payload paths and
referenced from Firestore records. Storage ownership must remain aligned with
the `uid`, project, and source recorded at intake.

## Lifecycle

```text
Import
  -> Source metadata + Storage object + queued job
Recovery / extraction
  -> canonical artifacts
Artifact identification
  -> deterministic artifact identities and provenance
Evidence classification
  -> classification fields on artifacts
Artifact recovery inventory
  -> derived document-like spans, duplicate/revision groups, bounded counts
Chronos population
  -> timeline events, buckets, signals, sessions, recovery brief
  -> noun existence (manifests) and materialized noun summaries (SUM/NOVEL)
  -> ERIE events, projections, dependencies, targets, criteria, commitments
Temporal compression
  -> DAY summaries -> WEEK -> MONTH -> YEAR (each level consumes the level beneath)
Agent pipeline
  -> investigation plan, assignments, tasks (incl. ERIE-driven tasks), evidence windows, telemetry
Investigation
  -> findings and decisions (incl. ERIE-driven investigation decisions)
Synthesis
  -> grounded latest result
WATSON generations
  -> append-only per-run reports, exports (incl. PDFs), latest pointer
Workspace
  -> live client projection from cases, jobs, project data, and telemetry
```

Classification occurs during artifact production; it is shown after artifact
identification here to emphasize that artifacts remain the canonical evidence.

Temporal compression runs only after population completes (all source signals
complete), and its summaries never bypass canonical evidence.

## Deletion and Rebuild Boundaries

- Source deletion removes the Storage object, source record, matching job data,
  artifacts, compatibility scan result, and source-linked chronology. Project
  aggregates may need a Chronos rebuild after removal.
- Workspace reset removes one prevalidated case/project's descendants, scoped
  jobs, scoped investigations, paired case/project records, and owner-path
  Storage content. Validation occurs before mutation and the same relationship
  context is reused through every stage. Missing records are harmless on retry;
  sibling-case or malformed records fail closed. The user profile remains and
  records reset status.
- Derived project data must never be treated as the sole copy of evidence.
- Investigation evidence is a scoped snapshot. Deleting an investigation must
  not delete canonical project artifacts.
- Version 1 project parents must exist. Historical `project_sherlock_live`
  descendants remain readable without a parent under the compatibility policy.

## Migration Direction

1. Keep `artifacts` as the canonical recovered-evidence model.
2. Keep `scanResults` until the telemetry and retirement requirements in
   `../../archive/migrations/SCANRESULTS_RETIREMENT_READINESS.md` are satisfied. Active readers always prefer
   artifacts and consult scan results only for source IDs with no artifact.
3. Keep the active recovery brief at `state/recoveryBrief` unless a separately
   designed migration changes its path atomically across writers, readers,
   rules, cleanup, and tests.
4. Treat project `agentTelemetry` as a view and investigation `telemetry` as its
   audit source.
5. Use the required version 1 project parent for new records. Backfill legacy
   namespaces only when the case mapping is deterministic and operator-reviewed.

The complete cardinality, identifier authority, creation, query, deletion, and
historical rules are defined in `./IDENTITY_RELATIONSHIPS.md`.
