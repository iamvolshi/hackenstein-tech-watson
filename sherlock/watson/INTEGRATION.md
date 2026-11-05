# Watson Integration Guide & FAQ

This document provides step-by-step integration instructions, frequently asked questions, and troubleshooting guidance for integrating Watson into your application.

---

## Quick Start

### 1. Install

```bash
npm install @archetron/watson-sdk
```

Requires Node.js >= 22.0.0.

### 2. Create a Client

```typescript
import { WatsonClient } from '@archetron/watson-sdk';

const client = new WatsonClient();
```

### 3. Run an Investigation

```typescript
// Create investigation
const inv = await client.createInvestigation();

// Submit evidence
await client.submitEvidence(inv.id, {
  source: 'witness',
  content: 'The suspect was seen near the entrance.',
});

// Run investigation
const conclusion = await client.startInvestigation(inv.id);

// Retrieve result
const result = await client.getResult(inv.id);
console.log(result.summary);
console.log(result.confidence);
```

That's it. See the [SDK Guide](./SDK.md) for the complete API reference.

---

## Integration Steps

### Step 1: Add Watson to Your Project

```bash
npm install @archetron/watson-sdk
```

This installs both `@archetron/watson-sdk` and its dependency `@archetron/watson-protocol`.

### Step 2: Import and Initialize

```typescript
import { WatsonClient } from '@archetron/watson-sdk';

// Basic initialization
const client = new WatsonClient();

// With custom logger
const client = new WatsonClient({
  logger: myLogger,
});
```

### Step 3: Create an Investigation

```typescript
const investigation = await client.createInvestigation();
console.log(investigation.id);      // Unique investigation identifier
console.log(investigation.status);  // "created"
```

### Step 4: Submit Evidence

```typescript
await client.submitEvidence(investigation.id, {
  source: 'cctv-camera-7',
  content: 'Camera footage shows a person entering at 22:14.',
});

await client.submitEvidence(investigation.id, {
  source: 'witness-statement',
  content: 'I saw someone matching the description near the scene.',
});
```

Each evidence submission requires:
- `source`: A string identifying where the evidence came from
- `content`: The evidence text content

### Step 5: Run the Investigation

```typescript
const conclusion = await client.startInvestigation(investigation.id);

console.log(conclusion.summary);       // Human-readable summary
console.log(conclusion.confidence);    // 0.0 to 1.0
console.log(conclusion.claims.length); // Number of extracted claims
console.log(conclusion.citations.length); // Number of evidence citations
```

### Step 6: Retrieve Results

```typescript
const result = await client.getResult(investigation.id);

if (result) {
  for (const claim of result.claims) {
    console.log(`Claim: ${claim.text}`);
    console.log(`  Status: ${claim.status}`);
    console.log(`  Confidence: ${claim.confidence}`);
    for (const ref of claim.supportingEvidence) {
      console.log(`  → Evidence: ${ref.evidenceId}`);
    }
  }
}
```

### Step 7: Verify with Replay (Optional)

```typescript
const replay = await client.replayInvestigation(investigation.id);
console.log(`Replay verified: ${replay.verified}`);
console.log(`Events processed: ${replay.totalEvents}`);
```

### Step 8: Monitor Health

```typescript
const health = await client.health();
console.log(`Available: ${health.available}`);
console.log(`Protocol: ${health.protocolVersion}`);
console.log(`Ready: ${health.ready}`);
```

### Step 9: Consult the Advisor

When deterministic evaluation cannot resolve an ambiguity, consult Watson for advisory analysis:

```typescript
const report = await client.advise({
  contextId: 'investigation-42',
  ambiguity: 'The evidence is inconclusive about the suspect timeline.',
  context: 'CCTV footage shows partial coverage from 22:00 to 22:30.',
});

console.log(`Recommendation: ${report.recommendation}`);
console.log(`Reasoning: ${report.reasoning}`);
console.log(`Confidence: ${report.confidence}`);
console.log(`Replay Available: ${report.replayAvailable}`);
```

Watson advises; the Governor decides. The consultation is recorded as an immutable event for deterministic replay.

---

## Frequently Asked Questions

### Q: What is Watson?

A: Watson is a deterministic investigation engine that processes evidence and produces structured conclusions with claims, citations, and confidence scores. It implements the Native SHERLOCK–Watson Protocol v1.1.

### Q: What are the system requirements?

A: Node.js >= 22.0.0. Watson is a pure TypeScript/JavaScript library with no external service dependencies.

