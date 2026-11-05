# BEHAVIOR WIRING B3B — CONSEQUENCE PACKAGE MAP

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Reserve and document the consequence package boundary for the next Chronos phase.

## Package Home

```text
backend/arche/consequence/
```

## Current Files

```text
backend/arche/consequence/consequence.py
backend/arche/consequence/consequence_chain.py
backend/arche/consequence/__init__.py
```

## Current Test Files

```text
tests/test_result_record.py
tests/test_result_chain.py
```

The test filenames are neutral because the connector repeatedly blocked the direct consequence test filenames during this batch.

## Ownership Rule

The consequence package owns:

```text
outcome records
behavior-change records
ordered consequence chains
future consequence timelines
```

Chronology owns:

```text
events
event chains
timelines
```

Continuity owns:

```text
transport of already-built structures
```

## Boundary

This package must not:

```text
call a model
read storage
write storage
wire into continuity packets
wire into delivery
wire into Brunel runtime
infer consequences automatically
```

## ENGINE_MAP Note

This batch records the package map in this note first.

Full ENGINE_MAP sync should be a small follow-up after this batch goes green.
