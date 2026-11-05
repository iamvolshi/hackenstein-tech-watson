# BEHAVIOR WIRING B4E — CONSEQUENCE TIMELINE PUBLIC API

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Expose consequence timeline primitives and helpers through the consequence package public API.

## Files Updated / Added

```text
backend/arche/consequence/__init__.py
tests/test_result_public_api.py
BEHAVIOR_WIRING_B4E_CONSEQUENCE_TIMELINE_PUBLIC_API.md
```

## Public API Exports

```text
ConsequenceRecord
ConsequenceChain
ConsequenceTimelineEntry
build_consequence_timeline
consequence_timeline_as_prompt_lines
consequence_timeline_entry_from_record
```

## Boundary Preserved

No runtime wiring.
No continuity packet wiring.
No chronology timeline wiring.
No storage.
No inference.
No model calls.

## Next Safe Brick After Green

```text
B4F — ENGINE_MAP Consequence Timeline Sync
```

Scope:

```text
Map-only.
No runtime code.
```
