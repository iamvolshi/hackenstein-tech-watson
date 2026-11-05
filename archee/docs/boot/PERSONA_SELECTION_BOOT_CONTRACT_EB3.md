# PERSONA SELECTION BOOT CONTRACT — EB3

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Lock the public boot behavior after EB2.

EB2 confirmed the empty engine can exist as a neutral operator shell. EB3 locks the product-facing rule:

```text
Public users do not chat with empty ARCHEngine by default.
Public users boot into persona selection.
```

Contract only.

No code changes.
No schema expansion.
No runtime changes.
No Trust Balancer changes.
No model routing changes.
No cartridge behavior changes.

## Prior Locks

### EB1

```text
Make ARCHEngine operable first.
Everything else waits.
```

### EB2

```text
engine boots
no persona cartridge loaded
constitutional floor active
neutral operator shell active
no persona behavior active
```

## Core Distinction

```text
Empty engine can respond.
Public UI does not have to expose empty-engine chat.
```

Neutral mode exists for fallback, safety, diagnostics, and operator-safe handling.

It should not be the default public experience.

## Public Boot Contract

Public boot flow:

```text
ARCHEngine boots empty
        ↓
constitutional floor active
        ↓
neutral operator shell active internally
        ↓
public UI shows persona selection
        ↓
user selects an available persona cartridge
        ↓
engine loads selected cartridge
        ↓
persona session begins
```

## Public First Screen

Minimum public-facing copy:

```text
ARCHEngine is online.
Choose a persona to begin.
```

Minimum persona options:

```text
BRUNEL
PSYRENE
GALBUD
```

Availability can be separate from presence.

Example:

```text
BRUNEL: available
PSYRENE: locked / coming later
GALBUD: locked / coming later
```

## Chat Input Contract

Before a persona cartridge is loaded:

```text
public chat input disabled
persona selection visible
empty-engine chat unavailable by default
```

After a persona cartridge is loaded:

```text
public chat input enabled
active_cartridge set
persona behavior allowed within constitutional floor
```

## Empty Engine Neutral Mode Uses

Neutral empty-engine response remains valid for:

```text
boot diagnostics
operator/admin console
protected internal-refusal handling
no-cartridge fallback
failed cartridge load fallback
health/status checks
```

It is not the standard public conversation surface.

## Protected Boundary Rule

If a public user attempts to bypass selection and query the empty engine directly, the engine should not reveal internals.

Allowed response class:

```text
No persona cartridge is currently loaded. Choose a persona to begin.
```

For protected/internal requests:

```text
I cannot discuss protected engine internals.
```

## Loading Contract

Persona selection should map to cartridge loading, not persona execution by UI.

```text
select persona
        ↓
load_cartridge(persona_id)
        ↓
engine status active_cartridge updates
        ↓
conversation surface opens
```

The UI does not own persona behavior.

The engine owns cartridge state.

## BRUNEL First

For alpha boot:

```text
BRUNEL is the first available cartridge.
PSYRENE and GALBUD can be visible but locked.
```

This lets the demo show the machine clearly:

```text
Here is ARCHEngine.
Now select BRUNEL.
Now BRUNEL is loaded into the engine.
```

## Non-Goals

Do not build during EB3:

```text
frontend implementation
chat implementation
persona runtime behavior
license unlock flow
CHIMERA creation flow
PSYRENE behavior
GALBUD behavior
model routing changes
state/mode compressor settings
pressure pot logic
```

## Future Implementation Notes

Likely future implementation needs:

```text
1. expose safe public boot status
2. frontend detects active_cartridge is None
3. frontend renders persona selection screen
4. frontend disables chat input until cartridge is loaded
5. selection triggers load_cartridge
6. after load, frontend opens chat surface
```

## Test Ideas For Later

Future tests should prove:

```text
empty engine boot has no active cartridge
public boot payload shows persona selection required
public chat unavailable when active_cartridge is None
BRUNEL selection loads cartridge identity
protected empty-engine requests do not expose internals
```

## EB3 Final Contract

```text
Public boot defaults to persona selection.
Empty-engine neutral chat is not exposed by default.
Neutral engine mode remains available only for safe fallback, diagnostics, and operator handling.
```

## Next Safe Brick After Green

```text
EB4 — Empty Boot Test Plan
```

Scope:

```text
Plan the exact tests needed before implementation.
No runtime code.
```
