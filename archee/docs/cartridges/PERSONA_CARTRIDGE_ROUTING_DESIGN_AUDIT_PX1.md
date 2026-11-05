# PERSONA CARTRIDGE ROUTING DESIGN AUDIT — PX1

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define persona cartridge ownership for state and model-stack routing before implementation.

Audit only.

No code changes.
No tests.
No Trust Balancer changes.
No model routing changes.
No consequence or continuity changes.

## Core Separation

```text
State = current behavioral / emotional operating mode
Persona = identity package
Model stack = tool preference for that persona / state / task
```

Do not model this as:

```text
Roleplay = state
```

Better framing:

```text
Roleplay Persona
├─ allowed states
├─ delivery style
├─ boundaries
├─ memory rules
└─ model stack preferences
```

## Routing Order

Trust Balancer should eventually resolve routing in this order:

```text
Persona Cartridge
        ↓
State
        ↓
Task
        ↓
Trust / Risk
        ↓
Model Stack
```

## Persona Cartridge Ownership

Persona cartridge should own:

```text
identity
allowed_states
state_defaults
delivery_style
memory_rules
behavioral_boundaries
model_stack_preferences
tool_permissions
trust_autonomy_policy
```

## Design Rule

```text
State modifies behavior inside the cartridge.
State does not define the whole identity.
```

## Examples

```text
BRUNEL / Focused
        → coding / reasoning stack

PSYRENE / Intimate
        → roleplay / creative permissive stack

GALBUD / Playful
        → cheap / local / social stack

CONTROL TOWER / Guarded
        → safety / governance stack
```

## Avoided Failure Mode

This design prevents one giant tangled state system where:

```text
state
persona
roleplay
model preference
delivery style
memory rules
trust policy
```

all collapse into the same overloaded switch.

## Boundary Preserved

This audit does not:

```text
change Trust Balancer
change model routing
change persona runtime behavior
change state runtime behavior
wire cartridges
wire model stacks
wire tools
change consequence timeline work
change continuity work
```

## Next Safe Brick After Green

```text
PX2 — Persona Cartridge Schema Audit
```

Scope:

```text
Audit only.
Define inert field schema for cartridge-owned routing.
No code yet.
```
