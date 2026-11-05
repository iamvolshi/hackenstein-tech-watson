# Behavior Wiring Clump 12 — State Authority to Core Intake

Status: integration boundary proven.

## Boundary

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
```

## Files Added

```text
tests/test_state_authority_core_intake.py
```

## Commits

```text
314920362214ffa679b55a8a6f479f1f6d4bc727  add state authority core intake test
```

## Notes

No new runtime module was added.

This clump proves the existing bridge stack reaches Core intake:

- `tribunal_from_state.py`
- `verdict_from_authority.py`
- `core_from_tribunal.py`

The test covers both authorized and non-authorized paths.
