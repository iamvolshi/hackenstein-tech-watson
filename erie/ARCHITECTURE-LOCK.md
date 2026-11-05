# ERIE Architecture Lock

This document records the current architecture direction for ERIE. It is authoritative unless explicitly changed.

## Core rule

> **Observe first. Preserve the path. Separate evidence from interpretation. Never decide for the user what the evidence does not establish.**

ERIE is designed so information can be traced through the system instead of disappearing into a model prompt.

Every meaningful transformation of information should have identity and parentage.

A source is not the same thing as evidence. Evidence is not the same thing as a retrieval candidate. A retrieval candidate is not the same thing as a criterion binding. A binding is not the same thing as sufficiency. Sufficiency is not the same thing as understanding. Understanding is not the same thing as answer readiness. Answer readiness is not the same thing as a final answer.

Those boundaries must remain visible.

---

## Architecture

```text
TEMPUS
  ↓
CHRONOS
  ↓
ERIE
  ↓
SHERLOCK

WATSON is separate and optional.
```

### TEMPUS — temporal mechanics

TEMPUS makes time computable.

TEMPUS owns deterministic time primitives such as:

- timestamp normalization
- ordering
- before / after relationships
- intervals
- elapsed time
- gaps
- overlap
- duration
- sequence boundaries
- temporal uncertainty when a source does not provide exact time

TEMPUS does not decide what a time pattern means.

Example:

```text
Project Alpha mentioned
        ↓
93 days, 21 hours, 17 minutes
        ↓
Project Alpha mentioned again
```

TEMPUS establishes the measurable gap. It does not label the project abandoned, delayed, paused, or revived.

---

### CHRONOS — chronological understanding

CHRONOS makes chronology understandable.

CHRONOS consumes TEMPUS and organizes the things that happened across time.

It may collect basic primitives found in a period, including:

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

CHRONOS organizes those observations into stacked time views:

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

A fiscal calendar is not inferred. If an organization supplies its fiscal-calendar definition, CHRONOS may add that as another valid view over the same underlying timeline.

CHRONOS records temporal structure. It does not decide why something happened.

---

### ERIE — evidence, retrieval, understanding, and chain of custody

ERIE is the Epistemic Retrieval & Intelligence Engine.

ERIE is responsible for making information traceable and usable without losing where it came from, why it was retrieved, how it was bound, what it supports, what it contradicts, and whether it is enough to answer.

ERIE owns concepts such as:

- evidence identity
- provenance
- chain of custody
- targets
- satisfaction criteria
- retrieval plans
- retrieval runs
- evidence candidates
- evidence bindings
- sufficiency evaluation
- understanding reports
- retrieval understanding seeds
- answer-readiness packets
- claims
- contradictions
- relationships
- uncertainty
- knowledge state

The important distinction is:

> **RAG can show what it found. ERIE is designed to show the path from what it found to what the system later used or refused to use.**

A simplified chain may look like:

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

The chain must remain traversable in both directions.

If an output is wrong, the system should be able to walk backward through the chain and show where the information entered, how it was grouped, why it was treated as evidence, what it was used to support, and what transformed it.

---

## Target-directed retrieval is first-class

When ERIE retrieves information, it must be able to explain why the retrieval happened.

The current target-directed retrieval stack is:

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

A retrieval plan exists because a target has unsatisfied criteria.

A retrieval run exists because a plan executed.

An evidence candidate exists because a retrieval step returned it.

An evidence binding exists because a candidate may matter to a criterion.

A sufficiency report exists because bound evidence must be judged before use.

An understanding report exists because the system must preserve the state of the investigation.

A retrieval seed exists because understanding must be portable without copying raw content.

An answer-readiness packet exists because answering must be gated.

---

## Retrieval plans

A retrieval plan records what ERIE needs before a target can move forward.

It should preserve at minimum:

- its own identity;
- the target that caused planning;
- the criteria that caused retrieval needs;
- retrieval needs;
- retrieval steps;
- expected evidence kinds;
- retrieval modes;
- priority;
- reason.

Planning does not execute retrieval.

Planning does not satisfy criteria.

---

## Retrieval runs and evidence candidates

A retrieval run records execution of a retrieval plan through adapter boundaries.

It should preserve at minimum:

- run identity;
- target identity;
- plan identity;
- step results;
- candidates;
- empty steps;
- failed steps.

Evidence candidates preserve traceable retrieval output.

Candidates are not sufficient merely because they were retrieved.

---

## Evidence bindings

Evidence binding connects candidates back to the criteria that caused retrieval.

The important trace is:

```text
candidate → step → plan → target → criterion → need
```

A candidate cannot support an unrelated criterion without a binding.

Binding is not sufficiency.

---

## Sufficiency evaluation

Sufficiency evaluation determines whether bound evidence is enough for a criterion.

Criterion-level states include:

