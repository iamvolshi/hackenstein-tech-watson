# Brunel to ARCHE Migration Audit

Status: migration audit only.

Source repo:

```text
ArchePersona/brunel
```

Target repo:

```text
ArchePersona/ARCHEngine
```

## Ground Rule

```text
Do not copy Brunel wholesale.
Mine Brunel for concepts, heuristics, contracts, and missing tests.
Translate only into small ARCHEngine homes.
```

Brunel is a product/runtime repo. ARCHEngine is the engine substrate.

Storage clients, deployment code, frontend code, provider routing, and app glue should not be moved into ARCHEngine as-is.

---

## Migration Candidates

| Brunel Source | Concept Found | ARCHEngine Home | Decision | Risk | Next Action |
|---|---|---|---|---|---|
| `backend/rk_engine.py` | Sniffers, six-agent council, tribunal-like voting, state/mode selection, behavioral directive generation, internal leakage protection | `backend/arche/observation/`, `backend/arche/chamber_primitives/`, `backend/arche/state_mode.py`, `backend/arche/governance_primitives/`, `backend/arche/delivery_primitives/` | Mine only | High risk if copied wholesale; likely contains mixed app/runtime/behavior logic | Clump B1: mine state/mode heuristics into audit notes and tests |
| `backend/arche/core.py` | Brunel-flavored response seed shaping, mediator posture, memory presearch, delivery policy, packet/runtime fields | `backend/arche/core.py`, `backend/arche/core_from_tribunal.py`, `backend/arche/delivery_primitives/` | Diff against ARCHEngine core before moving anything | Medium risk of overwriting cleaner ARCHEngine primitives | Clump B2: compare Brunel core to ARCHEngine core |
| `backend/server.py` | Session shape, continuity synopsis, context pages, admin override, memory insertion/fetch, packet broker payloads, Courthouse hooks | ARCHEEngine tests and adapter contracts only | Requirements evidence only | High risk if imported; app glue and storage dependencies do not belong in core | Extract session/context contract examples only |
| Courthouse shadow/runtime hooks in `backend/server.py` | Runtime state/mode override, shadow logging, governance bridge expectations | future Courthouse adapter; `backend/arche/governance_primitives/`; `backend/arche/state_mode.py` | Document interface only | High risk if wired before basic contracts are stable | Create interface audit, no behavior wiring yet |
| Supabase memory helpers | Memory fetch/insert contract, fact extraction, prompt memory shaping | `backend/arche/meaning_primitives/`, `backend/arche/seeds.py`, continuity packet tests | Extract contract only | Storage implementation should not enter ARCHEngine | Build storage-free memory contract tests later |
| Delivery response behavior in Brunel runtime | Practical response shaping, internal leakage prevention, final delivery expectations | `backend/arche/delivery_primitives/`, `backend/arche/delivery_from_model.py`, continuity consumer surfaces | Mine behavior rules | Medium risk of duplicating delivery logic | Add delivery behavior audit before code movement |
| `backend/model_client.py` | Provider fallback, model aliases, context trimming, runtime token handling | Product runtime, not ARCHEEngine core | Do not migrate directly | Provider code would contaminate engine core | Extract only abstract routing contract if needed |
| `frontend/` | UI behavior, user interaction surfaces | Not ARCHEEngine | Do not migrate | Frontend belongs to product shell | None |
| `backend/requirements.txt` | Product runtime dependencies | Not ARCHEEngine unless tests reveal missing package | Do not migrate wholesale | Dependency bloat | None |

---

## Do Not Bring Over Directly

```text
backend/server.py runtime glue
Mongo/Supabase clients
frontend code
Render/deploy wiring
OpenRouter/provider client code
large mixed rk_engine.py blocks
```

---

## Highest-Value First Pass

```text
Clump B1 — mine backend/rk_engine.py for state/mode heuristics
```

Goal:

```text
Find behavioral ideas ARCHEngine lacks.
Do not copy implementation.
Translate only into small tests or primitives.
```

Likely output:

```text
BRUNEL_RK_ENGINE_MINING_AUDIT.md
```

Potential ARCHE targets:

```text
backend/arche/state_mode.py
backend/arche/observation/
backend/arche/chamber_primitives/
backend/arche/governance_primitives/
backend/arche/delivery_primitives/
```

---

## Second Pass

```text
Clump B2 — compare Brunel backend/arche/core.py against ARCHEngine backend/arche/core.py
```

Goal:

```text
Identify missing response seed fields, mediator posture rules, memory presearch rules, and delivery policy concepts.
```

No overwrite.

---

## Migration Standard

A Brunel concept can move into ARCHEngine only if it passes all checks:

```text
1. It is engine substrate, not product glue.
2. It has a single current home.
3. It can be represented as a small primitive/helper/test.
4. It does not introduce provider calls.
5. It does not introduce persistence.
6. It does not mutate live runtime behavior without a specific green test.
7. It does not violate facade rules.
```

---

## Current Decision

```text
Proceed with audit/mining only.
No code migration yet.
First target: backend/rk_engine.py.
```
