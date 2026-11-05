# AGENTS.md — The ERIE Constitution

## Authority of This Document

This document is the constitutional foundation of ERIE. Every engineering session — including any AI coding agent — must read this file in full before writing, modifying, or removing any repository content.

The decisions recorded here are standing project constraints. They are not suggestions. They are not negotiable within a session. They can only be changed by the repository owner, explicitly.

## What ERIE Is

ERIE is the Epistemic Retrieval & Intelligence Engine. ERIE is infrastructure: an engine that other applications consume. Applications define domains; ERIE provides evidence-grounded retrieval, reasoning, investigation state, and answer-readiness boundaries.

ERIE is designed to be reusable by:

- applications
- enterprises
- MCP clients
- other AI systems
- future commercial licensees

Every architectural decision is made with these consumers in mind.

## What ERIE Is Not

ERIE is not Sherlock. Sherlock is one application that consumes ERIE.

ERIE is not:

- a chatbot
- a domain-specific investigation application
- a legal product
- a medical product
- a finance product
- a UI
- a web application
- a vendor-specific integration
- a final prose generator that bypasses evidence

Those things belong outside the engine. Nothing application-specific or domain-specific may enter the engine.

## Relationship to Sherlock

Sherlock is not the product. Sherlock consumes ERIE. When a decision would favor one over the other, the decision favors ERIE. When a need is Sherlock-specific, it belongs in Sherlock, not ERIE.

## Relationship to TEMPUS and CHRONOS

TEMPUS and CHRONOS are separate responsibility boundaries in the ERIE architecture.

TEMPUS owns deterministic temporal mechanics. It makes time computable: timestamp normalization, ordering, before/after, intervals, elapsed time, gaps, overlap, duration, sequence boundaries, and temporal uncertainty.

TEMPUS does not decide what a time pattern means.

CHRONOS consumes TEMPUS and owns chronological understanding. It organizes what appeared, changed, repeated, disappeared, and returned across time.

CHRONOS is not a broad catch-all memory layer. It records temporal structure and chronological patterns. It does not decide why something happened.

Standing CHRONOS decisions:

- **Progressive learning.** CHRONOS never attempts complete understanding during ingestion. Learning proceeds in stages, and only when required.
- **Demand-driven maturation.** User investigations become learning opportunities. Knowledge expands for requested subjects only; expansion is deterministic and explainable, never speculative.
- **Summary-first investigation.** Every layer may produce summaries. Summaries are investigation surfaces; resolution descends from the highest level of understanding only when necessary.
- **Knowledge evolution.** Knowledge grows through synchronization, investigation, usage, and deterministic expansion. Understanding deepens over time.
- **Persistence.** CHRONOS tracks checksums, versions, synchronization state, and changes. It never rebuilds the world unnecessarily.

TEMPUS and CHRONOS are subsystems of the engine. They remain domain-agnostic; application logic never enters them.

## Relationship to Target-Directed Retrieval

Target-directed retrieval is an ERIE engine capability.

The current retrieval and answer-readiness stack is:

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

Standing retrieval decisions:

- Retrieval begins from target criteria, not generic similarity.
- Retrieval plans explain what evidence is needed and why.
- Retrieval execution records what was attempted, what succeeded, what returned empty, and what failed.
- Evidence candidates must bind back to criteria before they can matter.
- Binding is not sufficiency.
- Sufficiency evaluation determines whether bound evidence is sufficient, insufficient, contradictory, stale, ambiguous, or missing a discriminator.
- Understanding reports assemble investigation state but do not answer.
- Retrieval understanding seeds carry compact traceable state without raw candidate content.
- Answer-readiness packets gate future answer construction.
- Generation remains last.

## Architectural Constitution

The following are standing engineering decisions. They are not suggestions.

### ERIE is an Engine

Applications consume ERIE. ERIE never becomes application-specific.

### No God Files

Absolutely no massive implementation files. Large files are maintenance failures. Split aggressively. The repository owner explicitly prefers many small files over one enormous file. As a working rule: if a file grows difficult to read in a single screen, split it into modules with a single responsibility.

### Single Responsibility

Every module, class, file, and function has exactly one primary responsibility. If a unit needs "and" more than once to be described, split it.

### Interface First

Interfaces precede implementations. Everything important begins with contracts. Never implement behavior before defining the contract it satisfies.

### Adapter First

Every external dependency belongs behind an adapter. Including:

- LLMs
- embedding providers
- vector stores
- graph databases
- SQL databases
- storage
- authentication
- transport
- configuration
- MCP implementations

Nothing external leaks into engine logic. Engine code depends only on contracts.

### No Vendor Lock-In

The engine must never know vendors by name. Only adapters know vendors. A vendor name appearing in engine code is a design defect and must be removed.

### MCP Native

MCP is not optional. It is a first-class architectural concern. Never bolt it on later.

### Domain Agnostic

