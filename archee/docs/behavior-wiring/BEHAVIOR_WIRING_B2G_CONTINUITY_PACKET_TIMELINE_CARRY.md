# BEHAVIOR WIRING B2G — CONTINUITY PACKET TIMELINE CARRY

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Carry already-built chronology timeline entries inside the continuity handoff packet.

This is transport only.

Continuity packets now carry chronology, but they do not build chronology.

## Files Updated / Added

```text
backend/arche/continuity_packet_from_state.py
backend/arche/continuity_packet_surface.py
tests/test_continuity_packet_timeline_carry.py
```

## Behavior Added

ContinuityHandoffPacket now has optional:

```text
timeline
```

Payload now includes:

```text
chronology.timeline
chronology.timeline_lines
```

Summary now includes:

```text
timeline_count
has_timeline
```

## Boundary

This brick does not:

```text
build events
build event chains
build timelines
sort events
infer consequences
call a model
read storage
write storage
change delivery text
change state or mode
wire into Brunel runtime
```

## Ownership Rule

Chronology owns chronology construction.

Continuity owns transport.

Model owns wording.

## Migration Meaning

The Chronos migration has now crossed the first bridge into continuity without making the model responsible for time or events.

Current path:

```text
ChronologyEvent
        ↓
ChronologyEventChain
        ↓
TimelineEntry
        ↓
ContinuityHandoffPacket chronology carry
```

## Next Suggested Brick

```text
B2H — Continuity Consumer Timeline Surface
```

Purpose:

```text
Expose timeline count and prompt lines through the continuity consumer view.
```
