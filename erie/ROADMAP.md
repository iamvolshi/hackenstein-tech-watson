# ERIE Roadmap

## Current Release Baseline

### v1.0.2 — Platform Complete

The ERIE platform is feature complete at the existing v1.0.2 boundary.

Delivered baseline:

- Engine
- Runtime
- Platform
- Reference Storage Adapters
- Reference Retrieval Adapter
- Deterministic execution model
- Public application interfaces
- Complete reference implementation
- Comprehensive automated verification

The v1.0.2 baseline remains the platform foundation. The current work is a post-platform construction phase that sharpens ERIE's retrieval, understanding, seed, and answer-readiness boundaries.

---

## Current Implemented Construction Phase

The active construction phase has implemented the target-directed retrieval and answer-readiness stack through **ERIE-010**.

```text
ERIE-005  Target-Directed Retrieval Planning
ERIE-006  Retrieval Execution & Evidence Binding
ERIE-007  Evidence Sufficiency Evaluation
ERIE-008  Retrieval Understanding Report
ERIE-009  Piggyback Seed Integration for Retrieval Understanding
ERIE-010  Evidence-Grounded Answer Readiness Packet
```

Latest reported verification after ERIE-010:

- **5,201 automated tests passing**
- **240 tests in `tests/test_target/`**
- `ruff` clean across `src/erie/target` and `tests/test_target`
- `mypy --strict` clean across all 16 source files in `src/erie/target`
- `pytest` passing

---

## Current Architecture Direction

The current architecture lock is recorded in [ARCHITECTURE-LOCK.md](ARCHITECTURE-LOCK.md).

The construction phase does not discard the existing ERIE platform. It adds the missing target, retrieval, sufficiency, understanding, seed, and answer-readiness objects needed for traceable evidence-grounded answering.

The locked direction remains:

```text
TEMPUS
  ↓
CHRONOS
  ↓
ERIE
  ↓
SHERLOCK

WATSON remains separate and optional.
```

The governing rule remains:

> **Observe first. Preserve the path. Separate evidence from interpretation. Never decide for the user what the evidence does not establish.**

---

## Implemented Retrieval / Understanding Stack

The current implemented ERIE retrieval stack is:

```text
Target
  ↓
Satisfaction Criteria
  ↓
Retrieval Plan
  ↓
Retrieval Run
  ↓
Evidence Candidates
  ↓
Evidence Bindings
  ↓
Sufficiency Evaluation
  ↓
Understanding Report
  ↓
Retrieval Understanding Seed
  ↓
Answer Readiness Packet
```

This stack is the current bridge from evidence retrieval to safe answer construction.

It does not generate final answers yet.

---

## ERIE-005 — Target-Directed Retrieval Planning

Status: complete.

ERIE-005 added deterministic retrieval planning from target criteria.

Core behavior:

- derives retrieval needs from unsatisfied criteria;
- produces retrieval steps with stable identities;
- maps criterion kinds to retrieval modes;
- preserves priority for blocking and required criteria;
- handles optional criteria and alternative groups conservatively;
- avoids retrieval when no criteria require work.

Key distinction:

> **RAG retrieves related text. ERIE retrieves evidence required to resolve a target.**

---

## ERIE-006 — Retrieval Execution & Evidence Binding

Status: complete.

ERIE-006 added execution and binding for retrieval plans.

Core behavior:

- executes retrieval steps through adapter boundaries;
- records retrieval runs;
- records step results;
- preserves empty and failed steps;
- creates evidence candidates;
- binds candidates back to the criteria that caused retrieval.

The important trace is:

```text
candidate → step → plan → target → criterion → need
```

---

## ERIE-007 — Evidence Sufficiency Evaluation

Status: complete.

ERIE-007 added criterion-level evidence sufficiency evaluation.

Sufficiency states include:

- sufficient
- insufficient
- contradictory
- stale
- ambiguous
- missing discriminator

This prevents retrieved evidence from being treated as useful merely because it was retrieved.

