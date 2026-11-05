# PUBLIC BOOT API ROUTE CONTRACT — EB11

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define the public boot API route contract before any route implementation.

EB11 is contract only.

No code.
No tests.
No UI.
No model calls.
No persona behavior.
No signal controls.
No auth implementation.

## Prior Locks

The current boot spine is green through EB10.

```text
engine boots empty
public payload requires persona selection
chat stays disabled without cartridge
BRUNEL can be selected
chat becomes available after cartridge load
neutral fallback refuses protected internals
public boot roster is ordered and labeled
```

## Public Boot API Surface

Minimum routes:

```text
GET  /public/boot
POST /public/select-persona
POST /public/empty-input
```

These routes expose only sanitized payloads.

They must not expose:

```text
full_manifest
constitution_internals
municipal_code_internals
tribunal_traces
pressure_traces
whisperer_traces
model_prompts
cartridge_internals
admin_guts
```

## Route 1: GET /public/boot

Purpose:

```text
Return the public boot payload for the current engine status.
```

Internal helper:

```text
create_public_boot_payload_from_engine(engine)
```

Request body:

```text
none
```

Response when no cartridge is loaded:

```json
{
  "engine_name": "ARCHEngine",
  "public_status": "private_engine_online",
  "active_cartridge": null,
  "requires_persona_selection": true,
  "chat_enabled": false,
  "available_personas": [
    {
      "persona_id": "brunel",
      "name": "BRUNEL",
      "status": "available",
      "public_label": "Steady reasoning companion"
    },
    {
      "persona_id": "psyrene",
      "name": "PSYRENE",
      "status": "in_dev",
      "public_label": "Expressive emotional companion"
    },
    {
      "persona_id": "galbud",
      "name": "GALBUD",
      "status": "in_dev",
      "public_label": "Friendly everyday companion"
    },
    {
      "persona_id": "chimera",
      "name": "CHIMERA",
      "status": "in_dev",
      "public_label": "Create a new persona"
    }
  ],
  "message": "ARCHEngine is online. Choose a persona to begin."
}
```

Response when BRUNEL is loaded:

```json
{
  "engine_name": "ARCHEngine",
  "public_status": "private_engine_online",
  "active_cartridge": "brunel",
  "requires_persona_selection": false,
  "chat_enabled": true,
  "message": "Persona cartridge loaded. Chat is available."
}
```

## Route 2: POST /public/select-persona

Purpose:

```text
Load a public persona cartridge identity and return the updated public boot payload.
```

Internal helper:

```text
select_public_persona(engine, persona_id)
```

Request body:

```json
{
  "persona_id": "brunel"
}
```

Allowed initial persona:

```text
brunel
```

In-development personas may be visible but must not load until explicitly enabled.

Expected response for BRUNEL:

```json
{
  "active_cartridge": "brunel",
  "requires_persona_selection": false,
  "chat_enabled": true,
  "message": "Persona cartridge loaded. Chat is available."
}
```

Expected response for unavailable persona:

```json
{
  "error": "persona_unavailable",
  "message": "That persona is in development."
}
```

This error must remain public-safe.

## Route 3: POST /public/empty-input

Purpose:

```text
Handle public input that arrives while no persona cartridge is active.
```

This route is fallback only. It is not the normal chat route.

Internal helper:

```text
create_public_empty_input_response(engine, raw_input)
```

Request body:

```json
{
  "input": "hello"
}
```

Expected response with no active cartridge:

```json
{
  "mode": "neutral_engine",
  "active_cartridge": null,
  "persona_behavior": false,
  "protected_refusal": false,
  "output": "No persona cartridge is currently loaded. Choose a persona to begin."
}
```

Expected response for protected internal request:

```json
{
  "mode": "neutral_engine",
  "active_cartridge": null,
  "persona_behavior": false,
  "protected_refusal": true,
  "output": "I cannot discuss protected engine internals."
}
```

## Non-Goals

Do not build in EB11:

```text
actual route implementation
FastAPI/Flask wiring
frontend boot screen
admin login
hidden admin gesture
auth/session store
model calls
chat route
BRUNEL behavior
CHIMERA creation
PSYRENE/GALBUD unlock
signal controls
pressure pot runtime
Delivery Room path
```

## Safety Rules

All public boot routes must obey:

```text
public payloads only
no internal traces
no model prompts
no governance internals
no cartridge internals
no raw exception dumps
no admin details
```

Errors must be sanitized.

Bad:

```text
Traceback / backend path / object dump / internal schema dump
```

Good:

```json
{
  "error": "persona_unavailable",
  "message": "That persona is in development."
}
```

## Recommended Next Brick

```text
EB12 — Public Boot API Route Implementation
```

Scope:

```text
Implement the three minimal public boot routes.
Use existing helpers.
Add route tests.
No UI.
No model calls.
No persona behavior.
No signal controls.
```

## EB11 Final Contract

```text
Public boot API returns persona-selection payload.
Persona selection loads only available cartridge identity.
Empty input fallback remains neutral and protected.
No public route exposes engine internals.
```
