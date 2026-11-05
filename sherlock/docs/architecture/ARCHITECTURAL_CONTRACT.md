# SHERLOCK Architectural Contract

The ingestion UI derives progress only from the source-scoped authorities in `../lifecycle/INGESTION_LIFECYCLE.md`; historical `scanResults` never advance new ingestion. Chronos follows the attempt-guarded terminal-state contract in `../lifecycle/CHRONOS_LIFECYCLE.md`. User investigations follow the explicit review and approval boundary in `../investigation/INVESTIGATION_WORKSPACE.md`; specialist progress and conclusions are never presentation-only state.

This document is the canonical product and implementation agreement for the SHERLOCK rebuild.
It reconciles the current project brief, the legacy handoff notes, and the intended XPRIZE-facing experience into one stable source of truth.

## 1. Product Identity

SHERLOCK is an AI-native workspace intelligence and event reconstruction platform.

Its job is to:

- ingest messy work evidence,
- reconstruct a verifiable chronology,
- expose the reasoning behind the reconstruction,
- and present the result in a judge-friendly, audit-ready workspace.

The product must feel like a forensic reconstruction environment, not a consumer dashboard.

## 2. Primary User

The primary user is the XPRIZE judge or reviewer.

The technical lead or developer is the operator, but the interface must be optimized first for:

- trust,
- clarity,
- auditability,
- and fast review of evidence-backed conclusions.

## 3. Canonical Agent Ownership

The multi-agent surface uses three specialized worker profiles.

### Lestrade — Evidence Integrity Specialist

Owns skepticism, integrity, and validation.

Responsibilities:

- timestamp authority checks,
- weak evidence detection,
- confidence challenges,
- contradiction flags,
- ingestion sanity checks,
- permission and format guardrails.

Product framing:

- the skeptic,
- the truth-checker,
- the verifier.

### Wiggins — Evidence Association Specialist

Owns structural reasoning and pattern intelligence.

Responsibilities:

- work rhythm analysis,
- active period detection,
- cluster formation,
- chronology quality signals,
- chronology authority synthesis,
- candidate session boundaries,
- the Chronos Mapper worker loop.

Product framing:

- the assassin,
- the problem solver,
- the pattern hunter.

### Mycroft — Investigation Coordinator

Owns synthesis and explanation.

Responsibilities:

- converting files, events, and sessions into a coherent case story,
- extracting meaning from mixed evidence,
- correlating patterns across sources,
- preparing judge-readable summaries and recovery briefs.

Product framing:

- the synthesizer,
- the storyteller,
- the case builder.

### Naming Rule

The canonical agent names are:

- Lestrade
- 47
- Mycroft

Do not revert to older labels such as `42` in new product language.

## 4. Day-One Screens

The rebuild uses six core screens.

### 4.1 Upload / Evidence Intake

Primary action surface for importing evidence.

Must support:

- files,
- PDFs,
- images,
- archives,
- notes,
- chat exports,
- and other messy evidence inputs.

### 4.2 Case Dashboard

Primary landing workspace for active cases.

Must show:

- current case status,
- upload intake state,
- recovered timeline preview,
- agent activity,
- and high-priority evidence indicators.

### 4.3 Recovered Timeline

Chronological reconstruction view.

Must present:

- recovered events,
- confidence,
- timestamp authority,
- session clustering,
- and supporting evidence references.

### 4.4 Audit Trail / Agent Terminal

Always-visible operational reasoning surface.

Must show:

- Lestrade integrity assessment,
- 47 reasoning,
- Mycroft-coordinated reconstruction,
- live processing traces,
- contradictions,
- and audit events.

### 4.5 Evidence Detail

Inspection view for one source, artifact, or reconstructed event.

Must expose:

- extracted content,
- source references,
- timestamp authority,
- confidence,
- contradictions,
- and per-event audit details.

### 4.6 Case Settings / Export Readiness

Administrative and output-control surface.

Must support:

- case metadata,
- project access,
- export preparation,
- backend health indicators,
- and readiness for judge review.

## 5. Default Landing State

If the user is signed in and a last case exists:

- resume the last case.

If no prior case exists:

- show a clean `Start Investigation` workspace,
- with upload as the primary action.

The app should not force the user through a marketing-style home screen.

