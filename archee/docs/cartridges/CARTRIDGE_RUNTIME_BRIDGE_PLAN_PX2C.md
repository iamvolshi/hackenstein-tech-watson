# CARTRIDGE RUNTIME BRIDGE PLAN — PX2C

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Plan the exact compatibility bridge between `CartridgeDescriptor` and the older ARCHEngine runtime `Cartridge` surface before implementation.

Planning only.

No implementation.
No code changes.
No schema changes.
No tests.
No Trust Balancer changes.
No model routing changes.

## Prior Locks

PX2A locked:

```text
Persona cartridge premises already exist.
PX1/PX2 are routing-extension audits, not a new cartridge invention.
```

PX2B locked:

```text
Descriptor owns persona meaning.
Runtime Cartridge carries identity into boot.
Bridge adapts descriptor to runtime without executing it.
```

## Existing Source Surface

```text
backend/arche/cartridge.py
CartridgeDescriptor
```

Source fields:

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

## Existing Runtime Surface

```text
backend/arche/ARCHEngine.py
Cartridge
```

Runtime fields:

```text
id
name
version
active
metadata
```

## Proposed Bridge Helper

Future helper name:

```text
runtime_cartridge_from_descriptor
```

Future home candidate:

```text
backend/arche/cartridge_runtime_bridge.py
```

Future signature candidate:

```text
runtime_cartridge_from_descriptor(
    descriptor: CartridgeDescriptor | str | None,
) -> Cartridge | None
```

## Planned Behavior

### None input

```text
None -> None
```

### String input

```text
"brunel" -> Cartridge(id="brunel")
```

### CartridgeDescriptor input

```text
CartridgeDescriptor
        ↓
Cartridge(
    id=descriptor.id,
    name=descriptor.name,
    version=descriptor.version,
    active=descriptor.active,
    metadata={...}
)
```

The runtime metadata should preserve inert descriptor material without executing it.

## Planned Metadata Shape

Runtime `metadata` should include:

```text
source: "CartridgeDescriptor"
descriptor_metadata: descriptor.metadata
meaning_sections: descriptor.meaning_sections()
governance_profile: descriptor.governance_profile.as_dict() if present
```

This preserves richer persona material while keeping runtime `Cartridge` minimal.

## Null Safety Requirements

The bridge must be safe when:

```text
descriptor is None
descriptor.name is None
descriptor.governance_profile is None
meaning sections are None
metadata is empty
```

## Import Boundary

Future bridge may import:

```text
CartridgeDescriptor
Cartridge
```

Future bridge must not import:

```text
Trust Balancer
model clients
Delivery Room
Continuity
Consequence
Brunel runtime implementation
persona-specific behavior modules
```

## Test Plan Candidate

Future test file:

```text
tests/test_cartridge_runtime_bridge.py
```

Future tests should verify:

```text
None returns None
string returns minimal Cartridge
CartridgeDescriptor maps id/name/version/active
meaning sections are preserved in metadata
CartridgeDescriptor is not mutated
governance profile is carried as inert metadata
no routing/model/state behavior is executed
```

## Non-Goals

This plan does not:

```text
implement the bridge
change CartridgeDescriptor
change runtime Cartridge
change RuntimeConfig
change assemble_runtime
wire boot flow
wire Trust Balancer
select state
select model stack
enforce governance
execute persona behavior
```

## Next Safe Brick After Green

```text
PX2D — Cartridge Runtime Bridge Primitive
```

Scope:

```text
Implement only the inert bridge helper and neutral tests.
No runtime boot wiring.
No Trust Balancer routing.
No model routing.
```
