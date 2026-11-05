# BEHAVIOR WIRING B3C — CONSEQUENCE RECORD

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Add the first inert consequence primitive.

## File Added

```text
backend/arche/consequence/consequence.py
```

## Primitive Added

```text
ConsequenceRecord
```

## Behavior

A record can hold:

```text
consequence_id
event_id
outcome
behavior_change
source
confidence
metadata
```

It can produce:

```text
plain dictionary
compact prompt line
```

## Boundary

This brick is inert.

It does not:

```text
infer consequences
call a model
read storage
write storage
wire into chronology
wire into continuity
wire into delivery
```
