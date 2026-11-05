# BEHAVIOR WIRING B2K — CHRONOLOGY MAP SYNC

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Update ENGINE_MAP after the Chronos migration bricks made chronology active.

## Files Updated / Added

```text
ENGINE_MAP.md
BEHAVIOR_WIRING_B2K_CHRONOLOGY_MAP_SYNC.md
```

## Map Updates

ENGINE_MAP now records chronology as active rather than merely planned.

Active chronology homes:

```text
backend/arche/chronology/event.py
backend/arche/chronology/event_chain.py
backend/arche/chronology/timeline.py
backend/arche/chronology/__init__.py
```

Continuity timeline carry homes:

```text
backend/arche/continuity_packet_from_state.py
backend/arche/continuity_packet_compose.py
backend/arche/continuity_packet_surface.py
backend/arche/continuity_consumer.py
```

## Active Wiring Added

```text
chronology event chain -> timeline:  backend/arche/chronology/timeline.py
continuity packet -> consumer view:  backend/arche/continuity_consumer.py
```

## Boundary

This brick is map-only.

It does not:

```text
change runtime code
change tests
wire Brunel runtime
call a model
read storage
write storage
infer consequences
```

## Migration Meaning

The map now reflects the green Chronos migration path:

```text
ChronologyEvent
        ↓
ChronologyEventChain
        ↓
TimelineEntry
        ↓
compose_continuity_handoff_packet(..., timeline=timeline)
        ↓
ContinuityHandoffPacket chronology carry
        ↓
ContinuityConsumerView timeline surface
```

## Next Suggested Brick

```text
B2L — Chronos Migration Checkpoint Audit
```

Purpose:

```text
Freeze the completed Chronos migration work before consequence-engine design.
```
