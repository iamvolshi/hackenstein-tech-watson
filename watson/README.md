# ARCHETRON

Deterministic runtime infrastructure for ARCHESTRA systems.

Watson provides a certified investigation engine and SDK for building evidence-based reasoning systems. It implements the **Native SHERLOCK–Watson Protocol** (v1.1), a contract that defines how investigations are created, evidence is submitted, conclusions are reached, and results are replayed.

---

## Philosophy

Watson is built on five principles:

- **Deterministic** — Same inputs always produce the same outputs. Investigations are replayable.
- **Immutable** — Events, evidence, and results are immutable once recorded. State transitions are explicit.
- **Observable** — Every operation produces structured progress events. Nothing happens silently.
- **Testable** — Every public behavior has automated tests. The SDK is provider-certified.
- **Explicit** — No hidden behavior, no magic configuration. Dependencies are injected.

---

## Repository Layout

```
apps/
  watson-mvp/            Interactive CLI evidence investigation console

examples/
  quickstart.ts          Minimal SDK quickstart example
  reference-consumer/    Standalone reference consumer (depends only on public packages)

packages/
  protocol/              @archetron/watson-protocol — public API contract (v1.1)
  watson-sdk/            @archetron/watson-sdk — certified client library

  commands/              CQRS command dispatch, registration, middleware
  configuration/         Layered configuration with validation
  container/             DI container with scoped lifetimes
  event-bus/             Publish/subscribe event dispatch
  events/                Event store, factory, envelope abstractions
  foundation/            Core building blocks and value objects
  gateway/               External communication contracts
  health/                Health check and diagnostic framework
  investigations/        Investigation domain: projection, analyzer, handlers
  logging/               Logging abstractions and console logger
  modules/               Modular startup/shutdown lifecycle
  ontology/              Shared domain modeling primitives
  persistence/           Event store implementations (in-memory, file)
  projections/           Event-sourced projection engine
  replay/                Deterministic replay engine
  runtime/               Execution kernel and lifecycle
  scheduler/             Time abstractions and scheduling
  verifier/              Generic verification framework

  api/                   External API infrastructure
  cli/                   Developer tooling and diagnostics
```

---

## Quick Start

```bash
# Install dependencies
npm install

# Build all packages
npm run build

# Run all tests (109 suites, 680 tests)
npm test

# Lint all files
npm run lint
```

### Using the SDK

```typescript
import { WatsonClient } from '@archetron/watson-sdk';

const client = new WatsonClient();

// Create an investigation
const inv = await client.createInvestigation();

// Submit evidence
await client.submitEvidence(inv.id, {
  source: 'witness',
  content: 'The suspect was seen near the entrance at 10:15 PM.',
});

// Run the investigation
const conclusion = await client.startInvestigation(inv.id);

console.log(conclusion.summary);       // "Based on 1 piece of evidence..."
console.log(conclusion.confidence);    // 0.6
console.log(conclusion.claims);        // Extracted claims with supporting evidence
console.log(conclusion.citations);     // Source citations for each claim
```

---

## Protocol Overview

The **Native SHERLOCK–Watson Protocol** (v1.1) is the contract between Watson providers and consumers. It defines:

- **Operations**: 9 protocol methods (`createInvestigation`, `submitEvidence`, `startInvestigation`, `getStatus`, `getProgress`, `getResult`, `replayInvestigation`, `cancelInvestigation`, `health`)
- **Models**: `InvestigationDescriptor`, `EvidenceDescriptor`, `ConclusionView`, `ClaimView`, `CitationView`, `ProgressEvent`, `ReplayResult`, `HealthResponse`
- **States**: `created → ready → running → completed | failed`
- **Errors**: `ProtocolError`, `InvestigationNotFoundError`, `InvalidStateError`, `EvidenceRejectedError`, `WatsonUnavailableError`

See [PROTOCOL.md](./PROTOCOL.md) for full documentation.

---

## Documentation

| Document | Description |
|----------|-------------|
| [SDK.md](./SDK.md) | SDK developer guide with examples for every public method |
| [PROTOCOL.md](./PROTOCOL.md) | Protocol v1.1 specification: lifecycle, models, errors |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Repository layout and architectural philosophy |
| [INTEGRATION.md](./INTEGRATION.md) | Integration guide and FAQ for consumers |
| [CHANGELOG.md](./CHANGELOG.md) | Release history and version notes |
| [COMPATIBILITY.md](./COMPATIBILITY.md) | Semantic versioning and compatibility policy |
| [SUPPORT.md](./SUPPORT.md) | Support policy and maintenance branch |
| [CONTRIBUTING.md](./CONTRIBUTING.md) | How to contribute to Watson |

---

## Testing

Tests are colocated with each package:

```
packages/<name>/tests/
```

Run all tests:

```bash
npm test
```

Tests use Jest with ts-jest. All 108 test suites and 670+ tests must pass before release.

---

## Build

```bash
npm run build
```

Produces `dist/` directories with compiled JavaScript, TypeScript declarations, and source maps.

---

## License

MIT — see [LICENSE](./LICENSE).
