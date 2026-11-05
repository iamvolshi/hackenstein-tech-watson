# Behavior Wiring Clump 10 — State Authority to Tribunal Authority

Status: structural boundary wired.

## Boundary

```text
StateModeAuthority
        ↓
build_tribunal_authority_from_state
        ↓
TribunalAuthority
```

## Files Added

```text
backend/arche/tribunal_from_state.py
tests/test_state_tribunal_bridge.py
```

## Commits

```text
85398faf29f3e04a4a9056a0e5ff2b094bfb5f32  add state authority tribunal bridge
52d66cd43c3fbe6d984d05a91268bc576ca500fe  add state tribunal bridge tests
```

## Notes

This clump is inert.

It does not apply state.
It does not select live mode.
It does not force a transition.
It packages a `StateModeAuthority` candidate as tribunal-readable authority evidence.