## 6. Audit Trail Visibility

Audit trail visibility is a first-class product rule.

Requirements:

- the audit trail must remain visible on the dashboard as a core panel,
- it must not be hidden behind secondary navigation,
- event-level audit details may open in-place when inspecting timeline or evidence items.

## 7. Canonical Data Model

The minimum viable model supports reconstruction, audit, and judge-readable output.

### Conceptual and Persisted Models

The product is case-centric, but physical persistence uses several scopes:

- `users/{uid}/cases/{caseId}` is the canonical user-visible case record.
- `users/{uid}/projects/{projectId}` is the required version 1 ownership anchor
  and namespace for source, evidence, chronology, and workspace data.
- `sources` records upload intake; `artifacts` is canonical recovered evidence.
- `recoveryArtifacts` is a rebuildable, source-linked inventory projection of
  document-like material detected inside canonical artifacts. It never replaces
  evidence. `recoveryArtifactEdits` is reserved for a separate owner overlay so
  later reprocessing cannot erase user choices.
- `recoveryJobs/artifactRecoveryBackfill` is the bounded, leased, checkpointed
  lifecycle for processing historical canonical records. It contains counts
  and failure categories only, never evidence text.
- top-level `jobs` is an internal ingestion queue.
- `timelineEvents`, `chronology_buckets`, `candidateSessions`,
  `sourceSignals`, `temporalSummaries`, and `state/recoveryBrief` are derived
  Chronos outputs.
- top-level `investigations` and its subcollections hold investigation
  ownership, orchestration, evidence windows, findings, decisions, telemetry,
  and synthesis.
- `scanResults` is non-authoritative historical compatibility data. Artifact
  readers consult it only for a source with no canonical artifacts and record
  that compatibility use. It cannot be removed until the objective retirement
  requirements in `../../archive/migrations/SCANRESULTS_RETIREMENT_READINESS.md` are satisfied.
- `state/scanResultsCompatibility` is internal, privacy-safe observability. It
  contains aggregate counters, relationship mode, sanitized subsystem labels,
  timestamps, and hashed source identifiers only. It is not evidence or a
  product-facing dependency.
- `agentTelemetry` is a user-project projection of investigation telemetry.

`./DATA_MODEL.md` is the authoritative implementation inventory and migration
map. `../operations/SECURITY_ACCESS.md` defines persisted access and write authority.

### Entity Definitions

#### cases

- `caseId`
- `owner`
- `name`
- `createdAt`
- `updatedAt`
- `status`

#### project relationship parent

- `projectId`
- `ownerId`
- `caseId`
- `createdAt`
- `updatedAt`
- `status`
- `schemaVersion`

#### sources

- `sourceId`
- `fileName`
- `storagePath`
- `mimeType`
- `status`
- `uploadedAt`

#### jobs

- `jobId`
- `sourceId`
- `projectId`
- `uid`
- `status`
- `createdAt`
- `updatedAt`

#### artifacts

- `artifactId`
- `sourceId`
- deterministic identity/checksum
- provenance and source metadata
- normalized content or payload reference
- evidence class

#### recoveryArtifacts (derived inventory)

- deterministic `recoveryId`
- canonical artifact and source identifiers
- source conversation and inclusive message range
- bounded content preview and content hashes
- deterministic type/origin classification audit
- exact-duplicate and non-destructive revision links
- estimated creation time and confidence

#### scanResults (compatibility)

- source-level extraction metadata/content
- fallback data used when canonical artifacts are unavailable

#### timelineEvents

- `eventId`
- `sourceId`
- `artifactId`
- `timestamp`
- `authority`
- `confidence`
- `summary`

#### chronology_buckets

- `bucketId`
- `artifactCount`
- `totalWords`

#### candidateSessions

- `sessionId`
- `startTime`
- `endTime`
- `duration`
- `artifactIds`
- `authorityMix`
- `typeMix`
- `qualityLabel`

#### state/recoveryBrief

- `briefId`
- `projectId`
- `summary`
- `highlights`
- `confidenceSignals`
- `contradictions`
- `generatedAt`

#### investigation records

- investigation ownership and question
- plans, assignments, and tasks
- investigation-scoped evidence windows
- specialist findings and decisions
- telemetry and model-routing audit
- `synthesis/latest`

