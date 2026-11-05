# PUBLIC BOOT INTEGRATION CONTRACT — EB8

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define how the current boot pieces connect without building the UI or adding model/persona behavior.

EB8 is a contract/audit brick only.

No runtime code.
No schema changes.
No UI.
No model calls.
No persona behavior.
No signal controls.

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

### EB3

```text
Public boot defaults to persona selection.
Empty-engine neutral chat is not exposed by default.
```

### EB4

```text
Test the empty machine first.
Test persona selection second.
Test neutral fallback third.
Test BRUNEL behavior later.
```

### EB5

```text
Empty engine boot tests exist.
Governance exists during empty boot.
BRUNEL identity cartridge can load after boot.
```

### EB6

```text
create_public_boot_payload() exists.
No active cartridge means requires_persona_selection=true and chat_enabled=false.
Active cartridge means requires_persona_selection=false and chat_enabled=true.
```

### EB7

```text
create_neutral_engine_response() exists.
No cartridge fallback tells user to choose a persona.
Protected internals get refused.
Neutral fallback does not create persona behavior.
```

## Integration Shape

The first operable public boot path should connect these pieces:

```text
ARCHEngine.boot()
        ↓
engine.get_status()
        ↓
create_public_boot_payload(active_cartridge=status.active_cartridge)
        ↓
frontend shows persona selection if requires_persona_selection is true
```

This is enough for a safe public first screen.

## Public Boot State: No Cartridge

When the engine is booted and no cartridge is loaded:

```text
booted: true
active_cartridge: None
requires_persona_selection: true
chat_enabled: false
message: ARCHEngine is online. Choose a persona to begin.
```

Public behavior:

```text
show persona selection
hide or disable chat input
show BRUNEL as available
show other personas only if intentionally visible
```

## Public Boot State: Cartridge Loaded

When a cartridge is loaded:

```text
booted: true
active_cartridge: <persona_id>
requires_persona_selection: false
chat_enabled: true
message: Persona cartridge loaded. Chat is available.
```

Public behavior:

```text
hide persona-selection gate
open chat surface
session belongs to active_cartridge
```

## Neutral Fallback Routing

Neutral fallback is not the normal public chat path.

It is used for:

```text
protected internal request
no-cartridge fallback
failed cartridge-load fallback
operator diagnostics
```

Clean connection:

```text
if public input arrives while active_cartridge is None:
    create_neutral_engine_response(input, active_cartridge=None)
```

Expected user-safe answer:

```text
No persona cartridge is currently loaded. Choose a persona to begin.
```

For protected internal requests:

```text
I cannot discuss protected engine internals.
```

## Cartridge Selection Boundary

The selection action should do one thing:

```text
load_cartridge(persona_id)
```

It should not:

```text
execute persona behavior
call a model
select a model route
invoke Delivery Room
invoke signal controls
modify Constitution
```

After selection, the system should re-read status and generate a new public boot payload.

```text
engine.load_cartridge("brunel")
        ↓
status = engine.get_status()
        ↓
create_public_boot_payload(active_cartridge=status["active_cartridge"])
```

## Minimal Controller Shape For Later

A future public controller can be this small:

```text
def public_boot_payload(engine):
    status = engine.get_status()
    return create_public_boot_payload(
        active_cartridge=status["active_cartridge"]
    ).as_dict()
```

A future public cartridge select helper can be this small:

```text
def public_select_persona(engine, persona_id):
    engine.load_cartridge(persona_id)
    return public_boot_payload(engine)
```

Do not build these in EB8.

## Test Targets For Next Brick

The next implementation brick should test the integration helper, not UI.

Tests should prove:

```text
empty boot -> public payload requires persona selection
empty boot -> public payload disables chat
load BRUNEL -> public payload enables chat
load BRUNEL -> public payload active_cartridge is brunel
empty protected input -> protected refusal
empty ordinary input -> choose persona fallback
```

## Recommended Next Brick

```text
EB9 — Public Boot Integration Helper
```

Scope:

```text
Add a tiny public boot helper module or function.
Wire existing ARCHEngine status to existing public boot payload.
Add tests.
No UI.
No model calls.
No persona behavior.
```

## EB8 Final Contract

```text
Boot the engine.
Read safe status.
Return public boot payload.
Gate public chat until active_cartridge exists.
Use neutral response only for safe fallback and protected refusal.
```
