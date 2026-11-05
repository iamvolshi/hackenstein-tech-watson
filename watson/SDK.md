# Watson SDK Developer Guide

**Package**: `@archetron/watson-sdk`  
**Version**: `1.1.0`  
**Protocol**: Native SHERLOCK–Watson Protocol v1.1

---

## Installation

```bash
npm install @archetron/watson-sdk
```

Requires Node.js >= 22.0.0.

---

## Creating a Client

```typescript
import { WatsonClient } from '@archetron/watson-sdk';

const client = new WatsonClient();

// With options
const clientWithLogger = new WatsonClient({
  logger: myLogger,
  config: { /* custom configuration */ },
});
```

`WatsonClient` implements `IWatsonProtocol` — all 10 protocol operations are available.

---

## Investigation Lifecycle

A complete investigation follows this lifecycle:

```
create → submit evidence → run → get result → replay (optional)
```

### 1. Create an Investigation

```typescript
const inv = await client.createInvestigation();
console.log(inv.id);       // Unique identifier
console.log(inv.status);   // "created"
```

### 2. Submit Evidence

```typescript
const ev1 = await client.submitEvidence(inv.id, {
  source: 'cctv-footage',
  content: 'Camera 7 shows suspect entering at 22:14.',
});

const ev2 = await client.submitEvidence(inv.id, {
  source: 'witness-statement',
  content: 'I saw a person matching the description near the entrance.',
});
```

### 3. Run the Investigation

```typescript
const conclusion = await client.startInvestigation(inv.id);
// { summary, confidence, claims, citations, ... }
```

### 4. Retrieve Results

```typescript
const result = await client.getResult(inv.id);
if (result) {
  console.log(result.summary);
  console.log(result.confidence);
  for (const claim of result.claims) {
    console.log(`Claim: ${claim.text} (${claim.confidence})`);
    for (const ref of claim.supportingEvidence) {
      console.log(`  → evidence ${ref.evidenceId}`);
    }
  }
}
```

### 5. Replay

```typescript
const replay = await client.replayInvestigation(inv.id);
console.log(`Replay verified: ${replay.verified}`);
console.log(`Events processed: ${replay.totalEvents}`);
```

---

## Checking Status

```typescript
const status = await client.getStatus(inv.id);
console.log(status.status);          // "created" | "ready" | "running" | "completed" | "failed"
console.log(status.evidenceCount);   // number of evidence submissions
```

---

## Polling Progress

```typescript
const progress = await client.getProgress(inv.id);
for (const event of progress) {
  console.log(`[${event.timestamp}] ${event.type}`);
}
```

Progress events are returned in chronological order. Poll periodically to observe investigation advancement.

---

## Health Check

```typescript
const health = await client.health();
console.log(health.available);         // true
console.log(health.protocolVersion);   // "1.1"
console.log(health.ready);             // boolean
console.log(health.replaySupported);   // true
```

---

## Advisory Consultation

When deterministic evaluation cannot resolve an ambiguity, consult Watson for advisory analysis. This is a standalone capability — it does not require or create an investigation.

```typescript
const report = await client.advise({
  contextId: 'investigation-42',
  ambiguity: 'The evidence is inconclusive about the suspect timeline.',
  context: 'CCTV footage shows partial coverage from 22:00 to 22:30.',
});

console.log(report.consultationId);   // Unique consultation identifier
console.log(report.recommendation);    // Recommended course of action
console.log(report.reasoning);         // Why this recommendation was made
console.log(report.confidence);        // 0.0 to 1.0
console.log(report.replayAvailable);   // Always true
```

Watson advises; the Governor decides. Consultation events are immutable and replay reconstructs the report without re-calling any LLM provider.

---

## Cancelling an Investigation

```typescript
await client.cancelInvestigation(inv.id);
// Idempotent — safe to call multiple times
```

---

## Error Handling

```typescript
import {
  ProtocolError,
  InvestigationNotFoundError,
  InvalidStateError,
} from '@archetron/watson-protocol';

try {
  await client.startInvestigation('nonexistent-id');
} catch (err) {
  if (err instanceof InvestigationNotFoundError) {
    console.error(`Investigation ${err.investigationId} not found`);
  } else if (err instanceof InvalidStateError) {
    console.error(`Invalid state: ${err.message}`);
  } else if (err instanceof ProtocolError) {
    console.error(`Protocol error: ${err.message} (${err.code})`);
  }
}
```

---

## Complete Example

```typescript
import { WatsonClient } from '@archetron/watson-sdk';

async function investigate() {
  const client = new WatsonClient();

  // Create
  const inv = await client.createInvestigation();
  console.log(`Created investigation ${inv.id}`);

  // Submit evidence
  await client.submitEvidence(inv.id, {
    source: 'report',
    content: 'The device was found in the server room at 03:00.',
  });
  await client.submitEvidence(inv.id, {
    source: 'log',
    content: 'Access log shows badge #4421 at 02:55.',
  });

  // Check status
  const status = await client.getStatus(inv.id);
  console.log(`Status: ${status.status}, Evidence: ${status.evidenceCount}`);

  // Run
  const conclusion = await client.startInvestigation(inv.id);
  console.log(`Summary: ${conclusion.summary}`);
  console.log(`Confidence: ${conclusion.confidence}`);

  // Get result
  const result = await client.getResult(inv.id);
  console.log(`Claims: ${result!.claims.length}`);
  console.log(`Citations: ${result!.citations.length}`);

  // Replay
  const replay = await client.replayInvestigation(inv.id);
  console.log(`Replay verified: ${replay.verified}`);

  // Health
  const health = await client.health();
  console.log(`Engine ready: ${health.ready}`);
}

investigate().catch(console.error);
```
