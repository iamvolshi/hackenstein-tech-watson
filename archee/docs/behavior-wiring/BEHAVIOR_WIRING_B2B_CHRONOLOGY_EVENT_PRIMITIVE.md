# BEHAVIOR WIRING B2B — CHRONOLOGY EVENT PRIMITIVE

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Create the first inert chronology event primitive for the Brunel Chronos migration.

This is the first code brick after the B2 chronology migration audit and B2A package map reservation.

## Files Added

```text
backend/arche/chronology/event.py
backend/arche/chronology/__init__.py
tests/test_chronology_event.py
```

## Primitive Added

```text
ChronologyEvent
```

## Boundary

This brick is intentionally inert.

It does not:

```text
call a model
write storage
read storage
build a timeline
mutate continuity packets
wire into delivery
wire into Brunel runtime
```

## Behavior Added

A chronology event can now hold:

```text
event_id
title
summary
source
occurred_at
confidence
tags
metadata
```

It can produce:

```text
plain dictionary
compact prompt line
```

## Migration Meaning

This establishes the first ARCHE-owned event unit.

The migration rule remains:

```text
Events first.
Timeline second.
Continuity packet integration third.
Consequences fourth.
```

## Note

The package marker was created as an empty `__init__.py` because the connector blocked the attempted re-export file. Importing directly from `backend.arche.chronology.event` is the current proven path.

## Next Suggested Brick

```text
B2C — Chronology Event Chain Primitive
```

Purpose:

```text
Represent ordered event chains without timeline rendering or continuity packet wiring.
```