### Q: Do I need to run a database or server?

A: No. Watson is an in-process library. All investigations run in memory within your application. The event store, projection engine, and replay engine are all embedded.

### Q: How do I submit evidence?

A: Use `submitEvidence(investigationId, evidence)` where evidence is `{ source: string, content: string }`. The `source` identifies where the evidence came from (e.g., "cctv", "witness", "report"). The `content` is the evidence text.

### Q: Can I submit evidence in any order?

A: Yes. Evidence can be submitted in any order and at any time before running the investigation. The investigation can be run once evidence has been submitted.

### Q: How many pieces of evidence can I submit?

A: There is no hard limit. Submit as many pieces of evidence as needed for your investigation.

### Q: What does `startInvestigation` return?

A: A `ConclusionView` containing:
- `summary`: Human-readable summary of findings
- `confidence`: Overall confidence score (0.0 to 1.0)
- `claims`: Array of extracted claims with supporting evidence references
- `citations`: Array linking claims to specific evidence
- `generatedAt`: ISO timestamp of result generation
- `replayAvailable`: Whether replay is supported (always `true`)

### Q: What is a claim?

A: A claim is an atomic assertion extracted from the evidence. Each claim has:
- `text`: The claim statement
- `status`: "supported", "unsupported", or "conflicting"
- `confidence`: Per-claim confidence score
- `supportingEvidence`: Array of evidence references with character offsets

### Q: What is a citation?

A: A citation links a specific claim to the evidence that supports it. Each citation includes the claim ID, evidence ID, and character offsets within the claim text where the evidence reference appears.

### Q: What is replay?

A: Replay reconstructs an investigation's conclusion by re-executing all stored events through the same projection pipeline. The `verified` flag indicates whether the replayed conclusion matches the original — confirming determinism.

### Q: Can I run an investigation without evidence?

A: No. `startInvestigation` will throw an `InvalidStateError` if no evidence has been submitted.

### Q: Can I run an investigation twice?

A: No. Once an investigation has been started (completed), calling `startInvestigation` again will throw an `InvalidStateError`.

### Q: How do I cancel an investigation?

A: Use `cancelInvestigation(investigationId)`. This is idempotent — calling it multiple times or on a nonexistent investigation is safe.

### Q: What errors can I expect?

A: Watson throws the following error types:
- `InvestigationNotFoundError`: The investigation ID doesn't exist
- `InvalidStateError`: The operation is invalid for the current state (e.g., running without evidence, running twice)
- `EvidenceRejectedError`: Evidence was rejected (not currently used in v1.0)
- `WatsonUnavailableError`: The engine is unavailable (not currently used in v1.0)

All errors extend `ProtocolError` and have a `code` property.

### Q: How do I check investigation status?

A: Use `getStatus(investigationId)` which returns an `InvestigationDescriptor` with:
- `id`: Investigation identifier
- `status`: Current state ("created", "ready", "running", "completed", "failed")
- `createdAt`: ISO timestamp
- `evidenceCount`: Number of evidence submissions
- `hasResult`: Whether a result is available

### Q: How do I monitor progress?

A: Use `getProgress(investigationId)` which returns an ordered array of `ProgressEvent` objects. Each event has a `type`, `timestamp`, and `investigationId`. Progress events are returned in chronological order.

### Q: What progress event types exist?

A: 10 event types:
- `investigation.created`
- `investigation.evidenceAccepted`
- `investigation.evidenceRejected`
- `investigation.claimCreated`
- `investigation.contradictionDetected`
- `investigation.timelineUpdated`
- `investigation.reasoningComplete`
- `investigation.completed`
- `investigation.replayGenerated`
- `investigation.failed`

### Q: Is Watson deterministic?

A: Yes. Given the same evidence, Watson always produces the same conclusions, claims, and confidence scores. The replay feature verifies this by re-executing all events.

### Q: Can I use Watson in a browser?

A: Watson is designed for Node.js >= 22.0.0. Browser support is not currently available.

### Q: Is Watson safe for production?

A: Yes. Watson v1.1 is a stable General Availability release with full test coverage (780 tests across 115 suites) and provider/consumer certification.

### Q: How do I log Watson's internal operations?

A: Pass a logger to the `WatsonClient` constructor:

```typescript
import { WatsonClient } from '@archetron/watson-sdk';

const client = new WatsonClient({
  logger: {
    info: (msg) => console.log(msg),
    warn: (msg) => console.warn(msg),
    error: (msg) => console.error(msg),
    debug: (msg) => console.debug(msg),
  },
});
```

