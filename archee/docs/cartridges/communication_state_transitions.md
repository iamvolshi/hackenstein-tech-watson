# ARCHE Communication State Transitions

Communication states are stable relational postures. A transition is governed movement between those postures.

The transition layer exists to prevent an ARCHE persona from changing posture merely because one sentence contains an emotional keyword. State movement must be supported by evidence, survive guard evaluation, and preserve persona continuity.

## Ownership Boundary

```text
Signal producers
  -> propose evidence

ARCHEngine transition layer
  -> scores evidence
  -> applies dwell and escalation guards
  -> returns HOLD / ENTER / ESCALATE

Persona cartridge
  -> flavors the authorized state

Model
  -> renders the assembled expression
```

The transition layer does not infer emotions, decide persona voice, or generate language.

## Transition Inputs

A transition request contains:

- current communication state
- candidate communication state
- supporting evidence
- opposing evidence
- confidence per evidence item
- turns spent in the current state
- urgency marker
- proposing source

Potential future evidence sources include Lords, sniffers, reflection, relationship state, operator override, and Tribunal authority.

## Guard Rules

1. **Evidence threshold** — A candidate must have enough positive support.
2. **Evidence margin** — Support must exceed opposition by a meaningful margin.
3. **Minimum dwell** — The active posture must persist long enough to prevent rapid oscillation.
4. **High-pressure authority** — Vigilant Guardian and Tactical Commander cannot be entered through ordinary weak routing.
5. **Emergency escalation** — Urgent, high-confidence evidence may override dwell time and authorize escalation.
6. **No evidence bypass** — Urgency alone is insufficient.
7. **Same-state hold** — Reaffirming the active state is a HOLD, not a new transition.

## Why Hysteresis Matters

Without dwell and margin guards, a persona can appear emotionally unstable:

```text
Warm Host
-> Compassionate Challenger
-> Grounded Anchor
-> Playful Provocateur
```

across four adjacent turns simply because the user changes phrasing.

The transition layer introduces hysteresis: entering a state requires stronger evidence than remaining in it. This preserves continuity while still allowing decisive movement when risk or urgency genuinely changes.

## Dispositions

- `HOLD` — remain in the current posture
- `ENTER` — authorize an ordinary state change
- `ESCALATE` — authorize a guarded or urgent transition, especially into a high-pressure posture

## Current Scope

The implementation is structural and deterministic. It does not yet:

- select candidate states automatically
- connect to Lords, Tribunal, reflection, or session persistence
- apply cartridge overlays
- assemble prompt instructions
- replace the legacy `StateDefinition` path

Those integrations should occur only after the matrix and transition contract are accepted.