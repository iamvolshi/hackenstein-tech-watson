# Behavior Wiring B2A — Chronology Package Map

Status: map reservation added.

## Purpose

Reserve a clean ARCHEngine home for Brunel Chronos migration work before adding runtime behavior.

```text
backend/arche/chronology/
```

## Boundary

Chronology is for ARCHE-owned historical continuity primitives.

It should own:

```text
events
event chains
timelines
later consequence timelines
```

It should not own:

```text
model wording
provider calls
storage clients
frontend behavior
Brunel deployment glue
```

## Migration Order

```text
Events first.
Timeline second.
Continuity packet integration third.
Consequences fourth.
```

## Files Updated

```text
ENGINE_MAP.md
```

## Runtime Scope

No runtime code added.
No package created yet.
No imports changed.
No behavior wired.

## Reason

The Brunel Chronos handoff identifies the key architectural shift:

```text
Memory is not the core unit.
Event is the core unit.
```

The map now reserves chronology as the proper ARCHEEngine home before implementation starts.
