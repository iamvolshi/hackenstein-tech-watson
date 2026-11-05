# @archetron/watson-protocol — Native SHERLOCK–Watson Protocol

## Version

Current: **1.1**

## Status

Implementation-free contract package. Contains only type definitions, enums, and error classes. Zero runtime dependencies.

## Deterministic Replay Guarantee

Watson guarantees **deterministic event replay**: replaying a stored sequence
of events through projections produces the same state every time.

Watson does **not** guarantee that independently re-executing the same command
will produce identical event IDs, timestamps, or aggregate IDs unless an
idempotency key is supplied. Event IDs and timestamps use `crypto.randomUUID()`
and `Date.now()` at creation time; their values are persisted in events and
read back during replay.

Callers requiring retry-safe command execution must provide or retain the
investigation ID or use an idempotency key.

Derived identities (evidence IDs, claim IDs) are content-hashed to ensure
deterministic regeneration across processing runs.

## Installation

```shell
npm install @archetron/watson-protocol
```

## Public Exports

### Protocol Version

```ts
import { PROTOCOL_VERSION } from '@archetron/watson-protocol';
// '1.1'
```

### Enums

| Export | Values |
|---|---|
| `InvestigationStatus` | `Created`, `Ready`, `Running`, `Completed`, `Failed` |
| `ClaimStatus` | `Supported`, `Unsupported`, `Conflicting` |
| `ProgressEventType` | `InvestigationCreated`, `EvidenceAccepted`, `EvidenceRejected`, `ClaimCreated`, `ContradictionDetected`, `TimelineUpdated`, `ReasoningComplete`, `InvestigationCompleted`, `ReplayGenerated`, `InvestigationFailed` |

### Interfaces (types only)

| Export | Description |
|---|---|
| `InvestigationDescriptor` | Public investigation summary |
| `EvidenceSubmission` | Evidence input contract |
| `EvidenceDescriptor` | Accepted evidence output |
| `ClaimView` | Atomic verified assertion |
| `EvidenceReferenceView` | Reference to a piece of evidence |
| `CitationView` | Citation linking a claim to evidence |
| `ConclusionView` | Complete investigation result |
| `ProgressEvent` | Timestamped lifecycle event |
| `HealthResponse` | Engine health and capabilities |
| `ReplayResult` | Deterministic replay output |
| `IWatsonProtocol` | Full operation contract (10 methods) |

### Errors

| Export | Code | Description |
|---|---|---|
| `ProtocolError` | (base) | Base protocol error |
| `InvestigationNotFoundError` | `INVESTIGATION_NOT_FOUND` | Investigation ID not found |
| `InvalidStateError` | `INVALID_STATE` | Operation rejected due to state |
| `EvidenceRejectedError` | `EVIDENCE_REJECTED` | Evidence validation failure |
| `WatsonUnavailableError` | `UNAVAILABLE` | Engine unavailable |

## Basic Investigation Lifecycle

```ts
import { WatsonClient } from '@archetron/watson-sdk';

const client = new WatsonClient();

const investigation = await client.createInvestigation();

await client.submitEvidence(investigation.id, {
  source: 'witness',
  content: 'Subject was observed at the scene.',
});

await client.submitEvidence(investigation.id, {
  source: 'cctv',
  content: 'Camera footage shows subject entering at 22:14.',
});

const result = await client.startInvestigation(investigation.id);

console.log(result.summary);
console.log(result.claims);
console.log(result.confidence);

const replay = await client.replayInvestigation(investigation.id);
console.log('Replay verified:', replay.verified);
```
