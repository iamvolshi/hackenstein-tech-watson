# ARCHE Architecture Audit V1

Checkpoint: Delivery Room V0.1 integration audit

Date: 2026-06-06
Repo: ArchePersona/ARCHEngine

## Purpose

This audit freezes subsystem growth long enough to compare the real repository against the architecture described in handoffs.

The goal is not to add more boxes. The goal is to identify what exists, what is wired, what is duplicated, what is stale, and what only exists as doctrine.

## Executive finding

ARCHEngine now has enough real structure that integration correctness matters more than additional subsystem creation.

The repo contains working structural primitives for:

- FREEMAP catalog/testing pipeline
- Quartermaster resource posture
- Routing bridge from Quartermaster to FREEMAP to TRUST
- TRUST Balancer routing decisions
- Delivery Room V0.1 primitives
- Cooling Manager trust-zero recovery primitive
- Full turn trace scaffold
- Older inert architecture layers for packet, language, attention, chamber, pressure, whisperers, myth, state/mode, core, model, delivery, archive, seeds, cartridge, governance, and manifest

The main risk is no longer missing imagination. The main risk is stale maps, duplicate concepts, and unwired modules.

## Audit categories

### Exists and wired

These modules exist and are connected through imports or package exports.

#### backend/arche/quartermaster.py

Status: exists and partly wired.

Exports through `backend/arche/__init__.py`:

- `QUARTERMASTER_VERSION`
- `ResourceBudget`
- `QuartermasterRequest`
- `QuartermasterDecision`
- `QuartermasterTrace`
- `create_quartermaster_trace`
- `decide_resource_posture`

Used by:

- `backend/arche/routing_bridge.py`

Notes:

Quartermaster owns resource posture. It does not call models. It decides free-first, paid escalation permission, emergency escalation permission, and admin override posture.

#### backend/arche/routing_bridge.py

Status: exists and wired.

Exports through `backend/arche/__init__.py`:

- `ROUTING_BRIDGE_VERSION`
- `FreemapChoice`
- `RoutingBridgeTrace`
- `load_freemap_choice`
- `policy_from_freemap`
- `route_with_quartermaster`

Pipeline implemented:

```text
Quartermaster
-> FREEMAP catalog choice
-> TRUST policy
-> TRUST route decision
```

Notes:

This is the strongest newly connected subsystem. It makes the handoff doctrine real: Quartermaster first, FREEMAP second, TRUST third.

#### backend/arche/trust_balancer.py

Status: exists and wired.

Exports through `backend/arche/__init__.py`.

Used by:

- `backend/arche/routing_bridge.py`
- `backend/arche/turn_trace.py`

Notes:

TRUST Balancer selects cognition route containers only. It does not execute model calls. Normal users do not select or see model names.

#### backend/arche/delivery_room/

Status: exists as active V0.1 package.

Files present:

- `backend/arche/delivery_room/__init__.py`
- `backend/arche/delivery_room/midwife.py`
- `backend/arche/delivery_room/metrognome.py`
- `backend/arche/delivery_room/expression_gate.py`

Package exports include:

- `DeliveryRequest`
- `DeliveryEnvelope`
- `prepare_delivery`
- `PaceRequest`
- `PaceDecision`
- `choose_pacing`
- `ExpressionGateState`
- `ExpressionGateRequest`
- `ExpressionGateDecision`
- `evaluate_expression_gate`

Notes:

The earlier import-order bug has been resolved because `expression_gate.py`, `metrognome.py`, and `midwife.py` now exist.

### Exists but orphaned or only partially wired

#### behavior/cooling_manager.py

Status: exists but orphaned.

The file exists and implements `CoolingManager`, but it is not yet imported by `backend/arche/__init__.py`, TRUST Balancer, state/mode, turn runner, or any trust-loop owner.

Risk:

Trust-zero recovery doctrine exists as code, but no runtime path calls it.

Required integration:

```text
trust == 0
-> enter_cooling()
-> suppress repetitive escalation loop while cooling
-> restore_trust_floor(0) after cooling expires
-> complete_cooling() after repair state is acknowledged
```

#### freemap/catalog_loader.py

Status: exists, useful, but not used by `routing_bridge.py`.

`routing_bridge.py` currently implements its own catalog loading logic instead of importing `load_catalog()` or `lookup_model()` from `freemap/catalog_loader.py`.

Risk:

Two catalog lookup paths can drift.

Recommendation:

Either:

1. Make `routing_bridge.py` call `freemap.catalog_loader.load_catalog()`, or
2. Declare `catalog_loader.py` a CLI/helper module and keep routing bridge self-contained.

Do not leave both as unstated authorities.

#### backend/arche/delivery.py

Status: exists as older inert delivery scaffold.

The newer active package is `backend/arche/delivery_room/`, but the architecture manifest and full turn trace still point to `backend.arche.delivery`.

Risk:

Two Delivery Room representations now exist:

- older trace scaffold: `backend/arche/delivery.py`
- newer active package: `backend/arche/delivery_room/`

Recommendation:

Keep `backend/arche/delivery.py` as the trace container if desired, but explicitly mark it as DeliveryTrace compatibility. Make `delivery_room/` the active output pipeline package.

#### backend/arche/turn_runner.py

Status: exists but still inert.

It only creates a `FullTurnTrace` and appends a note. It does not yet run Packet -> Core -> Quartermaster -> FREEMAP -> TRUST -> Model -> Delivery Room.

Risk:

The repo has connected subsystems, but no single turn execution path proves end-to-end integration.

Recommendation:

Add a V0.2 turn runner later, after manifest cleanup, that exercises routing and delivery without calling a real model.

### Placeholder / structural only

These modules are intentionally structural and do not yet execute behavior.

