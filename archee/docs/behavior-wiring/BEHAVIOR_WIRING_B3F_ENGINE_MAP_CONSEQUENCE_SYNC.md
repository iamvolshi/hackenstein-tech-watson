# BEHAVIOR WIRING B3F — ENGINE MAP CONSEQUENCE SYNC

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Sync ENGINE_MAP after the first consequence-engine primitives were added.

## File Updated

```text
ENGINE_MAP.md
```

## Map Changes

ENGINE_MAP now includes:

```text
consequence
Consequence Engine
ConsequenceRecord
ConsequenceChain
consequence record -> chain wiring
consequence watchpoints
```

## Active Consequence Homes

```text
backend/arche/consequence/
backend/arche/consequence/consequence.py
backend/arche/consequence/consequence_chain.py
backend/arche/consequence/__init__.py
```

## Boundary

Map-only brick.

No runtime code.
No tests.
No continuity packet wiring.
No consequence inference.
No storage.
