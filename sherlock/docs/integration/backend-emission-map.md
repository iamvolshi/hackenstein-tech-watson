# SHERLOCK → RATTER Backend Emission Map

## Investigation Lifecycle — Authoritative Backend Transitions

### investigation.created

| Field | Value |
|-------|-------|
| **Event Type** | `investigation.created` |
| **Authoritative File** | `D:\Sherlock\functions\investigationWorkspace.js` |
| **Function** | `createInvestigationProposal()` (line 99) |
| **State Written** | `db.collection("investigations").doc(investigationId).set({status: "ready_for_review", ...})` |
| **Transaction/Batch** | `db.batch()` at line 153; `batch.commit()` at line 185 |
| **Proposed Outbox Write** | After `batch.commit()` line 185, before the return statement. The investigation document now exists. |
| **Correlation ID** | `caseId` (from the case the investigation belongs to) |
| **Causation Source** | The user action or event that triggered investigation creation (null for first event) |
| **Sequence Scope** | `case:{caseId}` |
| **Existing Tests** | `D:\Sherlock\functions\__tests__\investigationLifecycle.test.js`, `D:\Sherlock\functions\__tests__\investigationWorkspace.test.js` |

**Also created via**:
- `D:\Sherlock\functions\telemetryMirror.js` → `ensureInvestigationDoc()` (line 58) — called during investigation doc creation. Sets `status: relationship.status || "created"`.
- `D:\Sherlock\functions\index.js` → `exports.dispatchInvestigationPlan` (line 1282) — calls `theco.dispatchPlan(rawPlan)` which triggers `createInvestigationProposal`.

### investigation.phase_changed

| Field | Value |
|-------|-------|
| **Event Type** | `investigation.phase_changed` |
| **Authoritative File** | `D:\Sherlock\functions\theco.js` |
| **Function** | `transitionPhase(investigationId, phase)` (line 626) |
| **State Written** | `db.collection("investigations").doc(investigationId).update({progressivePhase: phase, updatedAt: ...})` |
| **Transaction/Batch** | Single `update()` — no batch |
| **Proposed Outbox Write** | Inside `transitionPhase()` after the Firestore update, alongside existing `emitTelemetry()` call (line 638). |
| **Correlation ID** | `caseId` (resolved from investigation doc via `telemetryMirror.getInvestigationContext`) |
| **Causation Source** | Previous phase transition event or the event that triggered the phase change |
| **Sequence Scope** | `case:{caseId}` |
| **Existing Tests** | `D:\Sherlock\functions\__tests__\investigationLifecycle.test.js` |

**Phase transitions** (from `advanceProgressiveInvestigation`):
- `queued → running` (line 672)
- `running → synthesizing` (line 681)
- `synthesizing → generating_questions` (line 724)
- `generating_questions → investigating` (line 767) — when new questions found
- `generating_questions → completed` (line 770) — when no new questions
- `investigating → refining` (line 790)
- `refining → synthesizing` (line 819) — returns to synthesizing loop

### investigation.completed

| Field | Value |
|-------|-------|
| **Event Type** | `investigation.completed` |
| **Authoritative File** | `D:\Sherlock\functions\theco.js` |
| **Function** | `completeInvestigation(investigationId, planId)` (line 322) when `result.success` is true |
| **State Written** | `db.collection("investigations").doc(investigationId).update({status: "complete", ...})` (line 332) |
| **Transaction/Batch** | Single `update()` — no batch |
| **Proposed Outbox Write** | After the status update succeeds (line 331-338), alongside existing `emitTelemetry()` at line 431. |
| **Correlation ID** | `caseId` |
| **Causation Source** | The last `investigation.phase_changed` event that led to completion |
| **Sequence Scope** | `case:{caseId}` |
| **Existing Tests** | `D:\Sherlock\functions\__tests__\investigationLifecycle.test.js`, `D:\Sherlock\tests\investigation-model.test.mjs` |

**Also completed via**:
- `D:\Sherlock\functions\theco.js` → `advanceProgressiveInvestigation()` when it reaches "completed" phase (line 823-830)
- `D:\Sherlock\functions\investigationWorkspace.js` → `approveInvestigationPlan()` (line 253-254) when synchronous run finishes successfully

### investigation.failed

