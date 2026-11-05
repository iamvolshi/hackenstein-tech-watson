# CARTRIDGE RUNTIME BRIDGE AUDIT — PX2B

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Compare the existing `CartridgeDescriptor` surface with the older ARCHEngine runtime `Cartridge` surface and define bridge requirements without implementation.

Audit only.

No code changes.
No schema changes.
No tests.
No Trust Balancer changes.
No model routing changes.

## Existing Surfaces

### Persona / Meaning Cartridge Surface

Current file:

```text
backend/arche/cartridge.py
```

Current descriptor:

```text
CartridgeDescriptor
```

Current fields:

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

Purpose:

```text
Owns persona meaning and cartridge-carried governance material.
```

### Runtime Cartridge Surface

Current file:

```text
backend/arche/ARCHEngine.py
```

Current descriptor:

```text
Cartridge
```

Current fields:

```text
id
name
version
active
metadata
```

Purpose:

```text
Minimal runtime identity slot used by RuntimeConfig / assemble_runtime.
```

## Existing Bridge Note

Current file:

```text
basket/cartridge_runtime_bridge.md
```

Existing finding:

```text
CartridgeDescriptor does not yet clearly flow into the ARCHEngine runtime cartridge slot.
Do not flatten or delete either surface.
Use a small compatibility bridge later.
```

## Bridge Requirement

Future bridge should transform:

```text
CartridgeDescriptor
        ↓
minimal runtime Cartridge
        ↓
RuntimeConfig / assemble_runtime
```

without losing the richer descriptor.

## Bridge Must Preserve

```text
id
name
version
active
metadata
```

Minimum runtime metadata should preserve a non-executing copy or reference to:

```text
governance_profile
values
disposition
mythology
culture
preferences
boundaries
relationships
goals
```

## Bridge Must Not Do

```text
execute persona behavior
enforce governance
select state
select model stack
call Trust Balancer
call a model
read memory
write memory
mutate CartridgeDescriptor
flatten CartridgeDescriptor into ARCHEngine.py
make ARCHEngine.py depend on persona implementation details
```

## Design Rule

```text
Descriptor owns persona meaning.
Runtime Cartridge carries identity into boot.
Bridge adapts descriptor to runtime without executing it.
```

## PX Routing Extension Relationship

PX1 / PX2 routing fields remain future extensions.

They should attach to or derive from `CartridgeDescriptor`, not from the older minimal runtime `Cartridge` alone.

Proposed routing-extension fields remain non-implemented:

```text
allowed_states
default_state
delivery_style
memory_rules
model_stack_preferences
tool_permissions
trust_autonomy_policy
```

## Next Safe Brick After Green

```text
PX2C — Cartridge Runtime Bridge Plan
```

Scope:

```text
Plan exact bridge helper name, file home, null-safe behavior, and tests.
No implementation yet.
```
