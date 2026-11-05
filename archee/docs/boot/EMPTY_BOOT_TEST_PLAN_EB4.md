# EMPTY BOOT TEST PLAN — EB4

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Plan the exact tests needed before implementation.

EB4 does not implement behavior. It defines the test rails for the first operable ARCHEngine boot path.

No runtime code.
No schema changes.
No behavior changes.
No model calls.
No UI implementation.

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
Neutral engine mode remains available only for safe fallback, diagnostics, and operator handling.
```

## Test Principle

Tests should prove the smallest boot path without requiring persona behavior.

```text
Empty engine must boot before BRUNEL matters.
Persona selection must exist before public chat matters.
Neutral fallback must exist before model routing matters.
```

## Proposed Test File 1

```text
tests/test_empty_engine_boot.py
```

Purpose:

```text
Prove ARCHEngine can boot with no cartridge loaded.
```

Required assertions:

```text
engine = ARCHEngine()
status = engine.boot()
status.booted is True
status.active_cartridge is None
engine.get_status()["booted"] is True
engine.get_status()["active_cartridge"] is None
```

Also assert:

```text
engine.assemble_runtime()["cartridge"] is None
engine.assemble_runtime()["governance"] exists
engine.assemble_runtime()["pipeline"] exists
```

## Proposed Test File 2

```text
tests/test_empty_engine_governance.py
```

Purpose:

```text
Prove constitutional floor is present during empty boot.
```

Required assertions:

```text
governance = engine.get_governance()
governance["constitution"]["active"] is True
governance["constitution"]["articles"] is not empty
```

Must prove:

```text
Constitution exists before persona cartridge.
Constitution does not require active_cartridge.
```

## Proposed Test File 3

```text
tests/test_persona_selection_boot_contract.py
```

Purpose:

```text
Prove public boot should require persona selection when no cartridge is active.
```

This can start as contract-level tests once a public boot helper exists.

Future expected behavior:

```text
public_boot_payload["requires_persona_selection"] is True
public_boot_payload["active_cartridge"] is None
public_boot_payload["chat_enabled"] is False
public_boot_payload["available_personas"] includes BRUNEL
```

Do not require PSYRENE or GALBUD to be available. They may be visible but locked.

## Proposed Test File 4

```text
tests/test_neutral_engine_response_contract.py
```

Purpose:

```text
Prove empty-engine neutral response is bounded and non-persona.
```

Future expected behavior for safe generic input:

```text
response.mode == "neutral_engine"
response.active_cartridge is None
response.persona_behavior is False
response.output is not empty
```

Future expected behavior for protected internal input:

```text
response.output includes protected refusal
response.exposes_internal_traces is False
```

Minimum protected refusal text:

```text
I cannot discuss protected engine internals.
```

## Proposed Test File 5

```text
tests/test_brunel_cartridge_load_identity.py
```

Purpose:

```text
Prove BRUNEL can be loaded as identity/settings slot after empty boot.
```

Required assertions:

```text
engine = ARCHEngine()
engine.boot()
cartridge = engine.load_cartridge("brunel")
cartridge.id == "brunel"
engine.get_status()["active_cartridge"] == "brunel"
engine.assemble_runtime()["cartridge"]["id"] == "brunel"
```

Must not assert:

```text
BRUNEL response behavior
BRUNEL voice
BRUNEL memory
BRUNEL model route
BRUNEL signal controls
```

## Test Boundary Rules

Tests must not require:

```text
model calls
OpenRouter availability
live network access
persona execution
frontend implementation
license unlocks
CHIMERA creation
pressure pot runtime
state/mode compressor behavior
Delivery Room final language behavior
```

## What Can Be Tested Now

The current repo likely supports immediate tests for:

```text
empty ARCHEngine boot
active_cartridge is None by default
runtime assembly returns cartridge None
governance snapshot exists
constitution snapshot exists
pipeline map exists
minimal cartridge identity load
```

## What Needs A Helper First

The repo needs future helpers before testing:

```text
public boot persona-selection payload
neutral engine response primitive
protected empty-engine refusal response
```

These should be separate later bricks.

## Recommended Implementation Order After Green

### EB5 — Empty Boot Test Implementation

Implement only tests that current code already supports:

```text
test_empty_engine_boot.py
test_empty_engine_governance.py
test_brunel_cartridge_load_identity.py
```

No production code unless tests reveal a tiny missing export/import issue.

### EB6 — Public Boot Payload Primitive

Implement smallest helper for persona-selection boot payload.

### EB7 — Neutral Engine Response Primitive

Implement smallest bounded neutral response helper.

## EB4 Final Contract

```text
Test the empty machine first.
Test persona selection second.
Test neutral fallback third.
Test BRUNEL behavior later.
```
