# ARCHE Communication State — Tribunal Bridge

The Tribunal owns communication-state change suggestions and authorization.

There is no separate selector.

```text
Lords + pressure + relationship context + task context
        ↓
Tribunal deliberation
        ↓
Tribunal verdict selects St0-St9
        ↓
Communication transition guards
        ↓
Authorized posture movement or HOLD
        ↓
Cartridge expression
        ↓
Model rendering
```

## Ownership Boundary

```text
Lords = domain positions and evidence
Tribunal = deliberation, state suggestion, authority
Transition guards = deterministic movement constraints
Cartridge = persona-specific expression
Model = language rendering
```

The bridge must not:

- score all ten states
- choose a winner from member recommendations
- infer user emotion from raw text
- mutate the active session state
- bypass dwell, evidence, opposition, or escalation guards
- define cartridge voice

## Tribunal Input

The bridge consumes an existing `TribunalVerdict`.

The verdict must contain an explicit `selected_state`. That value may be either:

- the readable state id, such as `compassionate_challenger`
- the canonical runtime slot, such as `St5`

If the Tribunal has not selected a state, the bridge fails closed. It does not manufacture one.

## Evidence Preservation

Admissible Tribunal member recommendations are converted into transition evidence.

A member whose recommendation matches the selected state becomes supporting evidence. A member recommending another state becomes opposing evidence. Members explicitly marked inadmissible are excluded.

The following fields remain traceable:

- Tribunal member
- watched domains
- recommended state
- confidence
- pressure
- admissibility
- rationale packet
- packet id
- consensus level
- emergency or forced-transition authority

## Transition Authority

The Tribunal verdict is authoritative about which state it recommends. It is not permission to ignore movement safeguards.

The transition layer still enforces:

- minimum evidence score
- minimum support-over-opposition margin
- minimum dwell time
- high-pressure entry authority
- emergency evidence threshold

A forced or emergency Tribunal verdict can mark the request urgent, but urgency cannot replace evidence.

## Canonical State Slots

```text
St0 = Grounded Anchor
St1 = Warm Host
St2 = Collaborative Spark
St3 = Playful Provocateur
St4 = Gentle Coach
St5 = Compassionate Challenger
St6 = Clinical Strategist
St7 = Vigilant Guardian
St8 = Tactical Commander
St9 = Reverent Witness
```

## Current Scope

The bridge is structural. It does not yet replace the legacy `StateDefinition` runtime list or persist the resulting state into session continuity. Those should occur only through an explicit compatibility migration after this boundary is tested.
