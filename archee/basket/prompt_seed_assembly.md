# Basket: Prompt Seed Assembly Archaeology

## Status

Archaeology note. Do not implement blindly.

## Discovery

Prompt assembly is not currently a mature, centralized production surface in ARCHEngine.

Search found prompt-related material in several places:

```text
freemap/prompts.yaml
backend/arche/memory_manager.py
backend/arche/state_mode.py
backend/arche/seed_manager.py
backend/arche/public_api.py
basket/brunel_excavation.md
```

But no single locked production prompt builder was discovered yet.

## What Exists

### FREEMAP prompts

`freemap/prompts.yaml` is a model evaluation battery. It is not the ARCHE runtime priming prompt or production turn prompt.

### Memory prompt context

`backend/arche/memory_manager.py` has `assemble_prompt_memory_context(...)`, which returns compact memory lines safe to inject into ResponseSeed prompt ingredients.

This means memory-context preparation exists, but final prompt assembly ownership remains foggy.

### State / mode policy

`backend/arche/state_mode.py` defines mode call and seed policies before prompt construction.

State and mode are structural authority/posture, not personality.

### Seed manager

`backend/arche/seed_manager.py` owns background seed lifecycle only. It explicitly does not perform reflection, mutate memory, assign meaning, authorize behavior, or execute tasks.

### Public API boundary

`backend/arche/public_api.py` explicitly lists `model_prompts`, `cartridge_internals`, `seed_records`, `trust_routing`, and related internals as fields that must never be exposed.

## Current Doctrine

Prompt material is machinery, not public evidence.

User input is evidence.

Model prompts are private engine internals.

## Emerging Placement

The one-time priming prompt should likely live at the TRUST Balancer / model route boundary, because it depends on:

```text
provider
model tier
route identity
session stability
pooled/free fallback status
priming version
SYS64 decoder version
```

The normal turn prompt should receive compact prompt material derived from:

```text
user input
SYS64/C64 machine-state note
ResponseSeed
memory context
cartridge meaning sections
routing constraints
```

## Guardrails

Do not turn prompt assembly into a junk drawer.

Do not expose model prompts through the public API.

Do not let cartridges execute or inject arbitrary prompt prose.

Do not replace SYS64/C64 with verbose English metadata.

Do not implement priming until SYS64/C64 decoder expectations are clearer.

## Open Questions

1. What file should own production prompt assembly?
2. Should priming be owned by TRUST Balancer directly or by a small helper module under the TRUST/model boundary?
3. How should pooled routes such as OpenRouter/free be marked as requiring priming every request?
4. What exact compact fields should a normal turn prompt receive?
5. How does C64/SYS64 flow into ResponseSeed and then into model request construction?
