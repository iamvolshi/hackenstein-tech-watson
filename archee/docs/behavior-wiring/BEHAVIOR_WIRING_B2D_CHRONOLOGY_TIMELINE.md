# BEHAVIOR WIRING B2D — CHRONOLOGY TIMELINE PRIMITIVE

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Add a read-only chronology timeline primitive for the Brunel Chronos migration.

This transforms:

```text
ChronologyEventChain
```

into:

```text
TimelineEntry
TimelineEntry
TimelineEntry
```

without continuity packet wiring.

## Files Added

```text
backend/arche/chronology/timeline.py
tests/test_chronology_timeline.py
```

## Primitives Added

```text
TimelineEntry
timeline_entry_from_event()
build_timeline()
timeline_as_prompt_lines()
```

## Behavior Added

Timeline entries preserve existing event-chain order and add a 1-based timeline position.

A timeline entry can produce:

```text
plain dictionary
compact prompt line
```

## Boundary

This brick is intentionally inert.

It does not:

```text
call a model
read storage
write storage
sort events by clock time
mutate continuity packets
wire into delivery
wire into Brunel runtime
```

## Migration Meaning

B2B established events.

B2C established event chains.

B2D establishes timeline rendering from an ordered chain.

Migration order now stands:

```text
Events complete.
Event chains complete.
Timeline primitive complete.
Continuity packet integration next.
Consequences later.
```

## Next Suggested Brick

```text
B2E — Chronology Public API Facade
```

Purpose:

```text
Expose event, event-chain, and timeline helpers through one chronology import surface before continuity packet wiring.
```