| Field | Value |
|-------|-------|
| **Event Type** | `investigation.failed` |
| **Authoritative File** | `D:\Sherlock\functions\theco.js` |
| **Function** | `completeInvestigation(investigationId, planId)` (line 322) when `result.success` is false |
| **State Written** | `db.collection("investigations").doc(investigationId).update({status: "failed", ...})` (line 332) |
| **Transaction/Batch** | Single `update()` — no batch |
| **Proposed Outbox Write** | After the status update succeeds (line 331-338), alongside existing `emitTelemetry()` at line 437. |
| **Correlation ID** | `caseId` |
| **Causation Source** | The event that caused the failure (e.g., last successful phase or the error event) |
| **Sequence Scope** | `case:{caseId}` |
| **Existing Tests** | `D:\Sherlock\functions\__tests__\investigationLifecycle.test.js` |

---

## Ingestion Lifecycle — Authoritative Backend Transitions

### ingestion.started

| Field | Value |
|-------|-------|
| **Event Type** | `ingestion.started` |
| **Authoritative File** | `D:\Sherlock\functions\chronosLifecycle.js` |
| **Function** | `transitionChronosStatus(fromStatus, toStatus)` around line 79 — or the cloud function trigger from index.js |
| **State Written** | Firestore sourceSignal or chronos document updated with chronos status |
| **Transaction/Batch** | Single update or batch |
| **Proposed Outbox Write** | After chronosStatus transitions to "queued" or "building" |
| **Correlation ID** | `caseId` |
| **Causation Source** | `case.created` event |
| **Sequence Scope** | `case:{caseId}` |

### ingestion.completed / ingestion.failed

| Field | Value |
|-------|-------|
| **Event Type** | `ingestion.completed` or `ingestion.failed` |
| **Authoritative File** | `D:\Sherlock\functions\chronosLifecycle.js` |
| **Function** | Chronos completion/failure state transitions |
| **State Written** | sourceSignal or chronos document with terminal status |
| **Proposed Outbox Write** | After terminal status is written |
| **Correlation ID** | `caseId` |
| **Causation Source** | `ingestion.started` event |
| **Sequence Scope** | `case:{caseId}` |

---

## Reconstruction Lifecycle

### reconstruction.started / .completed / .failed

| Field | Value |
|-------|-------|
| **Event Type** | `reconstruction.*` |
| **Authoritative File** | `D:\Sherlock\functions\artifactReconstruction.js` |
| **Function** | Reconstruction entry point (artifacts processing) |
| **State Written** | Artifact documents updated with reconstruction status |
| **Correlation ID** | `caseId` |
| **Causation Source** | `ingestion.completed` event |
| **Sequence Scope** | `case:{caseId}` |

---

## Export Lifecycle

### export.started / .completed / .failed

| Field | Value |
|-------|-------|
| **Event Type** | `export.*` |
| **Authoritative File** | `D:\Sherlock\functions\archiveExport.js` |
| **Function** | `createExportArchive()` or the main export function |
| **State Written** | Export document with status |
| **Correlation ID** | `caseId` |
| **Causation Source** | Job completion event |
| **Sequence Scope** | `case:{caseId}` |

---

## Job Events

### job.retry_scheduled / .recovered / .timed_out

| Field | Value |
|-------|-------|
| **Event Type** | `job.*` |
| **Authoritative File** | `D:\Sherlock\functions\chronosLifecycle.js` or `D:\Sherlock\functions\chronosRecovery.js` |
| **Function** | Retry scheduling, recovery logic |
| **State Written** | Chronos or job document updated |
| **Correlation ID** | `caseId` |
| **Causation Source** | Previous job status event |
| **Sequence Scope** | `case:{caseId}` |

---

## Case Events

### case.created

| Field | Value |
|-------|-------|
| **Event Type** | `case.created` |
| **Authoritative File** | `D:\Sherlock\src\dashboardSync.js` (frontend) — **NOT BACKEND** |
| **Note** | Case creation originates from the frontend via Firebase Functions call. The backend `onCall` handler needs to be identified in `index.js`. |
| **Correlation ID** | `caseId` |
| **Causation Source** | null (root event) |
| **Sequence Scope** | `runtime:{runtimeId}` (first case event) |

---

## Integrity & Access Events

### integrity.warning / access.denied

| Field | Value |
|-------|-------|
| **Event Type** | `integrity.warning`, `access.denied` |
| **Authoritative File** | `D:\Sherlock\functions\index.js` (auth checks) |
| **Function** | Various authorization and validation functions |
| **State Written** | Error/denial response sent to caller |
| **Correlation ID** | `caseId` (when available) or `runtime:{runtimeId}` |
| **Causation Source** | null |
| **Sequence Scope** | `runtime:{runtimeId}` |
