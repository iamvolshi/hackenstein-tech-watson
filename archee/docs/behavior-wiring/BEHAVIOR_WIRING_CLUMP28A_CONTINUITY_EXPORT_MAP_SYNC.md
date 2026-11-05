# Behavior Wiring Clump 28A — Continuity Export Map Sync

Status: documentation sync.

## Boundary

```text
continuity export checkpoint
        ↓
ENGINE_MAP continuity homes
```

## Files Updated

```text
ENGINE_MAP.md
```

## Commits

```text
95e98b8803771364bd0064245dfdf6771ef032a8  update engine map continuity export entries
```

## Corrections

```text
backend/arche/continuity.py listed as continuity compatibility facade
backend/arche/continuity_packet_compose.py listed as active helper
backend/arche/continuity_packet_surface.py marked active instead of planned
```

## Notes

No runtime code changed in this clump.
No tests changed in this clump.

This clump closes the map drift recorded in CONTINUITY_EXPORT_CHECKPOINT_AUDIT.md.
