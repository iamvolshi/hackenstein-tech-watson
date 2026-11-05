# THREAD HANDOFF — ARCHEngine Public Boot Track

Status: COMPLETE THROUGH EB16
Repository: `ArchePersona/ARCHEngine`
Branch: `main`

## Objective

Build the minimum safe public boot spine for ARCHEngine without leaking protected internals, inventing frontend structure, calling models, or activating persona behavior before the engine is ready.

The public boot path must:

```text
boot ARCHEngine empty
keep constitutional floor active
avoid public empty-engine chat by default
show persona selection
allow BRUNEL as first available persona identity
keep PSYRENE, GALBUD, and CHIMERA visible as IN DEV
keep CHIMERA last
keep chat disabled until an available persona is selected
provide neutral fallback only for no-cartridge/protected cases
protect engine internals
provide frontend-safe payload examples
```

## Product Intent

Public users should not experience a raw empty engine. They should see a simple persona selection screen.

The public boot screen is not an admin console, diagnostics screen, debug screen, or chat box.

Locked rule:

```text
Public boot screen = persona selection.
Operator/admin access = separate protected path or hidden frontend-only gesture later.
```

## Completed Boot Track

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

## Task List and Objectives

| Task | Objective | Status | Primary Files | Final / Relevant Commit |
|---|---|---:|---|---|
| EB1 | Determine whether ARCHEngine has enough structure to boot empty. | green | `ENGINE_BOOT_READINESS_AUDIT_EB1.md` | `af81734c18e605db68755a959a910fb303d493e3` |
| EB2 | Define what empty engine boot means. | green | `EMPTY_ENGINE_BOOT_CONTRACT_EB2.md` | `3716a4ab89ef91d89b1f221b60a539652f81d263` |
| EB3 | Lock public boot as persona selection, not empty chat. | green | `PERSONA_SELECTION_BOOT_CONTRACT_EB3.md` | `f3a4f4f4c23b008f94ed53e98f10a3456c4c2841` |
| EB4 | Define empty boot test order. | green | `EMPTY_BOOT_TEST_PLAN_EB4.md` | `316c0976e8905fa1fc9496735540227a799d3cbb` |
| EB5 | Add tests proving empty boot and BRUNEL identity load after boot. | green | `tests/test_empty_engine_boot.py` | `21e69fc04672915c47951960bc20e3a72600cd0c` |
| EB6 | Add public-safe boot payload primitive. | green | `backend/arche/public_api.py`, `tests/test_public_boot_payload.py`, `backend/arche/__init__.py` | `47650a74048539be269efb28fc15603bf2378606` |
| EB7 | Add neutral no-cartridge fallback and protected internal refusal. | green | `backend/arche/neutral_response.py`, `tests/test_neutral_engine_response.py` | `eff6dade704dfb6e233a54e052a4e3f7b69d9bd8` |
| EB8 | Define public boot integration from engine status to public payload. | green | `PUBLIC_BOOT_INTEGRATION_CONTRACT_EB8.md` | `390c1f794dad8e7d01a566d6662770bc247d2aec` |
| EB9 | Add public boot integration helpers. | green | `backend/arche/public_boot.py`, `tests/test_public_boot_integration.py` | `26bc7d257fe4e4f5f8552d7d5d5fe71a0cdf3ae9` |
| Boot roster update | Lock boot order, descriptors, IN DEV labels, and remove PUPPY from public boot. | green | `backend/arche/public_api.py`, `tests/test_public_boot_payload.py` | `efc62a144edc9489884b8b1bcecbabacc15b45fa` |
| EB10 | Document completed boot path and next options. | green | `BOOT_PATH_HANDOFF_EB10.md` | `9757449654868c5bb40c3bd1b6f586c43239487d` |
| EB11 | Define public boot API route contract. | green | `PUBLIC_BOOT_API_ROUTE_CONTRACT_EB11.md` | `3b84dac484ef2064f2cb68bb5405db9c25df6e54` |
| EB12 | Implement framework-neutral public boot route handlers and tests. | green | `backend/arche/public_routes.py`, `tests/test_public_boot_routes.py` | `e71ebf857841cb0ac2b32ad77c2b22cd50f2ff95` |
| EB13 | Define exact public boot screen UI contract. | green | `BOOT_SCREEN_UI_CONTRACT_EB13.md` | `13b78e4e4bf997ed32215ffc420fc3675d4337e8` |
| EB14 | Check frontend availability and lock no-fake-UI boundary. | green | `BOOT_SCREEN_IMPLEMENTATION_BOUNDARY_EB14.md` | `3ea6f0887b813ba13aff15cf0cccf8179628d13c` |
| EB15 | Define frontend adapter boundary. | green | `PUBLIC_BOOT_ADAPTER_BOUNDARY_EB15.md` | `e4461e3bd0419343cc0964c36d9b57e429472693` |
| EB16 | Add frontend-facing fixture examples and expand handoff. | green | `fixtures/*.json`, `PUBLIC_ADAPTER_FIXTURES_EB16.md` | `0fba90aa17842eccca95757a270a3e989e70f078` |

