# BEHAVIOR WIRING B2C — CHRONOLOGY EVENT CHAIN

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Add an inert ordered event-chain primitive for the Brunel Chronos migration.

This brick supports the Chronos target shape:

```text
Event
↓
Event
↓
Event
```

without timeline rendering or continuity packet wiring.

## Files Added

```text
backend/arche/chronology/event_chain.py
tests/test_chronology_event_chain.py
```

## Primitive Added

```text
ChronologyEventChain
```

## Behavior Added

A chain now holds:

```text
chain_id
events
source
metadata
```

It can produce:

```text
event ids in chain order
prompt lines in chain order
plain dictionary
```

## Boundary

This brick is inert.

It does not:

```text
call a model
read storage
write storage
build a timeline
sort events
mutate continuity packets
wire into delivery
wire into Brunel runtime
```

## Migration Meaning

This gives ARCHEEngine a first event-chain object before timeline construction.

Migration order remains:

```text
Events first.
Event chains second.
Timeline third.
Continuity packet integration fourth.
Consequences fifth.
```

## Current Proven Imports

```text
from backend.arche.chronology.event import ChronologyEvent
from backend.arche.chronology.event_chain import ChronologyEventChain
```

## Next Suggested Brick

```text
B2D — Chronology Timeline Primitive
```

Purpose:

```text
Render event chains as oldest-to-newest timeline entries without continuity packet wiring.
```
