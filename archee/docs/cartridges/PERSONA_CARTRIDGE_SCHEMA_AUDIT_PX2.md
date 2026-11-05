# PERSONA CARTRIDGE SCHEMA AUDIT — PX2

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define the inert field schema for persona cartridge owned routing.

Audit only.

No code changes.
No tests.
No Trust Balancer changes.
No model routing changes.
No consequence changes.
No continuity changes.

## Prior Lock

PX1 established routing ownership:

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

## Proposed Persona Cartridge Schema

Future primitive:

```text
PersonaCartridge
```

Future home candidate:

```text
backend/arche/persona/cartridge.py
```

Proposed inert fields:

```text
cartridge_id: str
name: str
identity: str
allowed_states: tuple[str, ...]
default_state: str | None
delivery_style: str | None
memory_rules: dict[str, str]
behavioral_boundaries: tuple[str, ...]
model_stack_preferences: dict[str, str]
tool_permissions: dict[str, bool]
trust_autonomy_policy: dict[str, str]
metadata: dict[str, object]
```

## Field Responsibilities

```text
cartridge_id
    Stable machine identifier.

name
    Human readable cartridge name.

identity
    Identity package summary.

allowed_states
    States permitted inside this persona lane.

default_state
    Fallback state when no stronger state signal exists.

delivery_style
    Default expression / tone / pacing lane.

memory_rules
    Cartridge-level memory policy.

behavioral_boundaries
    Non-negotiable behavior limits for the persona.

model_stack_preferences
    Preferred stacks by state/task/risk class.

tool_permissions
    Allowed / blocked tool use by cartridge.

trust_autonomy_policy
    Cartridge-level autonomy and escalation rules.

metadata
    Non-routing annotations.
```

## Design Rules

```text
Persona owns the lane.
State modifies behavior inside the lane.
Task narrows the need.
Trust / risk gates the action.
Model stack is chosen last.
```

## Non-Goals

This schema must not:

```text
execute model routing
call Trust Balancer
mutate state
write memory
read memory
wire tools
wire continuity
wire consequence timelines
```

## Example Shape

```text
BRUNEL
allowed_states: Focused, Reflective, Protective
model_stack_preferences:
    focused.coding: coding/reasoning
    reflective.default: reasoning/continuity
boundaries:
    no fake intimacy
    no roleplay drift

PSYRENE
allowed_states: Intimate, Expressive, Playful
model_stack_preferences:
    intimate.roleplay: creative/permissive
    expressive.default: creative/social
boundaries:
    consent
    emotional tone rules

CONTROL_TOWER
allowed_states: Guarded, Escalated, Observing
model_stack_preferences:
    guarded.default: governance/safety
    escalated.default: strongest available reasoning
boundaries:
    never act without authority
```

## Next Safe Brick After Green

```text
PX3 — Persona Cartridge Primitive Plan
```

Scope:

```text
Plan the inert primitive and tests before writing code.
No implementation yet.
```
