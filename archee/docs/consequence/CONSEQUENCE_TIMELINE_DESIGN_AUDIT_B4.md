# CONSEQUENCE TIMELINE DESIGN AUDIT — B4

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define the consequence timeline surface before adding code.

Audit only.

No code changes.
No tests.
No runtime wiring.

## Current Foundation

Current consequence layer:

```text
ConsequenceRecord
        ↓
ConsequenceChain
```

Current chronology layer:

```text
ChronologyEvent
        ↓
ChronologyEventChain
        ↓
TimelineEntry
```

## Design Need

Chronology can show what happened.

Consequence must show what changed because of what happened.

Target future read path:

```text
ConsequenceRecord
        ↓
ConsequenceChain
        ↓
ConsequenceTimelineEntry
        ↓
consequence timeline prompt lines
```

## Proposed Primitive

Future file:

```text
backend/arche/consequence/timeline.py
```

Future primitive:

```text
ConsequenceTimelineEntry
```

Proposed fields:

```text
index
consequence_id
event_id
outcome
behavior_change
outcome_score
remediation_required
remediation_priority
reinforces_behavior
source
metadata
```

## Proposed Helpers

```text
consequence_timeline_entry_from_record(record, index)
build_consequence_timeline(chain)
consequence_timeline_as_prompt_lines(entries)
```

## Prompt Line Shape

Proposed compact line:

```text
consequence_timeline:{index}|consequence:{consequence_id}|event:{event_id}|outcome_score:{outcome_score}|remediation_required:{true_or_false}|reinforces_behavior:{true_or_false}|outcome:{outcome}|behavior_change:{behavior_change}
```

## Boundary

The future consequence timeline must remain inert.

It must not:

```text
infer consequences
score outcomes
read storage
write storage
call a model
wire into continuity packets
wire into chronology timelines
change runtime behavior
```

## Ownership Decision

Consequence timelines belong in:

```text
backend/arche/consequence/
```

They do not belong in:

```text
backend/arche/chronology/
```

Reason:

```text
Chronology owns what happened.
Consequence owns what changed because it happened.
```

## Next Safe Brick

```text
B4A — ConsequenceTimelineEntry Primitive
```

Scope:

```text
Add inert timeline primitive and helper tests.
No runtime wiring.
```
