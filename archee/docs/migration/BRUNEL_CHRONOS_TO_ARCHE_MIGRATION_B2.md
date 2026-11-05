# BRUNEL → ARCHE Migration B2 — Chronos / Event Continuity Audit

Status: audit only.

Source context:

```text
Brunel / Chronos handoff
Focus: Chronology, Continuity, Delivery Reliability
```

Target repository:

```text
ArchePersona/ARCHEngine
```

No code was moved in this clump.
No runtime behavior was changed in this clump.

---

## Core Discovery

The key migration discovery is:

```text
Memory is not the core unit.
Event is the core unit.
```

Expanded form:

```text
Model owns wording.
ARCHE owns continuity.
Events are the key to the Arkhive.
Events are the key to the Myth.
```

This shifts Brunel continuity away from model-carried recall and toward ARCHE-owned historical structure.

---

## Original Failure Mode

Observed model-switching failure:

```text
Same user
Same Brunel
Same conversation
Different model
        ↓
Different chronology behavior
Different continuity behavior
Different relationship behavior
```

Conclusion:

```text
The model should be replaceable.
Brunel should not be.
```

Migration rule:

```text
Do not allow chronology, relationship continuity, or historical order to live inside model behavior.
Move them into ARCHE-owned structures.
```

---

## Target Pipeline

Brunel handoff target:

```text
Memory
↓
Event Detection
↓
Event Store
↓
Timeline Builder
↓
Continuity Packet
↓
Model
↓
Delivery Room
↓
User
```

ARCHEngine migration target:

```text
Meaning / Archive / Seeds
↓
Event primitives
↓
Chronology timeline
↓
Continuity handoff packet
↓
Public continuity API
↓
Delivery consumer
```

---

## Migration Inventory

| Brunel / Chronos Concept | ARCHEngine Target Home | Decision | Risk | Next Action |
|---|---|---|---|---|
| Event detection | `backend/arche/events/` or `backend/arche/chronology/` | migrate as new primitives | medium | design event primitive before code |
| Event chain | `backend/arche/chronology/` | migrate | medium | build inert chain structure |
| Timeline builder | `backend/arche/chronology/chronos_timeline.py` or equivalent | migrate after event primitive | low/medium | do not copy directly until names/home chosen |
| Timeline prompt lines | public continuity consumer layer | migrate carefully | low | convert to prompt-lines only after timeline object exists |
| Continuity packet timeline field | `backend/arche/continuity_packet_from_state.py` or future continuity packet object | migrate later | medium | avoid bloating current packet until event primitive exists |
| Event question guard | `backend/arche/chronology/intent.py` or delivery/continuity adapter | migrate as rule table | low | write tests from cue list |
| Verified events | event store/trace primitive | migrate | medium | define verified event fields |
| Consequence tracking | future `backend/arche/consequence/` or chronology submodule | hold | high | do not start until event timeline is stable |
| Private journal | product/app layer plus ARCHE event contract | hold | high | capture as future product interface, not core storage yet |
| Protected vocabulary / dictionary | delivery primitives / system dictionary | separate B3 | low | handle in delivery dictionary audit |

---

## Proposed ARCHE Homes

Recommended new package:

```text
backend/arche/chronology/
```

Initial files only after design:

```text
backend/arche/chronology/event.py
backend/arche/chronology/event_chain.py
backend/arche/chronology/timeline.py
backend/arche/chronology/intent.py
```

Do not put Chronos behavior into:

```text
backend/arche/core.py
backend/arche/continuity.py
backend/arche/continuity_packet_from_state.py
```

Reason:

```text
continuity.py is a facade.
continuity_packet_from_state.py is already a packet builder.
core.py must not become a god file.
```

---

## Event Primitive Direction

Minimum event fields to design before migration:

```text
event_id
title
summary
timestamp or sequence_position
source_ids
evidence_text
confidence
participants
project_tags
consequence_ids
metadata
```

Important distinction:

```text
Event is not a memory summary.
Event is an occurrence with order, evidence, and downstream consequences.
```

---

## Event Chain Direction

Chronos event chains should answer:

```text
What led to this?
What happened before this?
What caused this topic to emerge?
```

Output shape:

```text
Event
↓
Event
↓
Event
```

Not:

```text
Topic summary
Duration estimate
Model guess
```

---

## Timeline Direction

Timeline builder should transform unordered or semi-ordered events into:

```text
oldest → newest
```

Prompt-line output should be downstream only:

```text
Timeline:
- Event A
- Event B
- Event C
```

The model should receive timeline facts, not invent order.

---

## Continuity Packet Direction

Current ARCHEngine continuity packet stack is green:

```text
ContinuityHandoffPacket
continuity_packet_payload
continuity_packet_summary
continuity_packet_ids
compose_continuity_handoff_packet
ContinuityConsumerView
```

Do not add timeline fields directly yet unless the event primitive is stable.

Safe migration order:

```text
1. Event primitive
2. Event chain
3. Timeline builder
4. Timeline prompt lines
5. Continuity packet timeline field
6. Consequence timeline
```

---

## Consequence Gap

Current Chronos improved from topic summarization to event ordering.

Remaining weakness:

```text
What changed because it happened?
```

Future target:

```text
Event
↓
Consequence
↓
Event
↓
Consequence
```

Do not start consequence engine first.

Reason:

```text
Consequence depends on stable event identity, ordering, and evidence.
```

---

## Product Discovery Locked

Strategic shift:

```text
Conversation memory → Life chronology
```

Brunel should become less model-dependent by making ARCHE responsible for:

```text
what happened
when it happened
what led to it
what changed after it
```

The model remains responsible for wording.

---

## Next Recommended Clumps

### B2A — Chronology Package Map

Audit-only or doc-sync:

```text
Reserve backend/arche/chronology/ in ENGINE_MAP.
Define package purpose and non-goals.
```

### B2B — Event Primitive Design

Code + tests:

```text
ChronologyEvent
EventEvidence
```

No timeline yet.

### B2C — Event Chain Primitive

Code + tests:

```text
ChronologyEventChain
oldest_to_newest()
as_prompt_lines()
```

### B2D — Timeline Builder

Code + tests:

```text
build_timeline(events)
timeline_as_prompt_lines(timeline)
```

### B2E — Event Question Guard

Code + tests:

```text
is_event_chain_question(text)
```

Cue list:

```text
what events led
what led to
origin
origins
timeline of
chain of events
what happened before
what caused
```

---

## Explicit Non-Goals

Do not migrate in B2:

```text
Supabase storage
Mongo session persistence
Brunel server route code
model provider calls
private journal product UI
consequence engine implementation
delivery dictionary repair
```

Those are separate migration lines.

---

## Final B2 Verdict

Chronos should migrate into ARCHEngine as an ARCHE-owned chronology/event layer.

Primary rule:

```text
Events first.
Timeline second.
Continuity packet integration third.
Consequences fourth.
```

Do not let chronology live in prompts.
Do not let chronology live in model behavior.
Do not copy Brunel wholesale.
