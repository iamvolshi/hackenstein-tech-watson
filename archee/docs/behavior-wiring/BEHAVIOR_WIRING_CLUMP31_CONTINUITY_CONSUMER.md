# Behavior Wiring Clump 31 — Continuity Consumer Scaffold

Status: consumer scaffold added.

## Boundary

```text
public continuity API outputs
        ↓
ContinuityConsumerView
        ↓
prompt-line-ready consumer surface
```

## Files Added

```text
backend/arche/continuity_consumer.py
tests/test_continuity_consumer.py
```

## Commits

```text
24ccdb91fd9b1ad31bdebce058760b29643e08d1  add continuity consumer view
a25a0b61076ffd75aba83ab8b92e09b69afb0402  add continuity consumer tests
```

## Boundary Rule

The consumer accepts only public continuity API outputs:

```text
payload
summary
ids
```

The consumer does not import internal continuity packet modules.

## Runtime Scope

This clump adds a scaffold only.

It does not:

```text
call providers
persist storage
execute state
mutate live runtime behavior
```
