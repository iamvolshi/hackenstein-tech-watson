# Behavior Wiring Clump 30 — Continuity Public API Map Sync

Status: documentation sync.

## Boundary

```text
internal continuity packet helpers
        ↓
backend.arche.continuity
        ↓
downstream public import boundary
```

## Files Updated

```text
ENGINE_MAP.md
```

## Commits

```text
f60bafd2f82a7b49f2e0b49778c533a58e4d3927  sync continuity public API boundary in engine map
```

## Locked Rule

Downstream code should use:

```python
from backend.arche import continuity
```

Downstream code should not need direct imports from:

```text
backend/arche/continuity_packet_from_state.py
backend/arche/continuity_packet_compose.py
backend/arche/continuity_packet_surface.py
```

## Runtime Scope

No runtime code changed.
No tests changed.
No provider call.
No persistence.
No state execution.
No live mutation.
