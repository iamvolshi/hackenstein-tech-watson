# ELLE — External Learning Loop Engine

ERIE externalizes knowing. ELLE externalizes learning.

ELLE records developmental experience (events, observations, assessments),
holds unresolved hypotheses as Gossip, measures deterministic maturity signals,
and lets a bounded cognitive provider resolve Gossip into durable Rules —
or authoritative instructions enact Rules directly. Bills are propositions for
external LAW consideration; ELLE never enacts LAW itself.

## Install

```bash
pip install -e .[dev]
```

Requires Python ≥ 3.11.

## Quickstart

```python
from elle.domain.event import Event
from elle.domain.scope import RuleScope
from elle.learning.slow_path import SlowPathCoordinator

scope = RuleScope.project("my-project")
coordinator = SlowPathCoordinator()

event = Event.create("task_completed", payload={"task_id": "T1"})
result = coordinator.run_progression_turn(
    event=event,
    scope=scope,
    thesis="Completed tasks should checkpoint",
)
print(result.gossip.state)          # GRAY — unresolved by default
print(result.signal_profile)        # deterministic measurements, no judgment
```

Force cognitive judgment this turn (manual scheduling):

```python
result = coordinator.run_progression_turn(
    event=event,
    scope=scope,
    thesis="Completed tasks should checkpoint",
    trigger_cognitive_judgment=True,   # requires a CognitiveProvider wired
)
```

Or opt into automatic scheduling with a pluggable policy:

```python
from elle.learning.maturity_policy import MaturityPolicy

class AlwaysSchedule:
    def should_schedule_judgment(self, profile) -> bool:
        return True

coordinator = SlowPathCoordinator(maturity_policy=AlwaysSchedule())
result = coordinator.run_progression_turn(
    event=event, scope=scope, thesis="...", schedule_judgment=True,
)
```

Apply stored rules to an operational scope (deterministic, provider-free):

```python
from elle.application.rule_application import RuleApplicationService

service = RuleApplicationService(store)
rules = service.applicable_rules(RuleScope.project("my-project"))
```

Persist durably with the JSONL store (kill-and-reopen safe):

```python
from elle.persistence.jsonl_store import JsonlDevelopmentalHistoryStore

store = JsonlDevelopmentalHistoryStore("/var/lib/elle/history.jsonl")
```

Or run the runnable example: `python examples/slow_turn.py`.

## Architecture

- `elle.domain` — immutable entities: Event, Observation, Parcel, Assessment,
  Gossip, Rule, Bill, Procedure, Concern, Scope, Ancestry.
- `elle.learning` — fast path (authoritative enactment) and slow path
  (Event → Parcel → gated Procedures → Gossip → signals → optional judgment).
- `elle.maturity` — deterministic signal measurement only. No weights,
  thresholds, or scoring formulas live here; scheduling policy is injected.
- `elle.interfaces` — boundary protocols: CognitiveProvider, ERIE epistemic
  grounding, SHARON hold surface.
- `elle.persistence` — append-only `DevelopmentalHistoryStore` boundary;
  `InMemoryDevelopmentalHistoryStore` reference plus `JsonlDevelopmentalHistoryStore`.
- `elle.application` — deterministic consumers of stored knowledge
  (rule application). No cognition, no I/O beyond the injected store.
- `elle.legislative` — external acceptance port for Bill outcomes.
  ELLE submits and records; only the external authority decides.

Key laws: append-only history; Bills are never LAW (`Bill.is_law` is always
`False`); Project rules never contaminate Persona operations; pressure
schedules cognition, cognition makes the judgment.

## Verify

```bash
ruff check src tests
mypy src/elle
pytest --cov=elle --cov-fail-under=80
```

## Provenance note

This repo descends from execution `EXEC-1EBE38F3E473`. Its delivery manifest
and adversarial receipt are preserved in `Receipts/EXEC-1EBE38F3E473.md`;
the one substantiated defect from that execution (top-level import failure,
ERROR-001) is closed — `import elle` succeeds and is pinned by the suite.