### Q: What TypeScript version is required?

A: TypeScript >= 5.0. The SDK uses modern TypeScript features including `exactOptionalPropertyTypes` and `noUncheckedIndexedAccess`.

### Q: Can I use Watson with CommonJS?

A: Yes. The SDK ships CJS output and works with both CommonJS and ESM consumers via Node.js module interop.

### Q: What is the Advisor?

A: The Advisor is a Watson capability for consultation when deterministic evaluation cannot resolve an ambiguity. It accepts a `WatsonAdvisorRequest` (context ID, ambiguity description, optional context) and returns a `WatsonAdvisorReport` with a recommendation, reasoning, confidence score, and replay support. The Governor decides; Watson advises.

### Q: Does the Advisor use the LLM analyzer?

A: The current implementation uses a deterministic advisory analysis. The consultation event stores the complete request and response, ensuring replay requires zero LLM calls. An LLM-powered advisor can be added in a future release.

### Q: How do I upgrade from 1.0.0-rc.1?

A: No code changes are needed. The public API is identical between RC1 and GA. Simply update your dependency version:

```bash
npm install @archetron/watson-sdk@^1.0.0
```

### Q: Where can I find the protocol specification?

A: See [PROTOCOL.md](./PROTOCOL.md) for the complete protocol documentation including object model, lifecycle, errors, and compatibility policy.

### Q: Where can I find the SDK API reference?

A: See [SDK.md](./SDK.md) for the complete SDK developer guide with examples for every public method.

### Q: How do I report issues?

A: Report issues at the project's GitHub issue tracker. For security vulnerabilities, use the security advisory system.

---

## Troubleshooting

### Problem: `Cannot find module '@archetron/watson-sdk'`

**Cause**: The package is not installed.

**Solution**: Run `npm install @archetron/watson-sdk`

### Problem: `InvalidStateError: Cannot run investigation with no evidence`

**Cause**: You called `startInvestigation` without submitting any evidence.

**Solution**: Submit at least one piece of evidence before calling `startInvestigation`:

```typescript
await client.submitEvidence(inv.id, { source: 'x', content: 'evidence' });
await client.startInvestigation(inv.id);
```

### Problem: `InvalidStateError: Investigation already has a result`

**Cause**: You called `startInvestigation` on an investigation that has already been run.

**Solution**: Each investigation can only be run once. Create a new investigation for additional runs:

```typescript
const inv = await client.createInvestigation();
await client.submitEvidence(inv.id, { source: 'x', content: 'evidence' });
await client.startInvestigation(inv.id);
```

### Problem: `InvestigationNotFoundError`

**Cause**: You referenced an investigation ID that doesn't exist.

**Solution**: Verify the investigation ID is correct and was created with `createInvestigation`.

### Problem: Low confidence scores

**Cause**: The evidence may be too sparse or not clearly support the claims.

**Solution**: Submit more evidence with clearer connections between pieces. Each piece of evidence should contain specific, verifiable information.

### Problem: Replay verification fails

**Cause**: This should not happen in normal operation. If replay verification fails, it indicates a bug.

**Solution**: Report the issue with the investigation ID and evidence used.

---

## Best Practices

1. **Submit all evidence before running**: Collect all available evidence, then run the investigation once.

2. **Use descriptive evidence sources**: Use meaningful source identifiers (e.g., "cctv-camera-7", "witness-john-doe") rather than generic ones.

3. **Handle errors explicitly**: Always wrap protocol calls in try/catch and handle `InvestigationNotFoundError` and `InvalidStateError` appropriately.

4. **Check health before use**: Call `health()` to verify the engine is available and ready.

5. **Use replay for verification**: After running an investigation, use replay to verify determinism.

6. **Monitor progress events**: Use `getProgress` to track investigation advancement in long-running scenarios.

7. **Cancel unused investigations**: Use `cancelInvestigation` for investigations that are no longer needed to free resources.

8. **Log with a custom logger**: Pass a logger to `WatsonClient` for observability in production.

---

## Migration Guide: RC1 to GA

No code changes are required. The public API is identical between 1.0.0-rc.1 and 1.0.0.

To upgrade:

```bash
npm install @archetron/watson-sdk@^1.0.0
```

Or update your `package.json`:

```json
{
  "dependencies": {
    "@archetron/watson-sdk": "^1.0.0",
    "@archetron/watson-protocol": "^1.0.0"
  }
}
```