- `backend/arche/attention.py`
- `backend/arche/chamber.py`
- `backend/arche/core.py`
- `backend/arche/delivery.py`
- `backend/arche/governance.py`
- `backend/arche/manifest.py`
- `backend/arche/turn_trace.py`

This is acceptable, but the docs and manifest must not imply more execution than exists.

### Deprecated compatibility layer

#### backend/arche/judgment.py

Status: safe compatibility shim.

The file explicitly states that Judgment Engine language has been replaced by The Chamber / The Lords and re-exports aliases from `backend.arche.chamber`.

Recommendation:

Keep temporarily. Do not build new behavior against `judgment.py`.

## Stale manifest findings

`backend/arche/manifest.py` is now behind the real architecture.

Missing or stale entries:

- Quartermaster is missing.
- FREEMAP is missing.
- Routing Bridge is missing.
- Delivery Room still points to `backend.arche.delivery`, not `backend.arche.delivery_room`.
- Cooling Manager is missing.
- Output-side pipeline is not represented as Midwife -> MetroGnome -> Expression Gate.

Required manifest update:

```text
CORE
-> Quartermaster
-> FREEMAP
-> Routing Bridge
-> TRUST Balancer
-> Model
-> Delivery Room
   -> Midwife
   -> MetroGnome
   -> Expression Gate
-> User
```

## Naming drift findings

### Delivery / Delivery Room

Current drift:

- `backend/arche/delivery.py`
- `backend/arche/delivery_room/`

Decision needed:

- Use `delivery_room/` for active primitives.
- Keep `delivery.py` only as trace compatibility, or merge it into `delivery_room/trace.py` later.

### FREEMAP catalog loading

Current drift:

- `freemap/catalog_loader.py` owns catalog helper types.
- `backend/arche/routing_bridge.py` performs its own catalog read.

Decision needed:

- One catalog authority.

### Lords / Judgment

Current drift:

- `judgment.py` remains as compatibility shim.
- `chamber.py` is the real direction.

Decision:

- Continue using Chamber / Lords.
- Keep `judgment.py` only for old import compatibility.

### Trust / Cooling

Current drift:

- TRUST Balancer owns model routing trust/cognition route logic.
- `behavior/cooling_manager.py` owns relationship rupture recovery.

Decision needed:

- Do not mix cognition routing trust with relationship trust without an explicit relationship-state owner.

## Broken import risk

No immediate broken import was found in the inspected new paths.

Confirmed:

- `backend/arche/__init__.py` exports Quartermaster, routing bridge, and TRUST symbols.
- `backend/arche/routing_bridge.py` imports existing symbols from `quartermaster.py` and `trust_balancer.py`.
- `backend/arche/delivery_room/__init__.py` imports files that now exist.

Known risk remains:

The audit did not execute the full test suite. This is a repository-level source audit, not a runtime import test.

## Reality versus philosophy

### Reality: code-backed

- Packet trace scaffold
- Language trace scaffold
- Attention / Sniffer / Triage containers
- Chamber / Lords containers
- Pressure containers
- Whisperer containers
- Governance / Tribunal authority containers
- State / Mode containers
- CORE containers
- Quartermaster resource posture
- FREEMAP scripts and catalog scaffold
- Routing bridge
- TRUST Balancer
- Model trace containers
- Delivery trace scaffold
- Delivery Room V0.1 active primitives
- Archive trace containers
- Seed trace containers
- Cooling Manager primitive

### Philosophy: not yet truly wired

- Live Sensor -> Packet Broker ingestion
- Real sniffer detection
- Real triage scoring
- Real Lord agent execution
- Tribunal consensus execution
- State/mode transition execution
- CORE prompt/seed assembly
- Model API execution through TRUST decision
- Delivery Room applied to real model output in turn runner
- Archive writes
- Trainer promotion
- HIVE / ARK query path
- Courthouse Shadow logging
- Superintendent / BYOK manager
- Cooling Manager integration into relationship trust loop

## Priority order

### P0: Update canonical manifest

Bring `backend/arche/manifest.py` into alignment with real architecture.

Add:

- Quartermaster
- FREEMAP
- Routing Bridge
- Delivery Room package
- Cooling Manager if it remains outside `backend/arche`

Clarify `backend.arche.delivery` versus `backend.arche.delivery_room`.

### P1: Choose one FREEMAP catalog authority

Either route through `freemap/catalog_loader.py` or declare routing bridge self-contained.

### P2: Export or relocate CoolingManager

Either:

- move `behavior/cooling_manager.py` under `backend/arche/behavior/`, or
- add a package-level strategy for behavior primitives outside backend.

Current location works as a file, but is not integrated into the engine package.

### P3: Add a smoke-test import file

Create a tiny script or test that imports:

```python
from backend.arche import (
    QuartermasterRequest,
    route_with_quartermaster,
    TrustBalanceRequest,
    resolve_cognition_route,
)

from backend.arche.delivery_room import (
    DeliveryRequest,
    prepare_delivery,
    PaceRequest,
    choose_pacing,
    ExpressionGateRequest,
    evaluate_expression_gate,
)
```

This catches the exact class of bug already discovered.

### P4: Build no-model end-to-end dry turn

After manifest cleanup, create a dry turn that does not call a model:

```text
fake input
-> packet trace
-> quartermaster request
-> routing trace
-> fake model output
-> midwife
-> metrognome
-> expression gate
-> delivered expression
```

That becomes the first real integration proof.

## Architecture freeze recommendation

Do not add new subsystems until P0-P3 are complete.

The next useful work is not another concept. The next useful work is making the existing concepts import cleanly, show up in the manifest, and prove a no-model turn can traverse the spine.