---

## ERIE-008 — Retrieval Understanding Report

Status: complete.

ERIE-008 added deterministic understanding reports that assemble:

- target;
- retrieval plan;
- retrieval run;
- evidence bindings;
- sufficiency report;
- next action.

The report explains what ERIE was trying to determine, what evidence it needed, what it found, what remains unresolved, and what should happen next.

The understanding report is investigation state, not a final answer.

---

## ERIE-009 — Piggyback Seed Integration for Retrieval Understanding

Status: complete.

ERIE-009 projected retrieval understanding into compact deterministic seed material.

Implemented concepts include:

- `SeedTrace`
- `RetrievalCriterionSeed`
- `RetrievalEvidenceSeed`
- `RetrievalUnderstandingSeed`
- `build_retrieval_understanding_seed()`
- `retrieval_seed_to_record()`
- `retrieval_seed_from_record()`

The seed carries traceable investigation state without raw candidate content.

---

## ERIE-010 — Evidence-Grounded Answer Readiness Packet

Status: complete.

ERIE-010 added the gate object between retrieval understanding and future answer construction.

Implemented concepts include:

- `AnswerReadinessState`
- `AnswerIngredient`
- `AnswerBlocker`
- `AnswerReadinessPacket`
- `build_answer_readiness_packet()`
- `answer_readiness_packet_to_record()`
- `answer_readiness_packet_from_record()`

Readiness states include:

- `READY`
- `NOT_READY`
- `BLOCKED_CONTRADICTION`
- `BLOCKED_STALE`
- `BLOCKED_AMBIGUOUS`
- `BLOCKED_MISSING_DISCRIMINATOR`
- `BLOCKED_INSUFFICIENT_EVIDENCE`
- `NO_ACTION`

Dominance priority:

```text
contradiction
  ↓
stale
  ↓
ambiguity
  ↓
missing discriminator
  ↓
insufficient evidence
  ↓
ready
  ↓
no action
  ↓
not ready
```

This is the conservative policy boundary before any final answer drafting.

---

## Next Milestone

### ERIE-011 — Supported Answer Draft Construction

Status: planned.

ERIE-011 should construct a constrained answer draft from an `AnswerReadinessPacket`.

It should only create supported fragments when the packet is ready.

If the packet is blocked or not ready, it should create a structured cannot-answer draft from blockers instead of attempting an answer.

ERIE-011 should not produce polished final user-facing prose and should not invoke a language model.

---

## Following Milestone

### ERIE-012 — Final Answer Rendering Boundary

Status: planned.

ERIE-012 should render a final user-facing answer only from a supported answer draft.

It should:

- refuse or defer when the draft is not ready;
- render only supported fragments;
- carry citations or trace ids;
- expose unresolved blockers when present;
- never reach back into raw retrieval artifacts to invent support.

---

## TEMPUS — Temporal Mechanics

TEMPUS is the deterministic time-mechanics subsystem beneath CHRONOS.

TEMPUS makes time computable.

Its responsibility includes:

- timestamp normalization
- ordering
- before / after relationships
- intervals
- elapsed time
- gaps
- overlap
- duration
- sequence boundaries
- temporal uncertainty

TEMPUS does not decide what a time pattern means.

Example:

```text
Project Alpha mentioned
        ↓
93 days, 21 hours, 17 minutes
        ↓
Project Alpha mentioned again
```

The gap is a measurable fact. Whether that gap means delay, abandonment, pause, or something else belongs outside TEMPUS.

---

## CHRONOS — Chronological Understanding

CHRONOS consumes TEMPUS and builds chronological understanding.

CHRONOS is not ERIE's broad persistent knowledge memory.

Its role is narrower: organize what appeared, changed, repeated, disappeared, and returned across time.

Relevant primitives may include:

- people
- projects
- places
- systems
- objects
- events
- actions
- mentions
- changes
- recurrence
- frequency
- duration
- gaps between appearances

Chronological views stack:

