# BEHAVIOR WIRING B4F — ENGINE MAP CONSEQUENCE TIMELINE SYNC

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Sync ENGINE_MAP with the active consequence timeline surface.

## Files Updated / Added

```text
ENGINE_MAP.md
BEHAVIOR_WIRING_B4F_ENGINE_MAP_CONSEQUENCE_TIMELINE_SYNC.md
```

## Map Updates

ENGINE_MAP now recognizes:

```text
Consequence timeline -> backend/arche/consequence/timeline.py
Consequence public API -> backend/arche/consequence/__init__.py
consequence chain -> timeline -> backend/arche/consequence/timeline.py
```

## Boundary Preserved

Map-only.

No runtime code.
No tests.
No continuity packet wiring.
No chronology timeline wiring.
No storage.
No inference.
No model calls.

## Next Safe Brick After Green

```text
B4G — Consequence Timeline Checkpoint Audit
```

Scope:

```text
Audit/checkpoint only.
Freeze B4 through B4F before any continuity discussion.
```