## Locked Public Boot Screen

```text
ARCHEngine is online.

Choose a persona to begin.

BRUNEL  — Steady reasoning companion        AVAILABLE
PSYRENE — Expressive emotional companion    IN DEV
GALBUD  — Friendly everyday companion       IN DEV
CHIMERA — Create a new persona              IN DEV
```

Locked order:

```text
BRUNEL
PSYRENE
GALBUD
CHIMERA
```

CHIMERA is last.

Status mapping:

```text
available → AVAILABLE
in_dev    → IN DEV
locked    → LOCKED
```

## Current Runtime Flow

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
user selects PSYRENE / GALBUD / CHIMERA
↓
post_public_select_persona(...)
↓
public-safe persona_unavailable error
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

Refusal:

```text
I cannot discuss protected engine internals.
```

## Current Code Surfaces

### `backend/arche/ARCHEngine.py`

Owns empty boot, safe runtime status, governance snapshot, and cartridge identity load.

Important methods:

```text
boot()
get_status()
get_governance()
assemble_runtime()
load_cartridge()
```

### `backend/arche/public_api.py`

Owns public-safe payload models and public persona roster.

Important surfaces:

```text
PublicBootPayload
PublicPersonaSummary
create_public_boot_payload()
default_public_personas()
assert_public_payload_safe()
```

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

These are not FastAPI or Flask routes. They are handlers a transport layer can wrap later.

## Route Contract

### `GET /public/boot`

Purpose:

```text
Return the public boot payload for current engine status.
```

Empty expected state:

```text
active_cartridge: null
requires_persona_selection: true
chat_enabled: false
```

### `POST /public/select-persona`

Purpose:

```text
Load an available public persona identity.
```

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

Purpose:

```text
Defensive fallback for input arriving before persona selection.
```

Expected no-cartridge fallback:

```text
No persona cartridge is currently loaded. Choose a persona to begin.
```

Protected refusal:

```text
I cannot discuss protected engine internals.
```

## Current File Map

### Contracts and handoffs

```text
ENGINE_BOOT_READINESS_AUDIT_EB1.md
EMPTY_ENGINE_BOOT_CONTRACT_EB2.md
PERSONA_SELECTION_BOOT_CONTRACT_EB3.md
EMPTY_BOOT_TEST_PLAN_EB4.md
PUBLIC_BOOT_INTEGRATION_CONTRACT_EB8.md
BOOT_PATH_HANDOFF_EB10.md
PUBLIC_BOOT_API_ROUTE_CONTRACT_EB11.md
BOOT_SCREEN_UI_CONTRACT_EB13.md
BOOT_SCREEN_IMPLEMENTATION_BOUNDARY_EB14.md
PUBLIC_BOOT_ADAPTER_BOUNDARY_EB15.md
PUBLIC_ADAPTER_FIXTURES_EB16.md
THREAD_HANDOFF_BOOT_TRACK.md
```

### Backend/core

```text
backend/arche/ARCHEngine.py
backend/arche/public_api.py
backend/arche/neutral_response.py
backend/arche/public_boot.py
backend/arche/public_routes.py
backend/arche/__init__.py
```

### Tests

```text
tests/test_empty_engine_boot.py
tests/test_public_boot_payload.py
tests/test_neutral_engine_response.py
tests/test_public_boot_integration.py
tests/test_public_boot_routes.py
```

### Fixtures

```text
fixtures/public_boot_empty.json
fixtures/public_boot_brunel_loaded.json
fixtures/public_boot_persona_unavailable.json
fixtures/public_empty_input_response.json
```

## Fixture Meanings

### `fixtures/public_boot_empty.json`

Represents:

```text
engine online
no active cartridge
persona selection required
chat disabled
persona roster visible
```

Frontend behavior:

