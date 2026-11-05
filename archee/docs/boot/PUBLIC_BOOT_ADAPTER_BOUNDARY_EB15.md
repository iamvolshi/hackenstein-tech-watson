# PUBLIC BOOT ADAPTER BOUNDARY — EB15

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define how an external frontend should call the public boot surfaces owned by ARCHEngine.

EB15 is boundary documentation only.

No UI.
No frontend scaffold.
No model calls.
No persona behavior.
No signal controls.
No transport framework dependency.

## Current Backend Surfaces

ARCHEngine already owns these public boot surfaces:

```text
create_public_boot_payload()
create_public_boot_payload_from_engine(engine)
select_public_persona(engine, persona_id)
create_public_empty_input_response(engine, raw_input)
get_public_boot(engine)
post_public_select_persona(engine, request_body)
post_public_empty_input(engine, request_body)
```

## Adapter Responsibility

An external frontend adapter should do only three things:

```text
1. Ask ARCHEngine for the public boot payload.
2. Render persona selection from that payload.
3. Send selected persona_id back to ARCHEngine.
```

The adapter must not know or expose internal engine structure.

## Required Frontend Calls

### Boot payload

Frontend boot sequence:

```text
frontend loads
↓
GET /public/boot
↓
render persona list
```

Expected empty response shape:

```text
active_cartridge: null
requires_persona_selection: true
chat_enabled: false
available_personas: list
```

### Persona selection

Frontend selection sequence:

```text
user selects BRUNEL
↓
POST /public/select-persona
body: { persona_id: "brunel" }
↓
receive updated boot payload
↓
if chat_enabled true, transition to chat surface
```

### Defensive empty input

The frontend should not show chat input before persona selection.

If input somehow arrives before selection:

```text
POST /public/empty-input
body: { input: <text> }
```

Expected behavior:

```text
neutral fallback
no persona behavior
protected-internal refusal when needed
```

## Adapter Must Not Call

The public frontend adapter must not call or expose:

```text
assemble_runtime()
get_governance()
get_pipeline_map()
manifest internals
constitution internals
municipal code internals
tribunal traces
pressure traces
model prompts
cartridge internals
admin surfaces
```

## Payload Trust Boundary

Only these top-level public fields are expected for boot UI use:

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

Frontend should ignore unknown fields.
Frontend should not depend on private fields.
Frontend should treat missing required fields as a safe failure.

Safe failure:

```text
Show persona selection unavailable message.
Do not open chat.
Do not expose raw errors.
```

## Public Persona Row Contract

Each persona row may use:

```text
persona_id
name
status
public_label
```

Current locked roster:

```text
brunel   BRUNEL   available   Steady reasoning companion
psyrene  PSYRENE  in_dev      Expressive emotional companion
galbud   GALBUD   in_dev      Friendly everyday companion
chimera  CHIMERA  in_dev      Create a new persona
```

Status display mapping:

```text
available → AVAILABLE
in_dev    → IN DEV
locked    → LOCKED
```

## Chat Gate Rule

Frontend must obey:

```text
chat_enabled false = no chat input
chat_enabled true = chat surface may open
```

Do not infer chat availability from persona name alone.
Use `chat_enabled` from the payload.

## Error Handling

Public adapter may receive safe error payloads such as:

```json
{
  "error": "persona_unavailable",
  "message": "That persona is in development."
}
```

Adapter response:

```text
show message
keep persona selection visible
keep chat disabled
```

Adapter must not render stack traces, internal object dumps, or raw exception details.

## Operator Boundary

Public boot adapter must not show a visible operator login on the boot screen.

Operator access belongs to a separate protected path or hidden gesture in the frontend repo, not to the public boot adapter contract.

## Recommended Next Brick

If staying in ARCHEngine:

```text
EB16 — Public Adapter Test Fixtures
```

Scope:

```text
Add stable JSON-like fixture examples for external frontend consumers.
No UI.
No route changes.
No model calls.
```

If moving to frontend repo:

```text
Frontend EB1 — Boot Screen Implementation
```

Scope:

```text
Implement the EB13 boot screen using the EB15 adapter boundary.
```

## EB15 Final Boundary

```text
External frontend reads public boot payload.
External frontend renders persona selection.
External frontend selects available persona by persona_id.
ARCHEngine keeps internals private.
Chat opens only when public payload says chat_enabled true.
```
