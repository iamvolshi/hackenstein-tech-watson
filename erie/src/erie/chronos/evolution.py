"""Chronos knowledge evolution.

CHRONOS-005 — the deterministic evolution model. Understanding deepens
incrementally through investigation, synchronization, and demonstrated demand.
Knowledge is never "finished": it is only sufficiently understood for the
current investigation.

The model is fully deterministic:

- ``EvolutionState`` (dormant / evolving / stable) describes learning
  behavior, independent of lifecycle state — a stable object is fully
  capable of future evolution.
- ``begin_evolution`` starts or resumes learning for a deterministic reason
  (new evidence, investigation demand, synchronization change, neighbor
  evolution, contradiction). Reawakening preserves all prior understanding.
- ``advance_maturity`` deepens understanding exactly one maturity stage at a
  time — maturity levels are never skipped, and advancement requires an
  active evolution cycle.
- ``stabilize`` completes an investigation: processing stops, current
  understanding is preserved, and future investigations may immediately
  resume evolution.
- ``complete_investigation`` is the natural investigation conclusion: advance
  one stage when possible, then stabilize.

Evolution is not content: it never bumps versions, checksums, or change
history. Metrics (evolution generation, advancement count, stable runs)
describe learning behavior rather than time.

No verbs, relationships, timelines, or summaries are implemented here — only
the deterministic rules governing when learning continues, pauses, and
resumes.
"""

from __future__ import annotations

from copy import deepcopy
from enum import StrEnum
from typing import Any

from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosStateError,
)
from erie.chronos.lifecycle import (
    _find_object,
    _replace_object,
    _require_world_state,
)
from erie.chronos.models import (
    MATURITY_MAX,
    ChronosWorld,
    EvolutionState,
    KnowledgeObject,
    WorldState,
)
from erie.chronos.validation import (
    EVOLUTION_STATE_TRANSITIONS,
    validate_state_transition,
)

__all__ = [
    "EvolutionReason",
    "advance_maturity",
    "begin_evolution",
    "complete_investigation",
    "stabilize",
]

_KNOWLEDGE_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE})


class EvolutionReason(StrEnum):
    """Deterministic reasons that justify knowledge evolution.

    Chronos advances only for these reasons — never on a schedule, never
    probabilistically.
    """

    NEW_EVIDENCE = "new_evidence"
    INVESTIGATION = "investigation"
    SYNCHRONIZATION = "synchronization"
    NEIGHBOR_EVOLUTION = "neighbor_evolution"
    CONTRADICTION = "contradiction"


def _require_evolving(target: KnowledgeObject, object_id: str) -> None:
    if target.evolution_state != EvolutionState.EVOLVING:
        raise ChronosStateError(
            f"Object {object_id!r} must be evolving to perform this operation "
            f"(state: {target.evolution_state.value})."
        )


def _replace_object_evolution(
    world: ChronosWorld,
    target: KnowledgeObject,
    **overrides: Any,
) -> KnowledgeObject:
    """Return an evolved copy of an object with selected fields overridden."""
    return KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=overrides.get("maturity", target.maturity),
        evolution_state=overrides.get(
            "evolution_state", target.evolution_state
        ),
        evolution_generation=overrides.get(
            "evolution_generation", target.evolution_generation
        ),
        advancement_count=overrides.get(
            "advancement_count", target.advancement_count
        ),
        stable_runs=overrides.get("stable_runs", target.stable_runs),
        refinements=target.refinements,
        materialization_state=target.materialization_state,
        materialization_reason=target.materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=target.sync_state,
        changes=target.changes,
        metadata=overrides.get("metadata", deepcopy(target.metadata)),
        schema_version=target.schema_version,
    )


def _finalize(world: ChronosWorld, obj: KnowledgeObject) -> ChronosWorld:
    """Replace an object in its world and finalize the world."""
    return _replace_object(world, obj)


def begin_evolution(
    world: ChronosWorld,
    object_id: str,
    reason: EvolutionReason,
) -> ChronosWorld:
    """Start or resume evolution of a knowledge object (immutable).

    Transitions dormant -> evolving and stable -> evolving. Reawakening a
    stable object preserves all prior understanding (maturity, advancement
    count, stable runs) and increments the evolution generation. Already
    evolving is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot begin evolution on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)
    if reason not in EvolutionReason:
        raise ChronosCompositionError(f"Unknown evolution reason {reason!r}.")

    target = _find_object(world, object_id)
    if target.state.value == "retired":
        raise ChronosStateError("A retired object may never evolve.")
    if target.evolution_state == EvolutionState.EVOLVING:
        return world

    transition = validate_state_transition(
        target.evolution_state,
        EvolutionState.EVOLVING,
        transitions=EVOLUTION_STATE_TRANSITIONS,
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    metadata = deepcopy(target.metadata)
    metadata["last_evolution_reason"] = reason.value
    evolved = _replace_object_evolution(
        world,
        target,
        evolution_state=EvolutionState.EVOLVING,
        evolution_generation=target.evolution_generation + 1,
        metadata=metadata,
    )
    return _finalize(world, evolved)


def advance_maturity(
    world: ChronosWorld,
    object_id: str,
) -> ChronosWorld:
    """Advance an evolving object's maturity by exactly one stage.

    Maturity levels are never skipped, and advancement requires an active
    evolution cycle. At the maximum maturity the advancement is refused.
    """
    if world is None:
        raise ChronosCompositionError("Cannot advance maturity on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_object(world, object_id)
    _require_evolving(target, object_id)
    if target.maturity >= MATURITY_MAX:
        raise ChronosStateError(
            f"Object {object_id!r} is already at maximum maturity "
            f"({MATURITY_MAX})."
        )

    evolved = _replace_object_evolution(
        world,
        target,
        maturity=target.maturity + 1,
        advancement_count=target.advancement_count + 1,
    )
    return _finalize(world, evolved)


def stabilize(
    world: ChronosWorld,
    object_id: str,
) -> ChronosWorld:
    """Complete an investigation: evolve -> stable (immutable).

    Processing stops and current understanding is preserved. Stable does not
    mean immutable — a future investigation may resume evolution at any time.
    """
    if world is None:
        raise ChronosCompositionError("Cannot stabilize on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_object(world, object_id)
    _require_evolving(target, object_id)

    evolved = _replace_object_evolution(
        world,
        target,
        evolution_state=EvolutionState.STABLE,
        stable_runs=target.stable_runs + 1,
    )
    return _finalize(world, evolved)


def complete_investigation(
    world: ChronosWorld,
    object_id: str,
    *,
    advance: bool = True,
) -> ChronosWorld:
    """Conclude the current investigation naturally (immutable).

    Advances maturity by one stage when ``advance`` is true and the maximum
    has not been reached, then stabilizes the object. The current
    understanding is preserved for the next investigation.
    """
    if world is None:
        raise ChronosCompositionError("Cannot complete investigation on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_object(world, object_id)
    _require_evolving(target, object_id)

    if advance and target.maturity < MATURITY_MAX:
        world = advance_maturity(world, object_id)
        target = _find_object(world, object_id)

    evolved = _replace_object_evolution(
        world,
        target,
        evolution_state=EvolutionState.STABLE,
        stable_runs=target.stable_runs + 1,
    )
    return _finalize(world, evolved)
