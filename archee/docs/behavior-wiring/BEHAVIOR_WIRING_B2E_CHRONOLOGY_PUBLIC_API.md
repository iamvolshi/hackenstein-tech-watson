# BEHAVIOR WIRING B2E — CHRONOLOGY PUBLIC API

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Expose chronology event, event-chain, and timeline helpers through one package import surface.

Target import:

```text
from backend.arche import chronology
```

## Files Updated / Added

```text
backend/arche/chronology/__init__.py
tests/test_chronology_public_api.py
```

## Public Exports

```text
ChronologyEvent
ChronologyEventChain
TimelineEntry
build_timeline()
timeline_as_prompt_lines()
timeline_entry_from_event()
```

## Boundary

This brick is intentionally a public API boundary only.

It does not:

```text
call a model
read storage
write storage
mutate continuity packets
wire chronology into delivery
wire chronology into Brunel runtime
```

## Migration Meaning

B2B established events.

B2C established event chains.

B2D established timeline entries.

B2E establishes the public import surface before any continuity packet integration.

## Next Suggested Brick

```text
B2F — Continuity Packet Chronology Audit
```

Purpose:

```text
Map how timeline entries should enter continuity packets before changing packet code.
```
