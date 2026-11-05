# ARCHE Lord Runtime Container Boundary Contract

Status: implementation contract / dormant runtime primitive

## Core lock

ARCHEngine has nine Lord slots.

The machine knows only numbered containers: `01` through `09`.

Lord names, functions, prompts, thresholds, activation cues, and display labels live outside the machine. The machine references external containers by number only.

## Machine layer owns

- numbered slot registry
- external container references
- packet contract
- packet validation
- result bus handoff, later
- error and fallback behavior

## External container layer owns

- function profile
- prompt profile
- threshold profile
- activation cues
- output extensions
- display metadata
- future adapter / LoRA training candidates

## Forbidden machine coupling

The machine must not route by:

- Lord name
- Lord role
- Lord function label
- display label
- prompt identity
- human-facing title

The machine must not contain internal packet keys such as:

- `lord_name`
- `lord_id`
- `lord_role`
- `display_name`

The machine packet key is `container_id` only.

## Display metadata

Display/admin layers may show human-readable labels:

| Container | Display label | Human function |
|---:|---|---|
| 01 | OBSERVER | facts / presence / ambiguity |
| 02 | RECALLER | memory / chronology / continuity / unresolved threads |
| 03 | RECKONER | logic / coherence / structure / feasibility |
| 04 | WARDER | risk / danger / containment / exposure |
| 05 | MENDER | relationship / trust / repair / tone |
| 06 | KINDLER | vitality / joy / morale / play |
| 07 | SHAPER | creativity / humor / reframing / invention |
| 08 | DELVER | shadow / hidden pressure / buried motive |
| 09 | SEER | meaning / identity / values / transformation / Myth Layer relevance |

These labels are presentation metadata, not machine identifiers.

## Universal packet shape

Every external Lord container returns non-binding perception evidence:

```json
{
  "container_id": 1,
  "event_id": "string",
  "status": "complete",
  "activation_reason": [],
  "observations": [],
  "flags": [],
  "salience": 0.0,
  "confidence": 0.0,
  "pressure": 0.0,
  "relevant_memory_hooks": [],
  "trim_seen": [],
  "archive_write_suggestions": [],
  "myth_layer_relevance": 0.0,
  "uncertainty": [],
  "non_binding_report": null,
  "training_value": {
    "retain_for_review": true,
    "review_reason": [],
    "possible_future_adapter_signal": false
  }
}
```

## Boundary rule

Lords do not answer the user.

Lords do not vote.

Lords do not govern.

Lords do not approve, deny, refuse, or override.

Lords produce evidence.

## Correct downstream relationship

Event
→ Sniffers
→ numbered external Lord containers
→ packet validation
→ Whisperers / trim layer
→ Tribunal
→ Core coordinates authorized runtime path
→ model expression
→ Delivery Room
→ Output Gate
→ ARKHive / Myth Layer writes if authorized

## Recursive learning lock

Lord packets are runtime evidence and future training material.

ARCHE gathers packets, stores them with outcomes, reviews them with human governance, refines prompts/thresholds/contracts, and may eventually produce curated adapter or LoRA training data.

LoRA/adapters are future path, not today's build.

## Carry-forward line

ARCHE doesn't just answer. It generates the evidence it needs to grow.
