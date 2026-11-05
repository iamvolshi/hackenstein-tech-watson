# ERIE Engine v1.0

```text
ERIE Engine v1.0

Status: Locked baseline

Architecture: Platform baseline frozen
```

Lock milestone:

```text
550888c
```

This document records the v1.0 semantic-engine baseline and the current post-platform retrieval/readiness extension.

The baseline remains valid as a platform foundation. The current construction phase adds first-class target-directed retrieval, evidence binding, sufficiency evaluation, understanding reports, retrieval seeds, and answer-readiness packets under the target/retrieval boundary.

---

# Canonical Domain Inventory

## Phase I — Core (12)

```text
Knowledge
Evidence
Claims
Relationships
Entities
Canon
Investigation
Reasoning
Policy
Assessment
Planning
Execution
```

---

## Phase II — Semantic Composition (10)

```text
Workflow
Strategy
Decision
Explanation
Memory
Coordination
Session
Context
Objective
Capability
```

---

## Canonical Totals

```text
Phase I:     12

Phase II:    10

Total:       22
```

---

# Architectural Principles

The engine invariants:

- deterministic
- immutable where auditability matters
- storage agnostic
- infrastructure agnostic
- application agnostic
- runtime agnostic
- composable
- explainable
- independently testable
- evidence-first
- generation-last

---

# Engine Responsibilities

ERIE owns the reusable semantic and evidentiary substrate that applications consume.

Baseline responsibilities include:

- semantic models
- deterministic identity
- lifecycle semantics
- validation
- reasoning
- assessment
- planning
- execution
- workflow
- strategy
- decision
- explanation
- memory
- coordination
- session
- context
- objective
- capability

Current target-directed retrieval responsibilities include:

- target criteria modeling
- retrieval planning from unsatisfied criteria
- retrieval execution records
- evidence candidate identity
- evidence binding back to criteria
- sufficiency evaluation
- retrieval understanding reports
- retrieval understanding seeds
- answer-readiness packets
- blocker-aware answer gating

---

# Explicit Non-Responsibilities

ERIE does **not** own:

- applications
- Sherlock-specific behavior
- runtime orchestration
- agents
- specialists
- scheduling
- queues
- workers
- messaging infrastructure
- storage infrastructure
- databases
- embeddings infrastructure
- vector database infrastructure
- HTTP transport
- UI
- Firebase
- Firestore
- cloud infrastructure
- final user-facing prose generation
- domain-specific legal, medical, finance, investigation, or security decisions

ERIE may define retrieval-domain contracts, models, identities, and adapter boundaries.

ERIE does not own the external retrieval provider, storage provider, vector index, search engine, or application-specific retrieval policy.

---

# Target-Directed Retrieval Architecture

The implemented target-directed retrieval stack is:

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

This stack makes retrieval explainable.

A retrieval result is not enough. ERIE preserves why the retrieval happened, which criterion caused it, which candidate was found, which criterion the candidate binds to, whether that evidence is sufficient, and whether an answer may be generated.

---

# Retrieval Planning

Retrieval planning starts from target criteria.

Unsatisfied criteria produce retrieval needs and retrieval steps.

Planning is deterministic and does not execute retrieval.

The planner answers:

> What evidence does ERIE need before this target can move forward?

---

# Retrieval Execution and Binding

Retrieval execution runs planned steps through adapter boundaries.

Execution records:

- retrieval runs;
- step results;
- candidates;
- empty steps;
- failed steps.

Binding records why a candidate matters:

```text
candidate → step → plan → target → criterion → need
```

A candidate must not satisfy a criterion merely because it exists. It must be bound through the retrieval plan that caused it to be found.

---

# Evidence Sufficiency

Evidence sufficiency evaluates bound evidence against criteria.

Criterion-level sufficiency states include:

- sufficient
- insufficient
- contradictory
- stale
- ambiguous
- missing discriminator

Contradiction, staleness, ambiguity, and missing discriminators remain visible and are not silently smoothed into an answer.

---

# Understanding Reports

A retrieval understanding report assembles the investigation state into an inspectable object.

It records:

- what ERIE was trying to determine;
- what evidence was needed;
- what evidence was found;
- which criteria were satisfied;
- which criteria were unresolved;
- what contradicted;
- what was stale;
- what was ambiguous;
- what discriminator was missing;
- what next action is indicated.

The report is not a final answer.

---

# Retrieval Understanding Seeds

A retrieval understanding seed projects the understanding report into compact portable seed material.

The seed carries traceable investigation state forward without raw candidate content.

It is not a hidden answer cache.

It is a substrate object for later cognition, Scratch, answer readiness, and future application layers.

---

# Answer Readiness Packets

An answer-readiness packet is the boundary between investigation and answer construction.

It determines whether an answer layer may proceed.

Readiness states include:

- `READY`
- `NOT_READY`
- `BLOCKED_CONTRADICTION`
- `BLOCKED_STALE`
- `BLOCKED_AMBIGUOUS`
- `BLOCKED_MISSING_DISCRIMINATOR`
- `BLOCKED_INSUFFICIENT_EVIDENCE`
- `NO_ACTION`

The packet can carry answer ingredients and blockers.

It does not generate final prose.

---

# Stability Contract

The following are stable unless an explicit architecture revision changes them:

- domain responsibilities
- public semantics
- deterministic identities
- lifecycle contracts
- validation contracts
- evidence / interpretation separation
- target / criteria / retrieval / sufficiency separation
- generation-last boundary

Breaking semantic changes require an explicit architecture revision and version increment.

---

# Verification Snapshot

Original v1.0 lock snapshot:

```text
HEAD:
550888c

ruff:
PASS

mypy --strict:
PASS

pytest:
2813 passed

Repository:
clean
```

Latest reported verification after ERIE-010:

```text
ruff:
PASS across src/erie/target and tests/test_target

mypy --strict:
PASS across all 16 source files in src/erie/target

pytest:
5201 passed

tests/test_target:
240 tests
```

---

# Future Architecture

Future work belongs at the appropriate boundary:

```text
Runtime

Agents

Specialists

Delegation

Messaging

Orchestration

Governance

Applications
```

These consume ERIE.

They do not redefine ERIE.

Within ERIE, the next planned target/retrieval work is:

```text
ERIE-011  Supported Answer Draft Construction
ERIE-012  Final Answer Rendering Boundary
```

ERIE-011 should build constrained supported answer drafts from answer-readiness packets.

ERIE-012 should render final user-facing answers only from supported answer drafts.

Neither milestone should allow unsupported generation to bypass the evidence chain.
