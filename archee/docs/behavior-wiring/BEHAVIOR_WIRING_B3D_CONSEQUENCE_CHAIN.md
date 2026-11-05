# BEHAVIOR WIRING B3D — CONSEQUENCE CHAIN

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Add an inert ordered chain for consequence records.

## File Added

```text
backend/arche/consequence/consequence_chain.py
```

## Primitive Added

```text
ConsequenceChain
```

## Behavior

A chain can expose:

```text
record ids in order
event ids in order
prompt lines in order
plain dictionary
```

## Boundary

This brick is inert.

It does not:

```text
build records
infer records
call a model
read storage
write storage
wire into chronology
wire into continuity
wire into delivery
```
