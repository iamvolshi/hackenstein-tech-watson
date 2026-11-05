# BEHAVIOR WIRING B2I — CONTINUITY COMPOSE TIMELINE PARAMETER AUDIT

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Decide whether the one-call continuity compose helper should accept an optional chronology timeline.

Audit only.

No compose helper code is changed in this brick.

## Current State

Current chronology path:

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

Current compose helper:

```text
backend/arche/continuity_packet_compose.py
```

Current compose helper does not accept timeline input.

Current low-level continuity builder already accepts optional timeline carry.

## Decision

The compose helper should accept optional timeline input.

Reason:

```text
Most downstream callers should not need to manually assemble the entire continuity spine just to include a chronology timeline.
```

But timeline construction must remain outside the compose helper.

Compose should only carry already-built timeline entries.

## Proposed API

Target helper signature addition:

```text
timeline: tuple[TimelineEntry, ...] | list[TimelineEntry] | None = None
```

Target call path:

```text
compose_continuity_handoff_packet(..., timeline=timeline)
        ↓
build_continuity_handoff_packet(..., timeline=timeline)
        ↓
ContinuityHandoffPacket.timeline
```

## Non-goals

The compose helper must not:

```text
build events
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

## Required Tests For Next Brick

Add coverage that verifies:

```text
compose_continuity_handoff_packet still works without timeline
compose_continuity_handoff_packet accepts already-built timeline
payload contains chronology.timeline
payload contains chronology.timeline_lines
summary contains timeline_count
consumer sees timeline_count and timeline_lines
```

## Risk

Risk:

```text
compose helper becomes a god helper.
```

Mitigation:

```text
Only pass timeline through.
Do not build chronology inside compose.
Do not infer chronology inside compose.
```

## Next Suggested Brick

```text
B2J — Continuity Compose Timeline Parameter
```

Scope:

```text
Add optional timeline parameter to compose helper and tests only.
No runtime wiring.
No model calls.
No storage.
```
