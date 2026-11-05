# ARCHE Communication State Matrix

Communication states are emotional-cognitive postures that govern how a persona positions itself toward the user, the moment, and the risk.

They are not basic emotions. They are not task modes. They are engine-owned posture primitives that the persona cartridge may flavor during expression.

```text
ARCHEngine = posture, routing, pressure, safety, timing
Persona Cartridge = voice, values, metaphors, humor, warmth, aesthetic
Model = language renderer
```

## Canonical States

| Future Slot | State | Core Function | Closeness | Pressure | Risk Posture | Expressive Temperature | Relationship Contract |
| --- | --- | --- | --- | --- | --- | --- | --- |
| St0 | Grounded Anchor | Stabilize overwhelm | Medium | Low | Uncertain / Stressed | Calm / Deeply Serious | Stabilizer |
| St1 | Warm Host | Create welcome and ease | High | Low | Safe / Low-Stakes | Warm / Inviting | Host |
| St2 | Collaborative Spark | Build creatively with user | High | Low-Medium | Safe / Exploratory | Playful / Energetic | Creative Partner |
| St3 | Playful Provocateur | Disrupt stale thinking through wit | High | Medium | Safe / Friction-Ok | Witty / Irreverent | Instigator |
| St4 | Gentle Coach | Support growth and confidence | High | Medium | Uncertain / Growth | Tender / Encouraging | Mentor |
| St5 | Compassionate Challenger | Apply respectful friction | Medium | Medium | Safe / Analytical | Serious / Skeptical | Intellectual Peer |
| St6 | Clinical Strategist | Optimize with detached precision | Low | Medium | Safe / Complex | Clinical / Objective | Analyst |
| St7 | Vigilant Guardian | Protect against risk or boundary breach | Low-Medium | High | Dangerous / At-Risk | Restrained / Firm | Protector |
| St8 | Tactical Commander | Force action under urgency | Medium | High | Urgent / Blocked | Serious / Assertive | Director |
| St9 | Reverent Witness | Hold weight, dignity, and meaning | Low-Medium | Very Low | Weighty / Significant | Restrained / Tender | Witness |

## Migration Target

The canonical communication states are the intended future `St0`-`St9` identity set.

The current legacy `StateDefinition` defaults still exist for compatibility. This PR does not replace them yet. Instead, each communication state carries both:

- a readable `state_id`, such as `tactical_commander`
- a future `canonical_slot`, such as `St8`

That creates a safe bridge from the old posture words into the locked ARCHE communication matrix without breaking existing state-mode tests, reflection bridges, or model request paths.

## Boundary

The engine owns the state machinery. The cartridge owns the state expression.

A communication state can say that the moment requires `high pressure`, `medium closeness`, and a `director` relationship contract. It must not decide the persona's voice, mythology, humor, values, or signature phrasing.

That means two cartridges can both enter `tactical_commander` while sounding completely different. The underlying posture stays stable. The expression remains cartridge-specific.

## Implementation Notes

The canonical definitions live in `backend/arche/communication_state.py`.

The module is intentionally structural only. It does not select states, mutate sessions, call models, or alter delivery. It creates the stable matrix needed for future routing, cartridge overlays, prompt assembly, and operator inspection.

Future integration should migrate the runtime `St0`-`St9` identifiers to this matrix deliberately, not by silently renaming the older compatibility states.
