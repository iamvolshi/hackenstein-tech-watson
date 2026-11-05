# Native SHERLOCK–Watson Protocol v1.1

**Protocol Version**: `1.1`  
**Status**: Release Candidate 1  
**Package**: `@archetron/watson-protocol`

This document defines the contract between Watson providers and consumers.

---

## Lifecycle

```
createInvestigation()
       │
       ▼
    [created]  ←── submitEvidence() ──→ [ready]
       │                                  │
       │                                  ▼
       │                           startInvestigation()
       │                                  │
       │                                  ▼
       └──────────────────────────→  [running]
                                         │
                                         ▼
                                  [completed]  ←── replayInvestigation()
                                         │
                                         ▼
                                  cancelInvestigation()
                                         │
                                         ▼
                                    [failed]
```

### States

| State       | Description                                  |
|-------------|----------------------------------------------|
| `created`   | Investigation created, no evidence submitted |
| `ready`     | Evidence submitted, ready to run             |
| `running`   | Investigation in progress                    |
| `completed` | Investigation finished, result available     |
| `failed`    | Investigation terminated or errored          |

---

## Operations

### `createInvestigation()`

Creates a new investigation. Returns an `InvestigationDescriptor` with a unique ID and initial `created` status.

### `submitEvidence(investigationId, evidence)`

Submits a piece of evidence to an investigation. Evidence consists of a `source` identifier and `content` string. Returns an `EvidenceDescriptor`.

### `startInvestigation(investigationId)`

Runs the investigation on all submitted evidence. Returns a `ConclusionView` containing claims, citations, and a summary. Rejects if no evidence has been submitted.

### `getStatus(investigationId)`

Returns the current `InvestigationDescriptor` for the given ID. Throws `InvestigationNotFoundError` if the ID does not exist.

### `getProgress(investigationId)`

Returns an ordered array of `ProgressEvent`s for the investigation. Events are chronological and include timestamps.

### `getResult(investigationId)`

Returns the `ConclusionView` for a completed investigation, or `null` if the investigation has not been run.

### `replayInvestigation(investigationId)`

Replays all events for the investigation through the projection engine. Returns a `ReplayResult` with a `verified` flag indicating whether the output matches the original.

### `cancelInvestigation(investigationId)`

Cancels an investigation. Idempotent — accepts any state including nonexistent investigations.

### `health()`

Returns a `HealthResponse` with protocol version, engine version, and availability status.

### `advise(request)`

Consults Watson for advisory analysis when deterministic evaluation cannot resolve an ambiguity. Accepts a `WatsonAdvisorRequest` with:
- `contextId` (required): The context being advised on (e.g., investigation ID, task ID)
- `ambiguity` (required): Description of the ambiguity the Governor cannot resolve
- `context` (optional): Additional context for the analysis

Returns a `WatsonAdvisorReport` with `consultationId`, `recommendation`, `reasoning`, `confidence` (0.0–1.0), timestamps, and `replayAvailable` flag.

The consultation is recorded as an immutable event. Watson advises; the Governor decides.

---

## Object Model

### InvestigationDescriptor

| Field          | Type                | Description                          |
|----------------|---------------------|--------------------------------------|
| `id`           | `string`            | Unique investigation identifier      |
| `status`       | `InvestigationStatus` | Current lifecycle state            |
| `createdAt`    | `string` (ISO 8601) | Creation timestamp                   |
| `evidenceCount`| `number`            | Number of evidence submissions       |
| `hasResult`    | `boolean`           | Whether result is available          |

### EvidenceSubmission

| Field    | Type     | Description                    |
|----------|----------|--------------------------------|
| `source` | `string` | Source identifier              |
| `content`| `string` | Evidence content               |

### EvidenceDescriptor

| Field             | Type     | Description                    |
|-------------------|----------|--------------------------------|
| `id`              | `string` | Unique evidence identifier     |
| `investigationId` | `string` | Parent investigation           |
| `source`          | `string` | Source identifier              |
| `content`         | `string` | Evidence content               |
| `timestamp`       | `string` | Submission timestamp           |

### ConclusionView

| Field            | Type                      | Description                          |
|------------------|---------------------------|--------------------------------------|
| `investigationId`| `string`                  | Parent investigation                 |
| `summary`        | `string`                  | Human-readable summary               |
| `confidence`     | `number` (0–1)            | Overall confidence score              |
| `claims`         | `readonly ClaimView[]`    | Extracted claims                     |
| `citations`      | `readonly CitationView[]` | Evidence citations for each claim    |
| `generatedAt`    | `string` (ISO 8601)       | Result generation timestamp          |
| `replayAvailable`| `boolean`                 | Whether replay is supported          |

### ClaimView

