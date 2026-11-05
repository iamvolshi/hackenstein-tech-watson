# BEHAVIOR WIRING B2J — CONTINUITY COMPOSE TIMELINE PARAMETER

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Allow the one-call continuity compose helper to carry an already-built chronology timeline.

This is pass-through only.

## Files Updated / Added

```text
backend/arche/continuity_packet_compose.py
tests/test_continuity_packet_compose.py
```

## Behavior Added

`compose_continuity_handoff_packet()` now accepts optional:

```text
timeline
```

The helper passes this timeline into:

```text
build_continuity_handoff_packet(..., timeline=timeline)
```

## Boundary

This brick does not:

```text
build chronology events
build event chains
build timelines
sort events
infer consequences
call a model provider
read storage
write storage
change delivery text
change state or mode
wire into Brunel runtime
```

## Migration Meaning

The convenient compose path can now carry Chronos data without making the model responsible for continuity.

Current path:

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
B2K — Chronology Map Sync
```

Purpose:

```text
Update ENGINE_MAP with active chronology primitives and continuity timeline carry.
```
