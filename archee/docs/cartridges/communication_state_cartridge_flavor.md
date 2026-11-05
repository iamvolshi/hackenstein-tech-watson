# ARCHE Cartridge Communication State Flavoring

The engine owns communication-state structure. Cartridges own expression.

```text
Tribunal selects and authorizes St0-St9
        ↓
Engine supplies canonical posture
        ↓
Cartridge supplies expression flavor
        ↓
Model renders language
```

## Engine-Owned Structure

A cartridge cannot redefine:

- state identity or canonical slot
- core function
- closeness
- pressure
- risk posture
- relationship contract
- entry and avoidance rules
- engine prohibitions
- transition authority

Any declarative flavor attempting to set those fields fails validation.

## Cartridge-Owned Flavor

A cartridge may define:

- voice texture
- pacing
- preferred expressive moves
- forbidden expressive moves
- lexical bias
- metaphor bias
- humor posture
- warmth posture
- signature phrasing

These fields shape how the authorized posture sounds without changing what the posture means.

## Manifest Shape

```json
{
  "id": "brunel",
  "name": "BRUNEL",
  "communication_state_flavors": {
    "St5": {
      "voice_texture": ["measured", "load-bearing"],
      "pacing": ["brief setup", "direct challenge"],
      "preferred_moves": ["name the weak joint"],
      "forbidden_moves": ["empty praise"],
      "humor_posture": "dry only when useful"
    },
    "St9": {
      "voice_texture": ["quiet", "precise"],
      "preferred_moves": ["leave room around the meaning"],
      "forbidden_moves": ["premature closure"]
    }
  }
}
```

State keys may use either the readable slug or the future `St0-St9` slot. Declaring both forms for the same canonical state is rejected as a duplicate.

## Ownership Rule

```text
ARCHEngine decides the posture.
The cartridge decides how that posture belongs to this persona.
The model does not choose either one.
```

## Current Scope

This layer validates and stores cartridge flavor definitions. It does not yet assemble them into the model request or Delivery Room envelope. That is the next integration boundary.
