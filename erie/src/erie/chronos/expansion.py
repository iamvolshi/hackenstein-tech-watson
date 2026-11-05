"""Chronos demand-driven knowledge expansion.

CHRONOS-007 — the deterministic learning loop. Understanding grows because
someone needed it:

> Discovery is broad. Understanding is selective.

An expansion request (``expand``) does not perform learning itself — it
schedules the next maturity step in the world's deterministic FIFO queue.
Processing the queue (``process_expansion_queue``) executes one maturity step
per eligible request, then stabilizes: advance, persist, wait.

Eligibility is deterministic — an object may expand only if:

- it exists
- it is materialized
- it is not already evolving
- it has not reached maturity 9

Expansion advances exactly one maturity level (1 -> 2, ..., 8 -> 9), never
more. Identical requests (same object, same reason) collapse into one.
Expansion provenance records why expansion occurred: investigation,
synchronization, or neighbor evolution.

No verb extraction, relationship extraction, timeline construction, summaries,
or semantic neighbors are implemented here — only the machinery that deepens
understanding on demand. Every investigation can leave Chronos a little
smarter than it was before.
"""

from __future__ import annotations

from erie.chronos.evolution import (
    EvolutionReason,
    advance_maturity,
    begin_evolution,
    stabilize,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.identity import canonical_request_id
from erie.chronos.lifecycle import (
    _finalize,
    _find_object,
    _rebuild_world,
    _require_world_state,
)
from erie.chronos.models import (
    MATURITY_MAX,
    ChronosWorld,
    EvolutionState,
    ExpansionReason,
    ExpansionRequest,
    KnowledgeObject,
    MaterializationState,
    WorldState,
)

__all__ = [
    "ExpansionReason",
    "expand",
    "process_expansion_queue",
]

_SYNC_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE, WorldState.PAUSED})
_KNOWLEDGE_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE})

_EVOLUTION_REASON_MAP = {
    ExpansionReason.INVESTIGATION: EvolutionReason.INVESTIGATION,
    ExpansionReason.SYNCHRONIZATION: EvolutionReason.SYNCHRONIZATION,
    ExpansionReason.NEIGHBOR_EVOLUTION: EvolutionReason.NEIGHBOR_EVOLUTION,
}


def _reason_value(reason: ExpansionReason) -> EvolutionReason:
    return _EVOLUTION_REASON_MAP[reason]


def _eligibility_failure(target: KnowledgeObject, object_id: str) -> str | None:
    """Return a deterministic eligibility failure message, or None."""
    if target.state.value == "retired":
        return "is retired"
    if target.materialization_state != MaterializationState.MATERIALIZED:
        return "is not materialized"
    if target.evolution_state == EvolutionState.EVOLVING:
        return "is already evolving"
    if target.maturity >= MATURITY_MAX:
        return "has reached maturity 9"
    return None


def expand(
    world: ChronosWorld,
    object_id: str,
    reason: ExpansionReason = ExpansionReason.INVESTIGATION,
) -> ChronosWorld:
    """Schedule the next maturity step of a knowledge object (immutable).

    The request performs no learning itself — it enqueues deterministic work
    in the world's FIFO expansion queue. Identical requests (same object,
    same reason) collapse into one. Eligibility is enforced at scheduling
    time and re-enforced when the queue is processed.
    """
    if world is None:
        raise ChronosCompositionError("Cannot expand on None.")
    _require_world_state(world, _SYNC_OPEN_STATES)
    if not isinstance(reason, ExpansionReason):
        raise ChronosCompositionError(f"Unknown expansion reason {reason!r}.")

    target = _find_object(world, object_id)
    failure = _eligibility_failure(target, object_id)
    if failure is not None:
        raise ChronosStateError(
            f"Object {object_id!r} {failure} and may not expand."
        )

    for existing in world.expansion_requests:
        if existing.object_id == object_id and existing.reason == reason:
            return world  # idempotent: identical requests collapse

    request = ExpansionRequest(
        request_id=canonical_request_id(world.world_id, object_id, reason),
        object_id=object_id,
        reason=reason,
    )
    new_requests = world.expansion_requests + (request,)
    return _finalize(_rebuild_world(world, expansion_requests=new_requests))


def process_expansion_queue(world: ChronosWorld) -> ChronosWorld:
    """Process the world's FIFO expansion queue (immutable).

    Each queued request executes exactly one maturity step: begin evolution
    (reawakening a stable object preserves all prior understanding), advance
    one maturity level, stabilize. Requests that became ineligible since
    scheduling (or reference missing objects) are deterministically dropped.
    The queue is empty afterwards.
    """
    if world is None:
        raise ChronosCompositionError("Cannot process expansion on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    if not world.expansion_requests:
        return world

    for request in world.expansion_requests:
        try:
            target = _find_object(world, request.object_id)
        except ChronosNotFoundError:
            continue  # the object vanished from the world; drop the request
        if _eligibility_failure(target, request.object_id) is not None:
            continue  # deterministic skip: no longer eligible

        world = begin_evolution(
            world, request.object_id, _reason_value(request.reason)
        )
        world = advance_maturity(world, request.object_id)
        world = stabilize(world, request.object_id)

    return _finalize(_rebuild_world(world, expansion_requests=()))
