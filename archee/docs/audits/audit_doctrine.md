# ARCHE Audit Doctrine

## Governing principle

Assume intent before error.

Several ARCHE structures that appear duplicated are examples of layered architecture. A new auditor can easily mistake multiple representations of the same concern for accidental duplication when those layers actually serve different responsibilities.

The first question should not be:

> Why are there two?

The first question should be:

> Why were two needed?

Do not delete, merge, flatten, simplify, or refactor an apparent duplicate until its layer responsibility is classified.

## Recurring architectural pattern

ARCHE intentionally uses layered doubles:

```text
Facade
↓
Internals

Trace
↓
Execution

Container
↓
Behavior

Skeleton
↓
Organs

Compatibility
↓
Implementation
```

Many apparent duplicates are architectural seams. Flattening those seams can destroy useful separation.

## Classification before change

Every suspicious structure should first be labeled as one of:

- facade
- internal organ
- trace
- executor
- compatibility shim
- scaffold
- future placeholder
- operator surface
- deprecated remnant

Only after classification should refactoring begin.

## Delivery architecture

`backend/arche/delivery.py` is the outer delivery facade and trace compatibility surface.

`backend/arche/delivery_room/` owns the active Delivery Room internals:

```text
delivery.py
↓
delivery_room/
    Midwife
    ↓
    MetroGnome
    ↓
    Expression Gate
```

This is not duplication. It is encapsulation.

The outer delivery surface should remain stable while Midwife, MetroGnome, Expression Gate, pacing, interruption behavior, presentation shaping, and final expression internals evolve.

Do not merge `delivery.py` and `delivery_room/`.

## turn_trace.py

`turn_trace.py` is the operator-visible spine for one engine-facing moment.

It exists for:

- guts view
- diagnostics
- monitoring
- historical visibility
- operator understanding

It records the shape of a turn. It should not execute the turn.

It may reference major layers such as Quartermaster, FREEMAP, Routing Bridge, TRUST, Model, and Delivery Room, but it should not own their behavior or become tangled in their implementation.

The trace records. It does not act.

## turn_runner.py

`turn_runner.py` is intentionally inert right now.

Its current role is pulse / smoke-test skeleton, not the full runtime path.

Eventually it may become a dry-run harness or orchestrator for:

```text
Input
↓
Packet
↓
Attention
↓
Chamber
↓
CORE
↓
Quartermaster
↓
FREEMAP
↓
TRUST
↓
Model
↓
Delivery
```

But it should not be forced into that role before the organs are stable.

Do not assume inertness means abandonment.

Skeletons often precede organs.

## DeliveryTrace

`DeliveryTrace` should expose delivery behavior without collapsing the Delivery Room internals into the facade.

It should include trace visibility for:

- Midwife
- MetroGnome
- Expression Gate

The delivery internals report upward. The facade does not become the organs.

## Boot validation philosophy

`boot_validation.py` should validate minimum viable engine integrity, not every scaffold that happens to exist.

New subsystems should not automatically become boot-required simply because they were added.

Boot validation should distinguish:

- required
- optional
- scaffold
- future
- deprecated
- compatibility

Boot should protect existence, not freeze evolution.

It validates shape, duplicates, required layer IDs, and ordering. It should not import subsystems, execute stages, call models, or enforce behavior.

## Package surface philosophy

`backend/arche/__init__.py` should expose stable facades, trace containers, operator-visible surfaces, runtime entry points, and compatibility exports where needed.

It should not expose every internal organ.

Internal subsystems should remain encapsulated unless they are intentionally part of the public architectural surface.

Preferred package surface:

- stable facades
- operator-visible surfaces
- runtime entry points
- compatibility exports where needed

## Cooling Manager ownership

Relationship trust is not cleanly owned by one existing layer yet.

Possible ownership crosses:

- TRUST Balancer
- State / Mode
- behavior subsystem
- future relationship-governance layer

`behavior/cooling_manager.py` being outside `backend/arche/` may be intentional because cooling is behavioral and relational, not merely internal routing logic.

Cooling Manager owns trust-zero cooling and repair floor behavior. It does not own cognition routing, model routing, state/mode authority, or memory erasure.

Do not move or wire it deeper until ownership is decided.

Cooling is not inference. Cooling is behavior.

## Manifest philosophy

`manifest.py` should describe current structural reality plus declared intentional scaffolds.

It should not be only philosophy, only filesystem inventory, or future fantasy.

The manifest should answer:

- What exists?
- Why does it exist?
- Is it active, scaffolded, compatibility-only, future-facing, deprecated, or orphaned?

The manifest is for orientation, diagnostics, docs, boot validation, and guts views. It should not execute behavior.

Useful labels include:

- ACTIVE
- SCAFFOLD
- COMPATIBILITY
- FUTURE
- DEPRECATED
- ORPHANED

## Chamber vs Judgment

`judgment.py` should be treated as compatibility / legacy surface.

New development should target `chamber.py`.

Do not delete `judgment.py` until imports, tests, and compatibility paths prove it is safe.

## Mistakes fresh auditors make

Fresh auditors are likely to assume:

- two similar files means duplication
- inert files are dead files
- facades should be merged with internals
- traces should execute behavior
- compatibility shims are useless
- scaffolds are broken implementations
- future-facing structures are clutter
- incompleteness means accident

Those assumptions are dangerous in ARCHE.

## Required audit process

Before deleting, merging, simplifying, or refactoring anything, ask:

```text
Trace or execution?
Facade or internals?
Skeleton or organ?
Compatibility or implementation?
Container or behavior?
Present reality or future scaffold?
```

If the structure is intentional complexity, preserve it.

If the structure is accidental complexity, remove it only after proving no boundary responsibility is being destroyed.

## Final rule

Do not delete apparent duplicates until their layer responsibility is understood.

Accidental complexity should be removed.

Intentional complexity should be preserved.

Assume intent before error.
