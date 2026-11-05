# BEHAVIOR WIRING B3A — CONSEQUENCE ENGINE DESIGN AUDIT

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define the consequence layer before adding consequence behavior.

This follows the Chronos migration checkpoint.

Current Chronos can represent:

```text
Event
↓
Event
↓
Event
```

The next missing layer is:

```text
Event
↓
Consequence
↓
Event
↓
Consequence
```

## Design Rule

A consequence is not the same as an event.

```text
Event = what happened.
Consequence = what changed because it happened.
```

## Target Shape

The minimum consequence primitive should represent:

```text
Decision / Event
↓
Outcome
↓
Behavior Change
```

## Proposed Homes

```text
backend/arche/consequence/consequence.py
backend/arche/consequence/consequence_chain.py
backend/arche/consequence/__init__.py
```

## Non-goals

This phase must not:

```text
wire into continuity packets
wire into delivery
call a model
read storage
write storage
infer consequences automatically
change chronology behavior
change state or mode
```

## Migration Meaning

Chronos gave ARCHE event continuity.

The consequence layer should give ARCHE awareness of what changed across time.

Human framing:

```text
Awareness of consequences across time.
```

## Batch Boundary

The B3 batch may add inert primitives and tests only.

It must stop before:

```text
continuity packet consequence carry
consumer consequence surface
runtime consequence inference
journal persistence
```
