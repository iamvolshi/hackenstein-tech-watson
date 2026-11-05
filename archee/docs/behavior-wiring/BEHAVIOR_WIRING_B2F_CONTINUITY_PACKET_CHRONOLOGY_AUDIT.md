# BEHAVIOR WIRING B2F — CONTINUITY PACKET CHRONOLOGY AUDIT

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Audit how chronology timeline entries should enter continuity packets before changing packet code.

This is an audit-only bridge between the new chronology primitives and the existing continuity handoff packet.

## Current Chronology Track

```text
ChronologyEvent
        ↓
ChronologyEventChain
        ↓
TimelineEntry
```

Current public import surface:

```text
from backend.arche import chronology
```

## Current Continuity Packet State

Current packet builder file:

```text
backend/arche/continuity_packet_from_state.py
```

Current packet read surface:

```text
backend/arche/continuity_packet_surface.py
```

Current continuity packet fields include:

```text
packet_id
state_id
mode_id
authorized
authority_source
confidence
pressure
core_packet_id
trust_packet_id
model_request_id
model_result_id
delivery_text
meaning_ids
myth_ids
seed_ids
seed_archive_packet_id
continuity_path
metadata
```

Current payload sections:

```text
state
continuity
metadata
```

There is no chronology or timeline section yet.

## Recommended Integration Shape

Add chronology as a read-only optional section inside the continuity packet payload.

Target packet field:

```text
timeline: list[TimelineEntry]
```

Target payload shape:

```text
{
  "state": {...},
  "continuity": {...},
  "chronology": {
    "timeline": [
      {
        "position": 1,
        "event_id": "...",
        "title": "...",
        "summary": "...",
        "occurred_at": "...",
        "source": "...",
        "metadata": {...}
      }
    ],
    "timeline_lines": [
      "timeline:1|event:...|when:...|title:...|summary:..."
    ]
  },
  "metadata": {...}
}
```

## Recommended Builder Rule

Chronology should be optional at packet build time.

Target builder input:

```text
timeline: tuple[TimelineEntry, ...] | None = None
```

Default:

```text
no timeline supplied → empty timeline
```

Reason:

```text
Existing continuity tests must keep passing.
Chronology should enrich the packet, not become required everywhere immediately.
```

## Recommended Summary Rule

Add only counts and presence to summary.

Target summary additions:

```text
timeline_count
has_timeline
```

Do not put full timeline content into the lightweight summary.

## Recommended IDs Rule

Do not add timeline content to `continuity_packet_ids()` yet.

If needed later, add:

```text
event_ids
```

But this should wait until chronology integration is stable.

## Boundaries To Preserve

Chronology packet integration must not:

```text
call a model
read storage
write storage
sort events by clock time
infer consequences
change delivery text
change state or mode
require Brunel runtime
```

It should only carry already-built timeline entries forward.

## Risk

Primary risk:

```text
Continuity packet becomes another god object.
```

Mitigation:

```text
Only carry chronology as read-only payload.
Keep building logic in backend/arche/chronology/.
Keep continuity packet responsible for transport, not chronology reasoning.
```

## Recommended Next Brick

```text
B2G — Continuity Packet Timeline Carry
```

Purpose:

```text
Add optional timeline carry to ContinuityHandoffPacket and read surface.
```

Scope for B2G:

```text
optional field only
payload section only
summary count only
tests only around inert packet transport
no timeline construction inside continuity packet builder
```
