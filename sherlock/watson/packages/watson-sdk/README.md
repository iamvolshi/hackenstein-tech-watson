# @archetron/watson-sdk — Watson Provider SDK

## Overview

The Watson SDK is the official public implementation of the Native SHERLOCK–Watson Protocol (v1). It provides a complete, deterministic investigation engine that can be consumed without knowledge of Watson's internal architecture.

## Installation

```shell
npm install @archetron/watson-sdk
```

## Quick Start

```ts
import { WatsonClient } from '@archetron/watson-sdk';

const client = new WatsonClient();

// Create
const inv = await client.createInvestigation();

// Add evidence
await client.submitEvidence(inv.id, {
  source: 'witness',
  content: 'The suspect was seen carrying a backpack.',
});

// Run
const result = await client.startInvestigation(inv.id);

// Review
console.log('Summary:', result.summary);
console.log('Confidence:', result.confidence);
console.log('Claims:', result.claims.length);
console.log('Citations:', result.citations.length);

// Replay (deterministic verification)
const replay = await client.replayInvestigation(inv.id);
console.log('Replay verified:', replay.verified);
```

## Public API

### `createInvestigation()`
Creates a new investigation. Returns `InvestigationDescriptor` with unique ID and initial state.

### `submitEvidence(investigationId, evidence)`
Submits evidence to an investigation. Accepts `EvidenceSubmission` (source + content). Returns `EvidenceDescriptor` with assigned ID and timestamp.

### `startInvestigation(investigationId)`
Executes the investigation. Returns `ConclusionView` containing claims, citations, summary, and confidence.

### `getStatus(investigationId)`
Returns current `InvestigationDescriptor` with status, evidence count, and result availability.

### `getProgress(investigationId)`
Returns ordered, timestamped `ProgressEvent[]` for the investigation lifecycle.

### `getResult(investigationId)`
Returns `ConclusionView | null` — the completed result or null if not yet run.

### `replayInvestigation(investigationId)`
Deterministically reconstructs the investigation from the event store. Returns `ReplayResult` with verification status.

### `cancelInvestigation(investigationId)`
Requests cancellation of an investigation.

### `health()`
Returns `HealthResponse` with protocol version, engine version, readiness, and replay capability.

## Protocol Version

The SDK implements protocol version `1.1`. The version is exposed via:
- `PROTOCOL_VERSION` constant in `@archetron/watson-protocol`
- `health().protocolVersion`
- Alignment with all `IWatsonProtocol` operation signatures

## Internal Boundary

The SDK encapsulates all internal components:
- `EventStore` — internal
- `CommandDispatcher` — internal
- `ReplayEngine` — internal
- `EvidenceAnalyzer` — internal
- `InvestigationProjection` — internal

No public method or type exposes these classes. The only public exports are `WatsonClient` and `WatsonClientOptions`.

## Testing

```shell
npm test
```

## Build

```shell
npm run build
```
