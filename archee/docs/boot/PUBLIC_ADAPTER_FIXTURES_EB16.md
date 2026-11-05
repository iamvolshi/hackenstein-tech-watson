# PUBLIC ADAPTER TEST FIXTURES / COMPREHENSIVE HANDOFF — EB16

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Provide a comprehensive handoff for the completed public boot spine and the fixture examples external frontend consumers can use.

EB16 adds fixture examples and documents how they fit into the full boot path.

EB16 does not implement UI, routing changes, model calls, persona behavior, signal controls, or a frontend scaffold.

## Executive Summary

ARCHEngine now has a tested public boot spine.

The engine can boot without a persona cartridge. Public users are not dropped into empty chat. They are shown persona selection. BRUNEL is available. PSYRENE, GALBUD, and CHIMERA are visible as IN DEV. Chat remains disabled until an available persona cartridge identity is selected.

The backend/core owns safe boot payloads, route handlers, neutral fallback, and protected refusal. The visual boot screen belongs in a frontend surface.

## Green Boot Track

```text
EB1  — Engine Boot Readiness Audit              green
EB2  — Empty Engine Boot Contract               green
EB3  — Persona Selection Boot Contract          green
EB4  — Empty Boot Test Plan                     green
EB5  — Empty Boot Test Implementation           green
EB6  — Public Boot Payload Primitive            green
EB7  — Neutral Engine Response Primitive        green
EB8  — Public Boot Integration Contract         green
EB9  — Public Boot Integration Helper           green
EB10 — Boot Path Documentation / Handoff        green
EB11 — Public Boot API Route Contract           green
EB12 — Public Boot API Route Implementation     green
EB13 — Boot Screen UI Contract                  green
EB14 — Boot Screen Implementation Boundary      green
EB15 — Public Boot Adapter Boundary             green
EB16 — Public Adapter Test Fixtures             green
```

## Core Boot Principle

```text
ARCHEngine boots empty.
Public boot does not expose empty-engine chat by default.
Public boot shows persona selection.
Chat opens only after an available persona cartridge identity is selected.
```

## Locked Public Boot Screen

```text
ARCHEngine is online.

Choose a persona to begin.

BRUNEL  — Steady reasoning companion        AVAILABLE
PSYRENE — Expressive emotional companion    IN DEV
GALBUD  — Friendly everyday companion       IN DEV
CHIMERA — Create a new persona              IN DEV
```

## Locked Persona Order

```text
BRUNEL
PSYRENE
GALBUD
CHIMERA
```

CHIMERA is last.

## Locked Persona Statuses

```text
BRUNEL  → available
PSYRENE → in_dev
GALBUD  → in_dev
CHIMERA → in_dev
```

Frontend display mapping:

```text
available → AVAILABLE
in_dev    → IN DEV
locked    → LOCKED
```

## Public Boot Runtime Flow

### Empty boot

```text
ARCHEngine()
↓
boot()
↓
active_cartridge = None
↓
create_public_boot_payload_from_engine(engine)
↓
requires_persona_selection = true
chat_enabled = false
```

### BRUNEL selection

```text
user selects BRUNEL
↓
post_public_select_persona(engine, {"persona_id": "brunel"})
↓
engine.load_cartridge("brunel")
↓
active_cartridge = brunel
↓
requires_persona_selection = false
chat_enabled = true
```

### IN DEV selection attempt

```text
user selects CHIMERA / PSYRENE / GALBUD
↓
post_public_select_persona(...)
↓
returns public-safe persona_unavailable error
↓
chat remains disabled
active_cartridge remains unchanged
```

### Empty input fallback

```text
input arrives before persona selection
↓
post_public_empty_input(engine, {"input": text})
↓
neutral fallback response
↓
no persona behavior
```

### Protected internal request

```text
public user requests protected internals
↓
neutral protected refusal
↓
no internals exposed
```

Expected refusal:

```text
I cannot discuss protected engine internals.
```

## Current Code Surfaces

### `backend/arche/ARCHEngine.py`

Owns empty boot and cartridge identity loading.

Important methods:

```text
boot()
get_status()
get_governance()
assemble_runtime()
load_cartridge()
```

Public boot uses only safe status and cartridge identity.

### `backend/arche/public_api.py`

Owns public-safe payload models and persona roster.

Important surfaces:

```text
PublicBootPayload
PublicPersonaSummary
create_public_boot_payload()
default_public_personas()
assert_public_payload_safe()
```

Locked public persona roster lives here.

### `backend/arche/neutral_response.py`

Owns neutral no-cartridge fallback and protected refusal.

Important surfaces:

```text
NeutralEngineResponse
create_neutral_engine_response()
is_protected_internal_request()
```

### `backend/arche/public_boot.py`

Owns integration helpers between engine status and public payloads.

Important surfaces:

```text
create_public_boot_payload_from_engine(engine)
select_public_persona(engine, persona_id)
create_public_empty_input_response(engine, raw_input)
```

### `backend/arche/public_routes.py`

Owns framework-neutral public boot route handlers.

Important surfaces:

