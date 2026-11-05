# Changelog

## Version 1.1.0 — 2026-07-30

### Advisor Integration (OCME-030)

Added the `watson.advise` MCP tool and supporting contracts for ARCHESTRATOR integration. Watson advises; the Governor decides.

**Protocol:**
- New `WatsonAdvisorRequest` type: `contextId`, `ambiguity`, `context`
- New `WatsonAdvisorReport` type: `consultationId`, `contextId`, `recommendation`, `reasoning`, `confidence`, timestamps, `replayAvailable`
- Extended `IWatsonProtocol` with `advise()` operation (10th operation)

**Events:**
- New event type `advisor.consulted` with `AdvisorConsultedPayload` capturing full request/response
- Projection handles `advisor.consulted` as audit record (no state change)

**SDK:**
- `WatsonClient.advise()`: validates request, emits immutable consultation event, returns report
- Full replay support: consultation event stores complete exchange, zero LLM calls required on replay

**MCP:**
- New `watson.advise` tool (10th Watson tool) accepting `contextId`, `ambiguity`, optional `context`
- Returns formatted `Watson Advisor Report` with recommendation, reasoning, confidence, replay flag

**Certification:**
- MCP consumer certification updated to expect 10 tools including `watson_advise`
- Advisor certification tests: valid request, minimal request, empty contextId error, empty ambiguity error
- Standalone certification runner updated with advisor test cases

### Repository Statistics (1.1.0)

| Metric | Count |
|--------|-------|
| Packages | 25 (2 public, 23 internal) |
| Workspaces | 25 |
| Test suites | 115 |
| Tests | 780 |
| Protocol operations | 10 |
| Release version | 1.1.0 |

### Runtime Integrity Hardening (OCME-031)

Restored Watson's deterministic replay guarantees and completed runtime hardening.

**Deterministic Identity:**
- Evidence IDs: `Date.now()` + `Math.random()` replaced with SHA-256 hash of `investigationId + source + content`
- Claim IDs: `Date.now()` + module-counter replaced with SHA-256 hash of `evidenceId + text + ordinal`
- Investigation IDs: `Date.now()` + counter replaced with `crypto.randomUUID()` (no Math.random or Date.now)
- EvidenceNormalizer: non-deterministic ID generation replaced with deterministic hash of `investigationId + source + content + timestamp`

**Health Monitoring:**
- Health registration: removed `0 as never` placeholder cast, uses `HealthCheckType.Diagnostic`
- InvestigationHealthCheck: replaced no-op `count >= 0` with meaningful projection consistency check
- SubscriptionHandle: `isActive()` now reports actual subscription state via `registry.isRegistered()` instead of global subscriber count

**Cancellation:**
- `cancelInvestigation()`: implemented proper state transition via `investigation.cancelled` event
- Emits `InvestigationCancelledPayload` with timestamp
- Leaves investigation in `failed` terminal state
- Fully idempotent across nonexistent, already-cancelled, and terminal-state investigations

**Type Safety:**
- Removed all `as never` casts in SDK: `as InvestigationId` for investigation IDs, `as ClaimStatus` for claim statuses
- FilesystemProvider config: replaced unchecked `as` casts with type-safe `coerceString`, `coerceBoolean`, `coerceNumber`, `coerceStringArray` validators
- FilesystemProvider: all `readdirSync`/`statSync`/`readFileSync` converted to async `readdir`/`stat`/`readFile` from `node:fs/promises`
- EventStore interface: `loadAll` and `loadAllRecords` return `readonly` arrays to enforce immutability
- InMemoryEventStore: `deepFreeze` returns `Readonly<T>` ensuring immutable event snapshots

**Code Deduplication:**
- Consolidated 3 duplicate `deepFreeze` implementations into `@archetron/watson-foundation`
- Configuration, Health, and Persistence packages now re-export from foundation
- Added `@archetron/watson-foundation` dependency to health and configuration packages

**Package Cleanup:**
- gateway, ontology, verifier, api, cli: all converted from bare `export {}` to documented placeholders

**Documentation:**
- Protocol version bumped to 1.1 (10th operation: `advise()`)
- Added explicit deterministic replay guarantee to PROTOCOL.md and protocol README
- Updated all documentation references from v1.0 to v1.1
- Updated package versions across all 7 published packages

