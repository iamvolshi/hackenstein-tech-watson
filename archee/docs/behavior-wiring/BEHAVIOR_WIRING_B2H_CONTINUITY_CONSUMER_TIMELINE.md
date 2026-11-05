# BEHAVIOR WIRING B2H — CONTINUITY CONSUMER TIMELINE SURFACE

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Expose carried timeline information through the continuity consumer view.

This lets downstream prompt/context consumers see chronology lines without importing internal continuity packet modules.

## Files Updated / Added

```text
backend/arche/continuity_consumer.py
tests/test_continuity_consumer.py
```

## Behavior Added

ContinuityConsumerView now carries:

```text
timeline_count
timeline_lines
```

Prompt lines now include:

```text
timeline_count=<count>
```

and then any carried timeline lines.

## Boundary

This brick does not:

```text
build chronology events
build event chains
build timelines
call a model
read storage
write storage
change delivery text
change state or mode
wire into Brunel runtime
```

It only consumes public payload, summary, and ids dictionaries.

## Migration Meaning

The Chronos timeline path is now visible to downstream consumers:

```text
ChronologyEvent
        ↓
ChronologyEventChain
        ↓
TimelineEntry
        ↓
ContinuityHandoffPacket chronology carry
        ↓
ContinuityConsumerView timeline surface
```

## Next Suggested Brick

```text
B2I — Continuity Compose Timeline Parameter Audit
```

Purpose:

```text
Decide whether compose_continuity_handoff_packet should accept an optional timeline parameter.
```