- sufficient
- insufficient
- contradictory
- stale
- ambiguous
- missing discriminator

Contradictions remain visible.

Stale evidence remains stale.

Ambiguity remains ambiguity.

Missing discriminators remain missing.

Sufficiency does not generate an answer.

---

## Understanding reports

A retrieval understanding report assembles the investigation state into an inspectable report.

It explains:

- what ERIE was trying to determine;
- what evidence was needed;
- what evidence was found;
- which criteria were satisfied;
- which criteria remain unresolved;
- which evidence contradicted;
- which evidence was stale;
- what was ambiguous;
- what discriminator was missing;
- what next action is indicated.

Understanding is not final answer generation.

---

## Retrieval understanding seeds

A retrieval understanding seed projects an understanding report into compact portable seed material.

The seed carries investigation state forward without raw candidate content.

It should preserve:

- target objective;
- target id;
- understanding report id;
- plan id;
- run id;
- sufficiency report id;
- next action;
- satisfied criteria;
- unresolved criteria;
- contradictions;
- stale evidence;
- ambiguities;
- missing discriminators;
- evidence candidate summaries;
- trace references.

The seed is not a final answer.

The seed is not Chronos truth.

The seed is not a hidden chunk cache.

---

## Answer-readiness packets

An answer-readiness packet is the boundary between investigation state and future answer construction.

It should determine whether an answer layer may proceed.

Readiness states include:

- `READY`
- `NOT_READY`
- `BLOCKED_CONTRADICTION`
- `BLOCKED_STALE`
- `BLOCKED_AMBIGUOUS`
- `BLOCKED_MISSING_DISCRIMINATOR`
- `BLOCKED_INSUFFICIENT_EVIDENCE`
- `NO_ACTION`

The packet may carry supported answer ingredients and structured blockers.

The packet does not generate final prose.

Answer generation must not bypass this boundary.

---

## Progressive learning from use

ERIE should not rebuild the same understanding from scratch every time.

The first investigation of Project Alpha may require a broad search across the data pool.

That work leaves behind identified investigation state.

The next investigation can begin from that known structure, check what changed, and search deeper only where needed.

```text
first use
question → target → broad retrieval → understanding seed

later use
question → known seed/state → check changes → targeted retrieval
```

Use creates structure.

Structure makes future use better.

This is progressive learning about the data without turning prior interpretation into unquestionable truth.

---

## Immutability and history

A later retrieval must not silently overwrite an earlier state.

If the known state of Project Alpha changes, ERIE creates a new identified state and preserves the earlier one.

```text
PA retrieval state 001
        ↓
PA retrieval state 002
        ↓
PA retrieval state 003
```

Each state can show what it inherited, what changed, and which evidence caused the change.

This creates an evidentiary ledger for a subject while preserving the individual provenance of every underlying item.

---

## Interpretation is not evidence

ERIE must not turn interpretation into evidence merely because a model produced it.

Contradictions remain visible.

Missing information remains missing.

Ambiguity remains ambiguity until evidence resolves it or a user-authorized rule explicitly governs it.

Stale evidence remains stale until refreshed.

A missing discriminator remains missing until supplied or discovered.

The software does not invent organizational policy, fiscal calendars, business meaning, or missing facts.

---

## Generation-last boundary

ERIE is allowed to prepare answer-readiness state.

ERIE is allowed to prepare supported answer drafts in future milestones.

Final user-facing rendering must remain downstream of evidence, sufficiency, understanding, seed, and readiness boundaries.

A future answer renderer must not reach backward into raw retrieval artifacts to invent support.

---

## SHERLOCK

SHERLOCK is an application that uses ERIE.

SHERLOCK can expose:

- retrieved evidence
- chronological views
- provenance paths
- contradictions
- ambiguity
- stale evidence
- missing evidence
- unresolved areas
- answer-readiness state
- conflict / ambiguity reports

SHERLOCK is not the source of truth for ERIE architecture.

ERIE remains reusable and application-independent.

---

## WATSON

WATSON remains a separate engine with its own repository, interfaces, runtime, and outputs.

WATSON is optional.

Its primary role is to build a deep understanding of a data pool and produce a conclusionary opinion report about major events and reasonable extrapolations.

WATSON output is opinion, not evidence.

WATSON conclusions do not automatically enter ERIE's evidentiary reconstruction or become ERIE truth.

---

## Implementation order

The current implemented order through ERIE-010 is:

1. Target-directed retrieval planning.
2. Retrieval execution and evidence binding.
3. Evidence sufficiency evaluation.
4. Retrieval understanding reports.
5. Retrieval understanding seed projection.
6. Evidence-grounded answer-readiness packets.

The next planned order is:

1. Supported answer draft construction.
2. Final answer rendering boundary.
3. Public interface exposure where needed.
4. SHERLOCK consumption and display where needed.

The architecture must remain modular. No God files.