**New Tests:**
- Deterministic evidence ID replay across separate handler instances
- Deterministic claim ID generation and differentiation
- Investigation cancellation state transitions
- Concurrent append sequence numbering integrity
- Event replay payload and ID preservation
- Immutable event snapshots from loadAll
- Subscription isActive lifecycle (active, unsubscribed, disposed, isolation)
- Filesystem provider invalid configuration validation
- EvidenceNormalizer deterministic ID generation and differentiation

## Version 1.0.0 — 2026-07-29

### Package Scope Correction

Corrected the Watson public npm package scope from the unintended `@watson-foundation` namespace to the official `@archetron` namespace. No runtime behavior or public protocol semantics changed.

All packages renamed:
- `@watson-foundation/protocol` → `@archetron/watson-protocol`
- `@watson-foundation/watson-sdk` → `@archetron/watson-sdk`
- `@watson-foundation/watson-mcp` → `@archetron/watson-mcp`
- All internal packages: `@watson-foundation/*` → `@archetron/watson-*`

**General Availability Release**

Watson Version 1.0.0 is the first stable production release of the Watson investigation engine and Native SHERLOCK–Watson Protocol.

### Foundation

- Runtime kernel with service lifecycle management
- Event store with in-memory and file-based persistence implementations
- Event sourcing infrastructure: factory, envelope, serialization
- CQRS command dispatch with registration, middleware, and validation
- Projection engine with incremental and full rebuild support
- Deterministic replay engine for event-sourced state reconstruction
- Dependency injection container with scoped, singleton, and transient lifetimes
- Layered configuration system with validation and immutability
- Pub/sub event bus with priority, filtering, and subscription management
- Modular startup/shutdown lifecycle with dependency graph resolution
- Health check framework with liveness, readiness, and diagnostics
- Scheduler with delayed tasks, recurring tasks, and cancellation
- Logger abstractions with console and no-op implementations
- Shared infrastructure: container, event-bus, configuration, projections, replay

### Investigations

- Investigation domain model with projection-based state management
- Evidence analyzer with claim extraction and citation generation
- Full lifecycle: create, add evidence, run, complete, cancel
- State machine: `created → ready → running → completed | failed`
- Health checks integrated with the investigation engine
- Deterministic claim extraction and confidence scoring

### Protocol

- **Native SHERLOCK–Watson Protocol v1.0** (`@archetron/watson-protocol`)
- 9 protocol operations defined in `IWatsonProtocol` interface
- Complete object model: `InvestigationDescriptor`, `EvidenceDescriptor`, `ConclusionView`, `ClaimView`, `CitationView`, `ProgressEvent`, `ReplayResult`, `HealthResponse`
- Lifecycle enums: `InvestigationStatus` (5 states), `ClaimStatus` (3 states)
- Progress event types: 10 event types covering the full lifecycle
- Error hierarchy: `ProtocolError` → `InvestigationNotFoundError`, `InvalidStateError`, `EvidenceRejectedError`, `WatsonUnavailableError`
- Protocol version constant (`1.0`)
- Zero-dependency contract package

### SDK

- **Watson SDK** (`@archetron/watson-sdk`)
- Certified `WatsonClient` implementing `IWatsonProtocol`
- Progress collector with internal-to-protocol event mapping
- Client options with logger and configuration support
- Full integration test coverage

### Certification

- Provider certification test suite (8 test files, 85+ certification tests)
- Operation certification: validates all 9 protocol operations
- Model certification: validates all protocol object shapes
- Progress certification: validates event ordering and completeness
- Error certification: validates all error types and codes
- Boundary certification: validates public API surface
- Independence certification: validates package isolation
- Performance certification: validates operation latencies
- Protocol contract certification: validates version, enums, errors
- Consumer integration certification: validates end-to-end consumption via reference consumer

### Repository Statistics (1.0.0)

| Metric | Count |
|--------|-------|
| Packages | 24 (2 public, 22 internal) |
| Workspaces | 25 (packages, apps, examples) |
| Test suites | 109 |
| Tests | 680 |
| Protocol operations | 9 |
| Release version | 1.0.0 |

### Release Candidate 1 — 2026-07-29

*Initial release candidate. See above for cumulative features.*