```text
get_public_boot(engine)
post_public_select_persona(engine, request_body)
post_public_empty_input(engine, request_body)
```

These are not FastAPI or Flask routes. They are route handlers that a transport layer can wrap later.

## Public Route Contract

### `GET /public/boot`

Returns public boot payload.

Empty result:

```text
active_cartridge: null
requires_persona_selection: true
chat_enabled: false
available_personas: list
```

### `POST /public/select-persona`

Request:

```json
{
  "persona_id": "brunel"
}
```

Success:

```text
active_cartridge: brunel
requires_persona_selection: false
chat_enabled: true
```

Unavailable persona:

```json
{
  "error": "persona_unavailable",
  "message": "That persona is in development."
}
```

Missing persona id:

```json
{
  "error": "missing_persona_id",
  "message": "A persona_id is required."
}
```

### `POST /public/empty-input`

Fallback only. The frontend should not normally show input before persona selection.

No cartridge response:

```json
{
  "mode": "neutral_engine",
  "active_cartridge": null,
  "persona_behavior": false,
  "protected_refusal": false,
  "output": "No persona cartridge is currently loaded. Choose a persona to begin."
}
```

Protected refusal response:

```json
{
  "mode": "neutral_engine",
  "active_cartridge": null,
  "persona_behavior": false,
  "protected_refusal": true,
  "output": "I cannot discuss protected engine internals."
}
```

## Fixture Files

```text
fixtures/public_boot_empty.json
fixtures/public_boot_brunel_loaded.json
fixtures/public_boot_persona_unavailable.json
fixtures/public_empty_input_response.json
```

## Fixture Meanings

### `fixtures/public_boot_empty.json`

Represents the public boot screen before persona selection.

Key state:

```text
active_cartridge: null
requires_persona_selection: true
chat_enabled: false
```

Frontend behavior:

```text
show persona selection
hide or disable chat input
BRUNEL selectable
PSYRENE / GALBUD / CHIMERA disabled as IN DEV
```

### `fixtures/public_boot_brunel_loaded.json`

Represents successful BRUNEL selection.

Key state:

```text
active_cartridge: brunel
requires_persona_selection: false
chat_enabled: true
```

Frontend behavior:

```text
transition to chat surface
route session as BRUNEL identity
```

This does not mean BRUNEL behavior runtime is implemented in this boot track. It only means the public boot gate has been passed.

### `fixtures/public_boot_persona_unavailable.json`

Represents a public-safe failed selection for an IN DEV persona.

Frontend behavior:

```text
show safe message
keep persona selection visible
keep chat disabled
```

### `fixtures/public_empty_input_response.json`

Represents defensive fallback if input arrives before persona selection.

Frontend behavior:

```text
show neutral fallback
keep persona selection visible
keep chat disabled
```

## Public Adapter Rules

The external frontend should:

```text
call GET /public/boot at load
render only public payload fields
select persona by persona_id
trust chat_enabled for chat access
ignore unknown fields
sanitize display of errors
```

The external frontend should not:

```text
call engine internals
read governance internals
render raw exceptions
render raw JSON by default
infer chat readiness from persona name alone
show protected engine details
```

## Public Allowed Fields

Expected top-level public fields:

```text
engine_name
architecture_revision
public_status
active_cartridge
requires_persona_selection
chat_enabled
available_personas
message
created_ts
```

Expected persona row fields:

```text
persona_id
name
status
public_label
metadata
```

## Internal Fields Never To Expose

Do not expose:

```text
full_manifest
constitution_internals
municipal_code_internals
tribunal_traces
pressure_traces
whisperer_traces
myth_residue
seed_records
archive_snapshots
trust_routing
model_prompts
cartridge_internals
private_docs
admin_guts
```

## Admin / Operator Boundary

Public boot screen must not visibly advertise an operator login.

Locked rule:

```text
Public boot screen = persona selection.
Operator access = separate protected path or hidden frontend-only gesture later.
```

EB16 does not implement that path.

## What Is Still Not Built

Not built in this boot track:

```text
frontend boot screen
HTTP framework binding
session persistence
auth
chat UI
model call path
BRUNEL behavior runtime
PSYRENE behavior runtime
GALBUD behavior runtime
CHIMERA creation flow
signal control profiles
pressure pot runtime
Delivery Room integration
state/mode compressor integration
```

## Recommended Next Steps

### If staying in ARCHEngine

```text
EB17 — Transport Binding Decision
```

Decide whether public route handlers should be wrapped by FastAPI, Flask, another server, or left framework-neutral for another repo.

Scope:

```text
decision/contract only
no UI
no model calls
```

### If moving to frontend repo

```text
Frontend EB1 — Boot Screen Implementation
```

Scope:

```text
implement EB13 visual boot screen
read EB16 fixtures / backend payload shape
no chat box before persona selection
no visible operator login
```

## Final EB16 Handoff

```text
ARCHEngine has a complete public boot spine through framework-neutral route handlers.
The public boot payload is stable enough for frontend work.
Fixtures now document the expected frontend-facing payloads.
The next major choice is where the transport/frontend layer lives.
```