| Field              | Type                            | Description                    |
|--------------------|---------------------------------|--------------------------------|
| `id`               | `string`                        | Unique claim identifier        |
| `text`             | `string`                        | Claim text                     |
| `status`           | `ClaimStatus`                   | `supported`, `unsupported`, `conflicting` |
| `confidence`       | `number`                        | Per-claim confidence           |
| `supportingEvidence`| `readonly EvidenceReferenceView[]` | Supporting evidence refs |

### CitationView

| Field        | Type     | Description                    |
|--------------|----------|--------------------------------|
| `claimId`    | `string` | Referenced claim               |
| `evidenceId` | `string` | Referenced evidence            |
| `offsetStart`| `number` | Start offset in claim text     |
| `offsetEnd`  | `number` | End offset in claim text       |

### ProgressEvent

| Field             | Type                | Description                    |
|-------------------|---------------------|--------------------------------|
| `type`            | `ProgressEventType`  | Event type identifier         |
| `investigationId` | `string`            | Parent investigation           |
| `timestamp`       | `string` (ISO 8601) | Event timestamp                |
| `data` (optional) | `object`            | Additional event data          |

### ProgressEventType

| Event                          | Description                         |
|--------------------------------|-------------------------------------|
| `investigation.created`        | Investigation was created           |
| `investigation.evidenceAccepted` | Evidence was accepted             |
| `investigation.evidenceRejected` | Evidence was rejected             |
| `investigation.claimCreated`   | A claim was extracted               |
| `investigation.contradictionDetected` | Contradictory evidence found |
| `investigation.timelineUpdated`| Timeline was updated                |
| `investigation.reasoningComplete` | Reasoning phase completed        |
| `investigation.completed`      | Investigation completed             |
| `investigation.replayGenerated`| Replay was generated                |
| `investigation.failed`         | Investigation failed                |

### ReplayResult

| Field             | Type            | Description                          |
|-------------------|-----------------|--------------------------------------|
| `investigationId` | `string`        | Parent investigation                 |
| `replayed`        | `boolean`       | Whether replay was performed         |
| `verified`        | `boolean`       | Whether output matches original      |
| `totalEvents`     | `number`        | Number of events processed           |
| `result`          | `ConclusionView`| Reconstructed conclusion             |

### HealthResponse

| Field             | Type      | Description                          |
|-------------------|-----------|--------------------------------------|
| `available`       | `boolean` | Whether the engine is available      |
| `protocolVersion` | `string`  | Protocol version (`1.1`)             |
| `engineVersion`   | `string`  | Engine version                       |
| `replaySupported` | `boolean` | Whether replay is supported          |
| `ready`           | `boolean` | Whether the engine is ready          |
| `status`          | `string`  | Detailed status description          |

### WatsonAdvisorRequest

| Field       | Type     | Description                                             |
|-------------|----------|---------------------------------------------------------|
| `contextId` | `string` | The context ID being advised on (required)              |
| `ambiguity` | `string` | Description of the ambiguity to resolve (required)      |
| `context`   | `string` \| `undefined` | Optional additional context for the analysis |

### WatsonAdvisorReport

| Field             | Type      | Description                                      |
|-------------------|-----------|--------------------------------------------------|
| `consultationId`  | `string`  | Unique consultation identifier                   |
| `contextId`       | `string`  | Echoed from the request                          |
| `recommendation`  | `string`  | Recommended course of action                     |
| `reasoning`       | `string`  | Justification for the recommendation             |
| `confidence`      | `number`  | Confidence score (0.0–1.0)                       |
| `requestedAt`     | `number`  | Timestamp when advice was requested (epoch ms)   |
| `completedAt`     | `number`  | Timestamp when advice was generated (epoch ms)   |
| `replayAvailable` | `boolean` | Whether replay is supported (always `true`)      |

---

## Errors

| Error                         | Code                       | Description                              |
|-------------------------------|----------------------------|------------------------------------------|
| `ProtocolError`               | *(abstract base)*          | Base class for all protocol errors       |
| `InvestigationNotFoundError`  | `INVESTIGATION_NOT_FOUND`  | Referenced investigation does not exist  |
| `InvalidStateError`           | `INVALID_STATE`            | Operation invalid for current state      |
| `EvidenceRejectedError`       | `EVIDENCE_REJECTED`        | Evidence was rejected                    |
| `WatsonUnavailableError`      | `UNAVAILABLE`              | Watson engine is unavailable             |

---

## Replay

Replay reconstructs an investigation's conclusion by re-executing all stored events through the same projection pipeline. A `ReplayResult` includes a `verified` boolean that indicates whether the replayed conclusion matches the original — confirming determinism.

---

## Compatibility Policy

Protocol Version `1.1` is frozen for the final Watson v1 release.

Breaking changes to the `IWatsonProtocol` interface, protocol objects, or enum values will increment the major version number. Additive changes (new optional fields, new error subclasses) will increment the minor version.