The frontend's `agentLogs` value is in-memory view state assembled from
telemetry and recovery data; it is not an active Firestore collection.

## 8. Timestamp Authority Contract

Timestamp authority is part of the product language and the user interface.

Canonical levels:

- `L1`: original / embedded / source-native evidence
- `L2`: source-level inferred authority
- `L3`: ingestion-based authority

Authority must be visible in the UI and used in reasoning, not hidden inside backend code.

## 9. UI Contract

The UI should feel like a forensic mission control workspace.

Design requirements:

- data-dense,
- power-user oriented,
- premium and institutionally restrained,
- serious and professional,
- clear enough for judge review,
- structured enough for operator debugging.

The interface should avoid:

- consumer fluff,
- hidden automation,
- generic dashboard patterns,
- reasoning that cannot be inspected.

## 10. Backend Contract

The target stack is:

- Firebase Hosting,
- Cloud Functions,
- Firestore Cloud DB.

Backend responsibilities:

- upload processing,
- extraction,
- chronology mapping,
- recovery brief generation,
- session clustering,
- agent logging,
- and export readiness.

## 11. Reconciliation Rules

This section resolves older language into the canonical rebuild direction.

### Case vs Project

Use `case` as the user-facing reconstruction context and persisted case
metadata record.

Use `project` as the persistent relationship anchor and descendant namespace.
For version 1, the project parent is required and `projectId == caseId`.
Historical `project_sherlock_live` descendants may lack a parent and follow the
explicit compatibility policy in `./IDENTITY_RELATIONSHIPS.md`.

### Legacy Agent Names

If older notes mention `42`, the canonical name is `47`.

### Legacy Dashboard Language

If older UI notes mention a generic dashboard, interpret that as:

- Mission Control,
- Case Dashboard,
- Recovered Timeline,
- and Audit Trail.

### Legacy Firestore Concepts

The older collection vocabulary maps into the canonical model as follows:

- `timelineEvents` remains valid and should be kept.
- `state/recoveryBrief` is the active persisted recovery brief and remains a
  valid derived projection.
- `agentThoughts` and frontend `agentLogs` are derived terminal view state.
  Durable audit data lives in investigation `telemetry`, with
  `agentTelemetry` as its project-scoped mirror.
- sibling `agentLogs` and `recoveryBrief` collections are rule-reserved
  compatibility paths with no production persistence.
- `scanResults` remains a per-source compatibility record until every objective
  gate in `../../archive/migrations/SCANRESULTS_RETIREMENT_READINESS.md` is met.
- `chronos` terminology covers the prototyped historical cognition layer inside
  SHERLOCK: deterministic population (nouns, events, ERIE projections, targets,
  commitments) followed by temporal compression into a persistent
  DAY → WEEK → MONTH → YEAR summary hierarchy. It is a prototype of the
  permanent Chronos architecture, not a separate product and not merely a
  chronology viewer. `./ARCHITECTURE.md` documents the full boundary, including
  the ERIE epistemic prototype and its investigation loop.
- `ERIE` is the epistemic/cognitive architecture prototyped inside SHERLOCK.
  It owns evidence-backed epistemic state (known/unknown/conflicted), and
  agents investigate from that state without ever mutating it or declaring
  canonical truth.

### Workspace Reset identity

Workspace Reset performs no evidence mutation until the backend has resolved
one owner-scoped relationship context. Canonical Version 1 cases require
`projectId == caseId`, the paired project parent, and schema version 1.
Historical fallback is accepted only for one unambiguous owner case lacking
both relationship fields and resolves explicitly to `project_sherlock_live`.
The validated context is persisted with the reset operation and reused by every
stage. Cross-case or malformed child records fail closed before deletion.

## 12. Build Priority

The rebuild should proceed in this order:

1. define the case dashboard shell,
2. implement evidence intake,
3. render recovered chronology,
4. surface the always-visible agent terminal,
5. expose evidence detail and export readiness,
6. then harden backend contracts and audit output.

## 13. Success Criterion

SHERLOCK is successful when a judge can:

- upload messy evidence,
- see it reconstructed into a chronology,
- inspect the reasoning behind each conclusion,
- and trust the output without needing to guess how the system reached it.
