# SHERLOCK — Progressive Investigation Lifecycle

## Overview

SHERLOCK investigations transition from a single-execution pipeline to a
progressive, self-extending investigation that matures over time.

The lifecycle supports:

- Multi-phase progressive deepening
- Follow-up question generation from findings
- Specialist-to-specialist task publication
- Report revision history
- Investigation graph traceability
- Deterministic completion detection
- Cycle protection

---

## Lifecycle Phases

```
Queued
  │  Evidence imported, investigation created, awaiting dispatch
  ▼
Running
  │  Mycroft dispatches assignments, specialists begin work
  ▼
Synthesizing
  │  All current-phase assignments complete, synthesis begins
  ▼
Generating New Questions
  │  Synthesis findings are evaluated for new investigative questions
  │  If new questions found → Investigating
  │  If no new questions → Completed
  ▼
Investigating
  │  New questions dispatched to appropriate specialists
  │  Specialists publish new findings
  ▼
Refining
  │  Report is updated with new findings
  │  Synthesis assesses whether additional depth is warranted
  │  If yes → Generating New Questions (recursive deepening)
  │  If no → Completed
  ▼
Completed
    No unresolved questions remain
    No specialist has pending work
    No new findings generate additional tasks
    Report is finalized
```

---

## Phase State Machine

```
QUEUED → RUNNING → SYNTHESIZING → GENERATING_QUESTIONS
                                       │
                                       ├── (new questions found) → INVESTIGATING → REFINING → SYNTHESIZING
                                       │
                                       └── (no new questions) → COMPLETED
```

### Phase Definitions

| Phase | Meaning | Entry Condition | Exit Condition |
|-------|---------|-----------------|----------------|
| `QUEUED` | Investigation created, awaiting resources | Investigation doc created | Dispatch begins |
| `RUNNING` | Specialists actively processing | Dispatch started | All current assignments terminal |
| `SYNTHESIZING` | Aggregating findings into report | All assignments complete | Synthesis written |
| `GENERATING_QUESTIONS` | Evaluating findings for follow-ups | Synthesis complete | Questions evaluated |
| `INVESTIGATING` | New questions being worked | New questions generated | New assignments terminal |
| `REFINING` | Report updated with new findings | New assignments complete | Report revision written |
| `COMPLETED` | No further work possible | Completion criteria met | N/A (terminal) |

---

## Investigation Graph

Every investigation maintains a directed graph:

```
Evidence
  │
  ▼
Question
  │
  ▼
Specialist
  │
  ▼
Finding
  │
  ▼
Question (follow-up)
  │
  ▼
Specialist
  │
  ▼
Finding
  │
  ▼
Report
```

### Graph Node Types

| Node | Description | Incoming Edges | Outgoing Edges |
|------|-------------|----------------|----------------|
| `evidence` | Source evidence doc | (import) | question |
| `question` | Investigative question | evidence, finding | specialist |
| `specialist_assignment` | Specialist work unit | question | finding |
| `finding` | Specialist output | specialist_assignment | question, report |
| `report` | Synthesis document | finding | (completion) |

### Graph Storage

Graph nodes are stored in `investigations/{id}/graph/nodes/{nodeId}`.
Graph edges are stored in `investigations/{id}/graph/edges/{edgeId}`.

---

## Completion Criteria

An investigation is complete when ALL of the following are true:

1. **No unresolved questions** — every generated question has been assigned
   to a specialist and the specialist has completed work
2. **No specialist has pending work** — all assignments are in terminal
   state (complete, failed, escalated, cancelled)
3. **No new findings generate additional tasks** — every finding has been
   evaluated for follow-up question potential, and no new valid questions
   were generated
4. **Report is finalized** — the latest revision has been written and no
   refinement pass is pending

---

## Cycle Protection

| Protection | Limit | Behavior |
|------------|-------|----------|
| Maximum investigation depth | 5 phases deep | Investigation completes at max depth |
| Duplicate question detection | Exact match on question text | Duplicate is skipped, not re-queued |
| Duplicate finding detection | Content hash match | Duplicate is recorded but does not generate new work |
| Specialist retry limit | 3 attempts per assignment | Assignment is escalated on exhaustion |
| Cycle detection | Graph cycle detection algorithm | On cycle detect: record event, mark question unresolved, continue |

---

## Data Flow

```
Import
  │
  ▼
Initial Investigation
  │  Mycroft dispatches Lestrade + Wiggins + Watson
  │  Synthesizes initial report (Revision 1)
  ▼
Background Investigation
  │  Question generator evaluates findings
  │  Generates follow-up questions (timeline, identity, communication, etc.)
  ▼
New Findings
  │  Specialists answer follow-up questions
  │  New findings published
  ▼
Updated Report
  │  Report updated (Revision 2)
  ▼
Additional Questions
  │  Question generator evaluates new findings
  │  Generates deeper questions if warranted
  ▼
Refined Conclusions
  │  Specialists answer deeper questions
  │  Report updated (Revision 3)
  ▼
Final Report
    Completion detected
    User notified
```

---

## Notification Rules

- Users are notified **only** when the investigation reaches COMPLETED state
- Intermediate report revisions remain visible within SHERLOCK but do **not**
  trigger completion notifications
- The completion notification includes the investigation ID, final report
  revision number, and confidence level

---

## Edge Cases

### No Findings Generated

If no specialist produces findings, the investigation completes immediately
after the initial synthesis phase. The report reflects that no meaningful
findings could be derived from the evidence.

### All Specialists Fail

If all specialists fail, the investigation is marked `failed` and the user
is notified. No follow-up questions are generated.

### Infinite Loop Prevention

The cycle detector maintains a visited set of (question_hash, depth). If the
same question would be generated at the same or greater depth, it is rejected.
Maximum depth is configurable via `investigation.maxDepth` (default: 5).

---

*This document defines the progressive investigation lifecycle for SHERLOCK.*
*It should be read alongside ../architecture/ARCHITECTURE.md and ../investigation/INVESTIGATION_WORKSPACE.md.*
