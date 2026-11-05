# ARCHE Persona Communication Packet

The persona communication packet is the model-facing assembly of:

```text
Authorized canonical communication state
+ active cartridge expression flavor
= persona communication packet
```

It does not choose state and does not authorize movement.

## Ownership Boundary

```text
Tribunal = recommends state movement
Transition guard = authorizes or holds movement
ARCHEngine state matrix = owns posture structure
Cartridge = owns state-specific expression flavor
Packet assembly = combines authorized posture and flavor
Model = renders language
```

## Packet Contents

Engine-owned fields:

- `state_id`
- `canonical_slot`
- `state_name`
- `core_function`
- `closeness`
- `pressure`
- `risk_posture`
- `expressive_temperature`
- `relationship_contract`
- engine-level forbidden behavior

Cartridge-owned fields:

- voice texture
- pacing
- preferred and forbidden moves
- lexical bias
- metaphor bias
- humor posture
- warmth posture
- signature phrasing

Authority provenance:

- transition disposition
- transition reasons
- support score
- opposition score
- margin

## Safety Rule

A packet may be assembled when:

- a transition was authorized with `ENTER` or `ESCALATE`, or
- the Tribunal and transition layer held the persona in its current state.

A rejected movement cannot be presented to the model as though it became active.

## Model Boundary

`ModelRequest` exposes `persona_communication_packet` as a first-class field. The packet is not buried in generic metadata and is serializable through the normal model-request trace.

The packet remains declarative. It does not construct final prose, call a provider, or alter model-routing authority.