The engine never assumes investigations, healthcare, finance, legal, or cybersecurity. Applications define domains. ERIE remains generic.

### Evidence First

Evidence precedes reasoning. Reasoning precedes generation. Generation never invents evidence. No output is produced that is not grounded in the evidence set.

### Target Before Retrieval

When a target exists, retrieval must be driven by the target's criteria. A retrieved item is not meaningful merely because it is similar. It becomes meaningful when it is bound to the criterion that caused the retrieval and then evaluated for sufficiency.

### Sufficiency Before Understanding

Bound evidence must be evaluated before it becomes investigation understanding. Contradictions, stale evidence, ambiguity, missing discriminators, and insufficient support remain visible.

### Readiness Before Drafting

Answer construction must not begin until answer readiness is established. If the answer-readiness packet is blocked or not ready, downstream layers must preserve the blocker rather than generate unsupported prose.

### Provenance

Every conclusion remains explainable. Evidence remains traceable. Every derived artifact can be walked back to the evidence and sources that produced it.

### Replaceability

Every subsystem is replaceable. Changing vendors must not require architecture changes. Swapping a vector store, model provider, or storage backend is a configuration change, not a code change.

### Explicit Dependencies

Avoid hidden state. Avoid globals. Configuration is explicit and validated. A module never reaches out for something it was not given.

### No Circular Dependencies

The dependency graph stays clean and acyclic. Dependencies point inward toward contracts. Import cycles are build-breaking defects.

### Composition Over Monoliths

Compose systems from small modules. Never build giant manager classes. Orchestration is composition, not a god object.

## Coding Philosophy

Optimize for:

- clarity
- modularity
- replaceability
- simplicity
- explainability
- correctness

Performance is important. Architecture comes first. When performance and architecture conflict, prefer architecture and make the performance case explicitly to the owner.

## Repository Standards

- Keep the repository root clean.
- Do not dump documents into the repository root.
- Use standard layouts whenever possible.
- Do not invent custom repository conventions without necessity.
- The repository stays intentionally small. Create files only when genuinely needed. No placeholder files. No fake completeness.

Intended layout:

```text
.github/          # CI/CD, issue templates, workflows — added when needed
src/erie/         # engine source
tests/            # all tests
scripts/          # build, release, and utility scripts — added when needed
tools/            # internal developer tooling — added when needed
README.md
AGENTS.md
VISION.md
ARCHITECTURE.md
ARCHITECTURE-LOCK.md
ROADMAP.md
LICENSE
.gitignore
pyproject.toml
```

Folders such as `docs/`, `examples/`, `assets/`, `benchmarks`, and `experiments` are not created up front. They are added only when implementation genuinely requires them.

## Anti-Patterns — Never

Never:

- create God files
- hard-code providers
- hard-code databases
- hard-code model SDKs
- hard-code embedding providers
- mix application logic into the engine
- create circular imports
- duplicate logic
- hide dependencies
- create giant utility modules
- introduce vendor names into engine code
- introduce domain assumptions into engine code
- add third-party code without license clearance; the repository is closed-source proprietary and all dependencies must be license-compatible
- write documentation that describes aspirations rather than reality
- treat retrieved text as sufficient without criterion binding and sufficiency evaluation
- let final answer construction bypass answer readiness

## Development Workflow

Preferred order:

1. Architecture
2. Interfaces
3. Adapters
4. Engine implementation
5. Tests
6. Documentation updates

Do not optimize for speed. Optimize for architecture. The repository owner is willing to spend more time now to avoid years of architectural debt later.

## Testing Philosophy

- Every public interface will eventually have tests.
- Prefer testing interfaces over implementation details.
- Tests are part of a contract's definition. A contract without tests is unfinished.
- Focused tests are preferred for isolated changes.
- Broader verification is required when public contracts, shared target models, seed/readiness contracts, lifecycle behavior, or architecture boundaries change.

## Documentation Philosophy

- Documentation describes reality, not aspirations.
- Do not create dozens of empty markdown files.
- Expand documentation only when implementation creates knowledge worth documenting.
- Do not document something that does not exist.
- Keep docs synchronized with implemented architecture and reported verification state.

## Working Agreements for Agents

- Begin every session by reading this file.
- Before changing a public contract, change or add its tests.
- When introducing an external dependency, add a contract and an adapter first.
- Never import a vendor SDK into engine code; that belongs in an adapter.
- Split files early. When adding to a file that is already large, create a new module instead.
- Keep changes small and reviewable.
- When a change touches the constitution, flag it explicitly for the owner.
- When in doubt about an architectural decision, ask the owner before implementing.

## Reference

- VISION.md — the long-term direction for ERIE.
- ARCHITECTURE.md — the engine baseline and current retrieval/readiness extension.
- ARCHITECTURE-LOCK.md — the current architecture lock.
- ROADMAP.md — implemented milestones and next planned work.
