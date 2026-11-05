# Behavior Wiring Clump 26 — Continuity Facade

Status: compatibility facade added.

## Boundary

```text
continuity packet builder modules
        ↓
backend/arche/continuity.py
        ↓
stable import surface
```

## Files Added

```text
backend/arche/continuity.py
tests/test_continuity_facade.py
```

## Commits

```text
8490ebe3f2c992ff207dfd7ecc5aa7db1dc5a6eb  add continuity facade
b7dda9cd7b453e99712e23a272b5470c9e6f6652  add continuity facade test
```

## Notes

The facade re-exports continuity packet builder and read-surface helpers.

It does not add domain logic.
It does not execute state.
It does not call providers.
It does not persist storage.