```text
show persona selection
hide or disable chat input
BRUNEL selectable
PSYRENE / GALBUD / CHIMERA disabled as IN DEV
```

### `fixtures/public_boot_brunel_loaded.json`

Represents:

```text
engine online
BRUNEL cartridge selected
persona selection no longer required
chat enabled
```

Important boundary:

```text
This does not mean BRUNEL behavior runtime is implemented.
It only means the public boot gate has been passed.
```

### `fixtures/public_boot_persona_unavailable.json`

Represents:

```text
user selected an IN DEV persona
backend rejects public load safely
chat remains disabled
```

### `fixtures/public_empty_input_response.json`

Represents:

```text
input arrived before persona selection
neutral fallback responds
no persona behavior occurs
```

## Public Allowed Fields

Top-level fields expected by frontend:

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

Persona row fields:

```text
persona_id
name
status
public_label
metadata
```

## Protected Boundary

Never expose:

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

Public errors must use:

```text
safe error code
safe human message
no traceback
no internal object dump
no backend path leak
```

## Frontend Constraint

This repo does not currently have a frontend surface.

Confirmed no ready frontend indicators:

```text
index.html
package.json
src/App.jsx
React
Vite
frontend shell
boot screen UI files
```

Therefore:

```text
Do not create fake UI files inside ARCHEngine.
Implement visual boot screen in a frontend repo or after a real frontend scaffold exists.
```

## Known Caution: Package Export Surface

During EB6, a bad package export update briefly truncated `backend/arche/__init__.py` and broke imports.

It was fixed at:

```text
47650a74048539be269efb28fc15603bf2378606
```

Rule:

```text
Do not rewrite backend/arche/__init__.py wholesale.
If export changes are needed, preserve the full existing export surface.
Prefer direct module imports for new experimental surfaces unless a stable facade is explicitly required.
```

## What Is Not Built Yet

```text
frontend boot screen
actual HTTP framework binding
session persistence
auth/session store
chat UI
normal chat route
model call path
BRUNEL behavior runtime
PSYRENE behavior runtime
GALBUD behavior runtime
CHIMERA persona creation flow
signal control profiles
pressure pot runtime
Delivery Room integration
state/mode compressor integration
hidden operator access implementation
```

## Recommended Next Task List

### Task A — Transport Binding Decision

Objective:

```text
Decide whether ARCHEngine should expose public route handlers through FastAPI, Flask, another backend, or leave transport to another repo.
```

Recommended name:

```text
EB17 — Transport Binding Decision
```

Scope:

```text
decision/contract only
no UI
no model calls
no persona behavior
```

### Task B — Public Transport Adapter Implementation

Objective:

```text
Wrap framework-neutral handlers in actual HTTP endpoints after transport is chosen.
```

Potential endpoints:

```text
GET  /public/boot
POST /public/select-persona
POST /public/empty-input
```

Scope:

```text
backend transport only
route tests
no UI
no model calls
no persona behavior
```

### Task C — Frontend Boot Screen Implementation

Objective:

```text
Implement EB13 boot screen in the correct frontend surface.
```

Scope:

```text
render boot payload
show locked persona list
enable BRUNEL selection
disable IN DEV personas
no chat box before persona selection
no visible operator/admin entry
```

### Task D — Session Boundary Contract

Objective:

```text
Define how selected persona state persists between boot payload and future chat route.
```

Scope:

```text
session contract only
no model calls
no persona behavior
```

### Task E — BRUNEL Runtime Contract

Objective:

```text
Define when BRUNEL identity load becomes BRUNEL behavior runtime.
```

Scope:

```text
contract first
no model calls until routing and behavior boundary are explicit
```

## Recommended Immediate Next Brick

Recommended:

```text
EB17 — Transport Binding Decision
```

Reason:

```text
The backend/core boot spine is complete.
The frontend surface does not exist in this repo.
The next architectural decision is whether this repo should expose HTTP routes or remain a framework-neutral engine package consumed by another app.
```

## Final Thread Summary

```text
We built the public boot spine without creating fake UI or leaking internals.
ARCHEngine now boots empty safely.
Public boot resolves to persona selection, not empty chat.
BRUNEL is selectable.
PSYRENE, GALBUD, and CHIMERA are visible as IN DEV.
CHIMERA appears last.
Chat is gated by chat_enabled.
Neutral fallback exists for no-cartridge/protected cases.
Framework-neutral route handlers exist.
Frontend fixtures exist.
The next decision is transport/frontend placement.
```
