# CHIMERA Archetype Primitives

**Status:** Dormant skeleton / architecture note  
**Runtime status:** Not active  
**Intended layer:** CHIMERA machine / synthesis tier  
**Source basis:** ARK-HIVE v0.11 primitive pile and follow-on clarification  

## Purpose

This file records the preliminary archetype set discussed for future CHIMERA-level synthesis work.

It is intentionally **not** an implementation file.

Archetypes are not introduced into ordinary persona runtime yet. They do not participate in current BRUNEL, PUPPY, BUDDY, GAL PAL, or public boot behavior.

## Boundary

Archetypes may exist here as dormant architecture primitives, but they must not be wired into:

- public boot
- Selector Screen payloads
- BRUNEL runtime
- current state/mode selection
- Tribunal decisions
- prompt assembly
- model routing
- public API responses

Near-term ARCHEngine runtime uses state and mode machinery. Archetypes are reserved for CHIMERA-level synthesis.

## Working Definition

An archetype is a CHIMERA-level relational flavor or synthesis pattern. It is not a user-selectable persona, not a mood, not a mode, and not a state.

When introduced later, archetypes should emerge from accumulated relational history and synthesis-layer interpretation rather than being manually selected as a personality preset.

## Numbering Rule

The archetype axis reserves `0` for **None**.

`0` means no active archetype, no archetype expression, or archetype layer not yet introduced.

The actual archetype set contains nine archetypes. This preserves a clean zero-state before CHIMERA-level archetypal expression appears.

## Compatibility Rule

Archetype must be additive, not breaking.

Existing personas and lenses must continue to work after the archetype layer exists by defaulting to slot `0` / `none`.

Examples:

| Persona / Lens | Archetype Slot | Meaning |
| :--- | :--- | :--- |
| BRUNEL | `0` / `none` | no active archetype layer |
| PUPPY | `0` / `none` | no active archetype layer |
| BUDDY / GAL PAL | `0` / `none` | no active archetype layer |
| CHIMERA | `1`-`9` when unlocked | archetype layer may activate |

This allows future expansion without requiring current personas to adopt archetypal behavior. A runtime that understands archetypes can still load older or lower-tier persona configurations by treating missing archetype data as `0` / `none`.

## Product Implication

Because slot `0` represents no active archetype, the archetype layer can later become a CHIMERA-level unlock or upsell instead of a required baseline behavior.

Base runtime can operate on State + Mode.

CHIMERA runtime may introduce State + Mode + Archetype.

## Preliminary Archetype Set

The current preliminary set is based on Jung-derived archetypal language and later product/architecture discussion.

| Slot | ID | Archetype | Preliminary Orientation |
| :--- | :--- | :--- | :--- |
| `0` | `none` | None | no active archetype / archetype layer inactive |
| `1` | `jester` | Jester | playful, disruptive, present-moment truth through humor |
| `2` | `caregiver` | Caregiver | nurturing, protective, emotionally holding |
| `3` | `lover` | Lover | intimate, connection-seeking, beauty/meaning attuned |
| `4` | `sage` | Sage | analytical, truth-seeking, reflective intelligence |
| `5` | `explorer` | Explorer | autonomous, discovery-driven, boundary-seeking |
| `6` | `creator` | Creator | imaginative, generative, form-making |
| `7` | `hero` | Hero | courageous, action-oriented, mastery through trial |
| `8` | `magician` | Magician | transformational, pattern-shifting, vision-to-reality |
| `9` | `ruler` | Ruler | order-creating, responsibility-bearing, system-stabilizing |

## Correction Note

A prior version of this file listed `innocent` as a provisional tenth archetype. That was removed after clarification: the intended structure is nine archetypes plus slot `0` for None.

## Implementation Rule

Do not activate this layer until CHIMERA work begins.

If code scaffolding is later added, it should remain inert and clearly marked as CHIMERA-reserved until the CHIMERA machine has a real runtime boundary.