```text
moment
  ↓
day
  ↓
week
  ↓
month
  ↓
calendar quarter
  ↓
year
```

Each level may summarize the level below it without destroying the underlying record.

Fiscal calendars are organization-owned configuration. CHRONOS never invents an organization's fiscal year or fiscal-quarter boundaries.

---

## Chain of Custody Across Transformations

ERIE's provenance model must cover the entire path information travels through the system.

The current target-directed retrieval stack extends the conceptual chain:

```text
source
  ↓
evidence object
  ↓
retrieval candidate
  ↓
criterion binding
  ↓
sufficiency judgment
  ↓
understanding report
  ↓
retrieval seed
  ↓
answer-readiness packet
  ↓
future supported draft / rendered answer
```

Every meaningful transformation should have identity and parentage.

The path must be traversable backward so a bad output can be traced to where the information entered and how it changed.

This is more than citation support.

It is chain of custody for information.

---

## Progressive Learning From Use

ERIE should not rediscover the same structure from scratch every time.

The first investigation of a subject may require a broad search across the available data.

That investigation leaves behind identified investigation state: plans, runs, candidates, bindings, reports, seeds, and readiness packets.

Future investigations can begin from known state, check what changed, and descend into raw material only where needed.

```text
first use
question → target → broad retrieval → understanding seed

later use
question → known seed/state → change check → targeted retrieval
```

Use creates structure.

Structure makes future use better.

This is progressive learning about the data without treating earlier interpretation as unquestionable truth.

---

## Interpretation Boundary

ERIE does not decide what the evidence cannot establish.

- Contradictions remain visible.
- Missing information remains missing.
- Ambiguity remains ambiguity.
- Stale evidence remains stale.
- Missing discriminators remain missing.
- Model interpretation does not become evidence merely because a model produced it.
- Organization-specific policy is supplied by the organization.

This boundary is structural, not a prompt convention.

---

## Current Consumer

### SHERLOCK

SHERLOCK is the flagship ERIE-native investigation application.

SHERLOCK consumes ERIE through its public interfaces.

SHERLOCK may expose:

- evidence
- chronological views
- provenance paths
- contradictions
- ambiguity
- missing evidence
- stale evidence
- unresolved criteria
- answer-readiness state
- conflict / ambiguity reports

When SHERLOCK identifies a genuine platform gap, ERIE may evolve to provide the missing reusable capability.

---

## WATSON Boundary

WATSON remains separate from ERIE.

WATSON has its own repository, engine, interfaces, runtime, and outputs.

Its primary role is to build a deep understanding of a data pool and produce a conclusionary opinion report about major events and reasonable extrapolations.

WATSON is optional.

WATSON output is opinion, not evidence, and does not automatically enter ERIE's evidentiary reconstruction.

---

## Development Philosophy

ERIE remains application-driven.

Future development is driven by real application requirements rather than speculative framework expansion.

The platform should grow only where demonstrated requirements justify it.

No God files.

---

## Long-Term Direction

ERIE remains committed to:

- Deterministic by structure.
- Probabilistic by judgment.
- Evidence-first reasoning.
- Generation last.
- Explainable investigations.
- Immutable history where auditability matters.
- Stable public interfaces.
- Full provenance across meaningful transformations.
- Progressive learning from use.
- Separation between evidence and interpretation.

Future releases will prioritize platform stability, compatibility, and correctness over feature volume.

---

## Versioning Policy

### Patch Releases (v1.0.x)

- Bug fixes
- Contract repairs
- Performance improvements
- Additional reference implementations
- Documentation improvements

No breaking API changes.

---

### Minor Releases (v1.x)

- New platform capabilities proven necessary by real applications
- New adapters
- Additional integrations

Backward compatibility maintained where possible.

---

### Major Releases (v2.x)

Reserved for changes affecting:

- semantic architecture
- public contracts
- deterministic model guarantees
- platform foundations

---

## Philosophy

> **ERIE's architecture is driven by evidence — including evidence about what the architecture itself needs.**
