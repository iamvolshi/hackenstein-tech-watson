# Behavior Wiring Clump 9 — Reflection to State Authority

Status: structural boundary wired.

## Boundary

```text
ReflectionTrace
        ↓
build_state_authority_from_reflection
        ↓
StateModeAuthority
```

## Files Added

```text
backend/arche/state_from_reflection.py
tests/test_reflection_state_bridge.py
```

## Commits

```text
064b2d368068654973ac40626c4ad5242e434916  add reflection to state authority helper
7e4b52b7088bad3d16c48d16fc03f090ab1f1b42  add reflection state bridge tests
```

## Notes

This clump is inert.

It does not authorize state changes.
It does not select live behavior.
It does not execute modes.
It builds a candidate `StateModeAuthority` with `authorized=False` so later governance/core surfaces can decide whether to use it.
