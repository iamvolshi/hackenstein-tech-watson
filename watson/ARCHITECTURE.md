# Architecture

ARCHETRON provides the deterministic runtime substrate for ARCHESTRA systems.

---

## Layered Architecture

```
Applications (watson-mvp, SHERLOCK, CHIMERA, ...)
       │
       │  Native SHERLOCK–Watson Protocol (v1.1)
       ▼
┌─────────────────────────────────────────┐
│           Watson SDK                    │
│  @archetron/watson-sdk         │
│                                         │
│  WatsonClient — certified provider     │
│  implementation of IWatsonProtocol     │
└──────────┬──────────────────────────────┘
           │
           ▼
┌─────────────────────────────────────────┐
│     Domain & Infrastructure Layer      │
│                                         │
│  investigations   ───  projection      │
│  commands         ───  dispatch        │
│  events           ───  store           │
│  persistence      ───  replay          │
│  health           ───  diagnostics     │
│  scheduler        ───  clock           │
│  logging          ───  telemetry       │
│  modules          ───  lifecycle       │
│  runtime          ───  kernel          │
└──────────┬──────────────────────────────┘
           │
           ▼
┌─────────────────────────────────────────┐
│        Shared Infrastructure           │
│                                         │
│  event-bus     ───  pub/sub dispatch   │
│  container     ───  DI / IoC           │
│  configuration ───  layered config     │
│  projections   ───  state rebuild      │
│  replay        ───  deterministic      │
└─────────────────────────────────────────┘
```

---

## Key Architectural Decisions

### Event Sourcing

All state changes are recorded as immutable events in an event store. Projections rebuild current state by replaying events. This enables:

- **Deterministic replay**: Re-running events produces identical results
- **Auditability**: Every state change has a complete audit trail
- **Temporal queries**: Investigate state at any point in time

### Command-Query Separation (CQRS)

Commands that mutate state (create, add evidence, run) are dispatched through a `CommandDispatcher`. Queries (status, progress, result) read from the current projection or event store directly.

### Dependency Injection

All dependencies are injected through a container or explicit constructor parameters. No global state, no singletons, no service locator pattern.

### Protocol Independence

The `@archetron/watson-protocol` package is the sole contract between providers and consumers. It has zero dependencies. Any provider implementing `IWatsonProtocol` is interchangeable.

---

## Package Dependency Graph

```
protocol (zero dependencies)
  ↑
watson-sdk
  ├── investigations
  ├── commands
  ├── events
  ├── persistence
  ├── replay
  ├── logging
  ├── scheduler
  └── health
```

Public packages (`protocol`, `watson-sdk`) are at the top. Infrastructure packages form the foundation.

---

## Certification

The SDK undergoes provider certification testing to verify:

1. All 9 protocol operations are correctly implemented
2. All protocol models are faithfully represented
3. No internal types leak through the public API
4. Protocol version is consistent
5. Provider independence is maintained

See `packages/watson-sdk/tests/certification/` for the certification test suite.
