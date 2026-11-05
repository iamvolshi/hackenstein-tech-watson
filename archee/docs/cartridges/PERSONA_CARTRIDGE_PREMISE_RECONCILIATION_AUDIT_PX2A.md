# PERSONA CARTRIDGE PREMISE RECONCILIATION AUDIT — PX2A

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Reconcile PX1 / PX2 with existing cartridge premises already present in the repository.

Audit only.

No code changes.
No schema changes.
No tests.
No Trust Balancer changes.
No model routing changes.

## Finding

Persona cartridge premises already exist.

PX1 and PX2 should be treated as routing-extension audits, not as the invention of a new cartridge system.

## Existing Cartridge Surface

Current file:

```text
backend/arche/cartridge.py
```

Current descriptor:

```text
CartridgeDescriptor
```

Existing fields:

```text
id
name
version
active
governance_profile
values
disposition
mythology
culture
preferences
boundaries
relationships
goals
metadata
```

These fields already establish cartridge ownership over persona meaning material.

## Existing Governance Surface

Current file:

```text
backend/arche/cartridge_governance.py
```

Existing governance premise:

```text
Cartridges do not modify the ARCHE constitutional floor.
They may carry Municipal Code chapters above that floor.
The current helpers are structural only.
They do not enforce behavior yet.
```

## Existing Runtime Cartridge Surface

Current file:

```text
backend/arche/ARCHEngine.py
```

Existing runtime descriptor:

```text
Cartridge
```

Current runtime cartridge fields:

```text
id
name
version
active
metadata
```

This surface is older and smaller than `CartridgeDescriptor`.

## Existing Runtime Bridge Gap

Current note:

```text
basket/cartridge_runtime_bridge.md
```

Existing conclusion:

```text
CartridgeDescriptor does not yet clearly flow into the ARCHEngine runtime cartridge slot.
Do not solve this by flattening or deleting either surface.
A small compatibility bridge is likely needed later.
```

## Reconciliation Decision

The canonical cartridge premise is:

```text
CartridgeDescriptor owns persona meaning and governance material.
```

PX routing fields should extend or complement that premise later.

PX routing fields should not replace existing meaning sections.

## Existing Meaning Sections To Preserve

```text
values
disposition
mythology
culture
preferences
boundaries
relationships
goals
governance_profile
```

## Routing Extension Fields From PX1 / PX2

These are not yet implemented as schema fields.

They are proposed routing-extension concepts:

```text
allowed_states
default_state
delivery_style
memory_rules
model_stack_preferences
tool_permissions
trust_autonomy_policy
```

## Corrected Interpretation Of PX2

PX2 should mean:

```text
Audit proposed cartridge routing-extension fields against the existing CartridgeDescriptor.
```

PX2 should not mean:

```text
Create a brand-new cartridge premise from scratch.
```

## Boundary Preserved

This audit does not:

```text
change CartridgeDescriptor
change ARCHEngine runtime Cartridge
add routing fields
add a persona package
bridge descriptor into runtime
change Trust Balancer
change model routing
change continuity
change consequence
```

## Next Safe Brick After Green

```text
PX2B — Cartridge Runtime Bridge Audit
```

Scope:

```text
Audit only.
Compare CartridgeDescriptor and ARCHEngine runtime Cartridge surfaces.
Define bridge requirements without implementation.
```
