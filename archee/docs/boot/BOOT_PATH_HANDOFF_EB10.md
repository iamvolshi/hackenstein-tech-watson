# BOOT PATH DOCUMENTATION / HANDOFF — EB10

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Document the completed public boot path and define the next safe implementation options.

EB10 is documentation only.

No code.
No tests.
No runtime changes.
No UI implementation.
No model calls.
No persona behavior.
No signal controls.

## Green Boot Track

```text
EB1 — Engine Boot Readiness Audit              green
EB2 — Empty Engine Boot Contract               green
EB3 — Persona Selection Boot Contract          green
EB4 — Empty Boot Test Plan                     green
EB5 — Empty Boot Test Implementation           green
EB6 — Public Boot Payload Primitive            green
EB7 — Neutral Engine Response Primitive        green
EB8 — Public Boot Integration Contract         green
EB9 — Public Boot Integration Helper           green
Boot roster update                            green
```

## What Now Exists

### Engine boot

The engine can boot without a persona cartridge.

```text
engine = ARCHEngine()
engine.boot()
```

Expected state:

```text
booted: true
active_cartridge: None
constitutional floor: active
persona behavior: inactive
```

### Public boot payload

The public boot payload can be created from engine status.

```text
create_public_boot_payload_from_engine(engine)
```

If no cartridge is loaded:

```text
requires_persona_selection: true
chat_enabled: false
active_cartridge: None
```

If a cartridge is loaded:

```text
requires_persona_selection: false
chat_enabled: true
active_cartridge: <persona_id>
```

### Persona selection

The public selection helper loads a persona identity and returns the updated public payload.

```text
select_public_persona(engine, "brunel")
```

Expected result:

```text
active_cartridge: brunel
requires_persona_selection: false
chat_enabled: true
```

### Neutral fallback

The neutral response helper exists for empty-engine fallback and protected refusal.

```text
create_public_empty_input_response(engine, raw_input)
```

If no cartridge is loaded:

```text
No persona cartridge is currently loaded. Choose a persona to begin.
```

If protected internals are requested:

```text
I cannot discuss protected engine internals.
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

Boot order:

```text
BRUNEL
PSYRENE
GALBUD
CHIMERA
```

Public roster rules:

```text
BRUNEL is available.
PSYRENE is in_dev.
GALBUD is in_dev.
CHIMERA is in_dev.
CHIMERA appears last.
PUPPY is not in the public boot roster.
```

## Admin Access Rule

Admin/operator access should not be visibly advertised on the public boot screen.

Locked rule:

```text
Public boot screen = persona selection.
Admin/operator access = hidden gesture or protected route.
```

Possible later gestures:

```text
keyboard: Ctrl + Shift + A
mobile: long-press ARCHE mark for 5 seconds
protected route: /operator or /admin with server-side auth
```

Do not implement in this boot path unless explicitly scoped.

## Current Code Surfaces

### `backend/arche/ARCHEngine.py`

Owns empty boot, runtime status, governance snapshot, and cartridge identity load.

Important methods:

```text
boot()
get_status()
get_governance()
assemble_runtime()
load_cartridge()
```

### `backend/arche/public_api.py`

Owns public-safe boot payload primitives.

Important surfaces:

```text
PublicBootPayload
PublicPersonaSummary
create_public_boot_payload()
default_public_personas()
assert_public_payload_safe()
```

### `backend/arche/neutral_response.py`

Owns bounded neutral fallback and protected internal refusal.

Important surfaces:

```text
NeutralEngineResponse
create_neutral_engine_response()
is_protected_internal_request()
```

### `backend/arche/public_boot.py`

Owns integration between engine status and public boot payload.

Important surfaces:

```text
create_public_boot_payload_from_engine(engine)
select_public_persona(engine, persona_id)
create_public_empty_input_response(engine, raw_input)
```

## Current Test Surfaces

```text
tests/test_empty_engine_boot.py
tests/test_public_boot_payload.py
tests/test_neutral_engine_response.py
tests/test_public_boot_integration.py
```

These prove:

```text
empty engine boots
constitution/governance exists during empty boot
BRUNEL identity can load after boot
public boot payload gates chat until cartridge exists
public boot roster is ordered and labeled
neutral response refuses protected internals
public boot integration connects status to payload
```

## What Is Still Not Built

Not built yet:

```text
frontend boot screen
HTTP/API route
admin hidden gesture
actual chat surface
model call path
BRUNEL behavior runtime
PSYRENE behavior runtime
GALBUD behavior runtime
CHIMERA creation flow
signal control profile
pressure pot runtime
Delivery Room integration
state/mode compressor integration
```

## Next Safe Implementation Options

### Option A — EB11 Public Boot API Route Contract

Build a minimal backend route around existing helpers.

Likely endpoints:

```text
GET /public/boot
POST /public/select-persona
POST /public/empty-input
```

Scope:

```text
backend route only
no UI
no model calls
no persona behavior
```

### Option B — EB11 Boot Screen UI Contract

Write a UI contract before implementation.

Scope:

```text
layout contract only
mobile-first boot screen
persona button states
hidden admin gesture rule
no code
```

### Option C — EB11 Minimal Boot Screen UI

Implement the actual boot screen against static/local payload assumptions or existing helper wiring.

Scope:

```text
frontend only if repo has the frontend surface ready
no chat implementation
no model calls
```

## Recommended Next Brick

Recommended:

```text
EB11 — Public Boot API Route Contract
```

Reason:

```text
The engine-side boot spine now exists.
The next safest boundary is the API contract before UI wiring.
```

## EB10 Final Handoff

```text
ARCHEngine now has a tested empty boot spine.
Public boot is persona selection, not empty chat.
BRUNEL can be selected as the first available cartridge.
Neutral fallback exists only for no-cartridge and protected-internal handling.
The next safe step is an API route contract or boot screen UI contract.
```
