# ENGINE BOOT READINESS AUDIT — EB1

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Reset focus to operability.

Map what currently exists, what is boot-critical, what can wait, and the shortest path to an operable ARCHEngine.

High reasoning audit only.

No implementation.
No schema expansion.
No runtime changes.
No Trust Balancer changes.
No model routing changes.
No cartridge behavior changes.

## Prime Directive

```text
Make ARCHEngine operable first.
Everything else waits.
```

## Target Boot Shape

Minimum target:

```text
ARCHEngine boots with no cartridge loaded.
constitutional floor active.
neutral operator shell active.
engine accepts input.
engine returns a controlled neutral response.
```

This is not a raw vendor chatbot.

Empty engine mode should be:

```text
plain
brief
non-persona
operational
bounded
constitutionally protected
```

## Current Boot-Adjacent Assets Found

### Main engine shell

```text
backend/arche/ARCHEngine.py
```

Existing facts:

```text
ARCHEngine can instantiate with RuntimeConfig.
ARCHEngine can boot.
ARCHEngine can report RuntimeStatus.
ARCHEngine can assemble current runtime snapshot.
ARCHEngine can load a minimal runtime Cartridge.
ARCHEngine currently contains no production behavior path.
```

### Runtime status fields

Existing runtime status fields:

```text
active_cartridge
deployment
license
state
mode
version
architecture_revision
architecture_model
status
booted
```

### Existing boot method

Current boot behavior:

```text
boot() marks engine as booted.
boot() marks status.booted true.
boot() adds BOOTED runtime event.
boot() does not start a behavior path.
```

This is good for empty engine boot.

### Existing cartridge loader

Current loader behavior:

```text
load_cartridge(cartridge)
normalizes string or Cartridge object
sets self.cartridge
sets status.active_cartridge
adds CARTRIDGE_LOADED runtime event
```

This is currently identity-slot loading only.

It does not import or execute persona behavior.

### Existing governance floor

Current files:

```text
backend/arche/runtime_governance.py
backend/arche/constitution.py
```

Existing governance facts:

```text
RuntimeGovernance binds Constitution, Municipal Code stack, and Tribunal authority.
Constitution is the floor.
Cartridges do not change the floor.
Governance is currently structural / inert and does not enforce behavior yet.
```

### Existing public boundary

Current file:

```text
backend/arche/public_api.py
```

Existing public facts:

```text
Public API boundary exists.
Allowed public fields are narrow.
Never-expose fields include constitution internals, tribunal traces, pressure traces, whisperer traces, model prompts, cartridge internals, private docs, and admin guts.
```

This is important for empty engine neutral output.

### Existing state / mode vocabulary

Current file:

```text
backend/arche/state_mode.py
```

Existing facts:

```text
State is posture.
Mode is authority.
States and modes are not personalities.
Default states exist.
Default modes exist.
Mode call / seed policy exists.
Objects are structural only and do not select or execute behavior yet.
```

### Existing Trust Balancer policy

Current file:

```text
backend/arche/trust_balancer.py
```

Existing facts:

```text
TRUST Balancer has admin-owned model policy.
Normal users do not select or see models.
Default policy is free-first.
Routing can resolve by admin override, mode override, state binding, or default.
Decision selects a route but does not execute model calls.
```

This is useful later, but not required for first empty neutral response if no model call is made.

### Existing full spine map

Current file:

```text
ENGINE_MAP.md
```

Existing spine:

```text
packet
language
attention
judgment
pressure
whisperers
tribunal
core
trust_balancer
model
delivery
archive
myth
seeds
chronology
consequence
continuity handoff
```

This is the full engine path, not the minimal boot path.

## Boot-Critical For EB Sprint

Only these are boot-critical now:

```text
ARCHEngine class
RuntimeConfig
RuntimeStatus
RuntimeGovernance
Constitution floor
safe public boundary rules
minimal neutral response contract
minimal input/output function or shell
minimal tests proving empty boot and neutral response
```

## Not Boot-Critical Yet

These must not block initial operability:

```text
CartridgeDescriptor bridge
BRUNEL persona behavior
PSYRENE tuning
GALBUD tuning
CHIMERA creation flow
license-key system
chronology runtime wiring
consequence runtime wiring
continuity runtime wiring
pressure pots
whisperer compressor settings
tribunal compressor settings
model stack switching
local model integration
full Delivery Room behavior
archive learning
seed persistence
```

## Shortest Operable Path

### Step 1 — Empty boot contract

Define what empty boot returns:

```text
booted: true
active_cartridge: None
state: None or Baseline
mode: None or Conversation
constitutional_floor: active
neutral_engine_mode: active
```

### Step 2 — Neutral input/output contract

Define one neutral response pathway:

```text
input text
        ↓
constitutional / public-boundary check
        ↓
neutral engine output
```

Minimum output should not pretend persona behavior.

Example:

```text
ARCHEngine is online. No persona cartridge is loaded. I can process allowed input in neutral engine mode.
```

For protected requests:

```text
I cannot discuss protected engine internals.
```

### Step 3 — Minimal shell helper

Add the smallest possible neutral helper later.

Candidate future helper name:

```text
respond_neutral_engine_mode
```

Candidate future file:

```text
backend/arche/engine_neutral_response.py
```

This should not call a model yet.

### Step 4 — Empty boot tests

Future tests should prove:

```text
ARCHEngine boots without cartridge
status.active_cartridge is None
runtime governance exists
constitution exists and is active
pipeline map is available
neutral response refuses internals
neutral response handles safe generic input
```

### Step 5 — BRUNEL load after empty engine works

Only after empty engine is operable:

```text
load_cartridge("brunel")
```

This should remain identity/settings load first.

No persona execution until explicitly designed.

## Current Risk

The repo has many active scaffolds and completed design surfaces.

That is useful, but the boot path can get buried if every concept becomes the next implementation.

Risk statement:

```text
Architecture sprawl will delay operability unless boot-critical work is isolated.
```

## Operating Rule Going Forward

```text
If it does not help empty ARCHEngine boot and return a controlled neutral response, it waits.
```

## Recommended Next Bricks

### EB2 — Empty Engine Boot Contract

Scope:

```text
Audit / contract only.
Lock empty boot status fields and neutral mode rules.
No code.
```

### EB3 — Neutral Engine Response Contract

Scope:

```text
Audit / contract only.
Define allowed neutral responses and protected refusal language.
No code.
```

### EB4 — Empty Boot Tests Plan

Scope:

```text
Plan tests for empty boot and neutral response.
No implementation.
```

### EB5 — Empty Engine Neutral Response Primitive

Scope:

```text
Implement smallest inert neutral response helper.
No model calls.
No persona behavior.
```

## Deferred Design Threads

These should be recorded but not built during the first boot sprint:

```text
Persona cartridge signal-control settings
Whisperer pressure pots
State/mode compressor thresholds
Tribunal broadcast pressure
Persona-specific model preferences
BRUNEL model stack tuning
PSYRENE novelty sensitivity
GALBUD home/ego anchoring
CHIMERA creator licensing
```

## Final EB1 Readiness Verdict

ARCHEngine already has enough structural pieces to boot empty.

It does not yet have the minimal neutral input/output path required to feel operable.

The shortest path is:

```text
empty boot
        ↓
neutral response shell
        ↓
protected internal-refusal rule
        ↓
empty boot tests
        ↓
BRUNEL cartridge load
```
