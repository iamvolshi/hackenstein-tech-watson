"""Chronos knowledge materialization.

CHRONOS-006 — the deterministic transition from known existence to fully
materialized knowledge.

The core architectural principle:

> Chronos remembers everything it discovers, but it only materializes the
> understanding that evidence, investigation, or deterministic policy has
> shown is worth expanding.

Existence is universal — every discovered identity is preserved in the
existence layer (the noun registry), carrying canonical identity, canonical
name, ontology concept, occurrence count, evidence count, maturity, and
synchronization state.

Materialization is earned. It enriches representation only:

- ``materialize`` promotes an existence-only object (demand promotion) for a
  deterministic reason — demand, prominence, or distinctiveness. It is
  idempotent, preserves identity, never duplicates, preserves accumulated
  knowledge, and never requires rediscovery.
- ``dematerialize`` is the deterministic reverse: a materialized object
  returns to existence-only without losing any accumulated knowledge.
- ``qualify_for_materialization`` is the deterministic qualification
  mechanism (thresholds over corpus signals). This milestone establishes the
  mechanism only — the scoring model is future work. Qualification is
  independent of ontology classification.

Materialization provenance records why materialization occurred — operational
provenance, never importance. Materialization never affects existence,
canonical identity, ontology, maturity, or evolution.

No semantic neighborhoods, verbs, relationships, timelines, or summaries are
implemented here — representation only.
"""

from __future__ import annotations

from copy import deepcopy
from enum import StrEnum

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
    ChronosWorld,
    KnowledgeObject,
    MaterializationState,
    WorldState,
)
from erie.chronos.validation import (
    MATERIALIZATION_STATE_TRANSITIONS,
    validate_state_transition,
)

__all__ = [
    "MaterializationReason",
    "dematerialize",
    "materialize",
    "qualify_for_materialization",
]

_KNOWLEDGE_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE})


class MaterializationReason(StrEnum):
    """Operational provenance for materialization.

    Reasons record why materialization occurred — never importance.
    """

    DEMAND = "demand"
    PROMINENCE = "prominence"
    DISTINCTIVENESS = "distinctiveness"


def _require_not_retired(target: KnowledgeObject) -> None:
    if target.state.value == "retired":
        raise ChronosStateError("A retired object may never change materialization.")


def _replace_materialization(
    world: ChronosWorld,
    target: KnowledgeObject,
    materialization_state: MaterializationState,
    materialization_reason: str,
) -> ChronosWorld:
    """Replace an object with new materialization fields (immutable)."""
    evolved = KnowledgeObject(
        object_id=target.object_id,
        object_key=target.object_key,
        concept=target.concept,
        display_name=target.display_name,
        occurrence_count=target.occurrence_count,
        maturity=target.maturity,
        evolution_state=target.evolution_state,
        evolution_generation=target.evolution_generation,
        advancement_count=target.advancement_count,
        stable_runs=target.stable_runs,
        refinements=target.refinements,
        materialization_state=materialization_state,
        materialization_reason=materialization_reason,
        evidence_count=target.evidence_count,
        content=target.content,
        checksum=target.checksum,
        version=target.version,
        state=target.state,
        sync_state=target.sync_state,
        changes=target.changes,
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )
    return _replace_object(world, evolved)


def materialize(
    world: ChronosWorld,
    object_id: str,
    reason: MaterializationReason,
) -> ChronosWorld:
    """Promote an existence-only object to materialized (immutable).

    Demand promotion: preserves identity, is idempotent, never duplicates,
    preserves accumulated knowledge, and requires no rediscovery. Already
    materialized is a no-op that keeps the original provenance.
    """
    if world is None:
        raise ChronosCompositionError("Cannot materialize on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)
    if reason not in MaterializationReason:
        raise ChronosCompositionError(f"Unknown materialization reason {reason!r}.")

    target = _find_object(world, object_id)
    _require_not_retired(target)
    if target.materialization_state == MaterializationState.MATERIALIZED:
        return world

    transition = validate_state_transition(
        target.materialization_state,
        MaterializationState.MATERIALIZED,
        transitions=MATERIALIZATION_STATE_TRANSITIONS,
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    return _replace_materialization(
        world,
        target,
        MaterializationState.MATERIALIZED,
        reason.value,
    )


def dematerialize(
    world: ChronosWorld,
    object_id: str,
) -> ChronosWorld:
    """Return a materialized object to existence-only (immutable, reversible).

    The reverse of materialization: the object remains fully recoverable with
    all accumulated knowledge intact; only the richer representation is
    retired. Existence-only is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot dematerialize on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_object(world, object_id)
    _require_not_retired(target)
    if target.materialization_state == MaterializationState.EXISTENCE_ONLY:
        return world

    transition = validate_state_transition(
        target.materialization_state,
        MaterializationState.EXISTENCE_ONLY,
        transitions=MATERIALIZATION_STATE_TRANSITIONS,
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    return _replace_materialization(
        world,
        target,
        MaterializationState.EXISTENCE_ONLY,
        "",
    )


def qualify_for_materialization(
    world: ChronosWorld,
    object_id: str,
    *,
    prominence: int | None = None,
    distinctiveness: int | None = None,
) -> bool:
    """Deterministically qualify an object for materialization.

    The mechanism, not the scoring model: each signal is a deterministic
    threshold over the object's corpus statistics, evaluated independently of
    ontology classification.

    - ``prominence``: the object's occurrence count must be at least this value
    - ``distinctiveness``: the object's evidence count must be at least this value

    At least one threshold must be provided. No probabilistic scoring exists.
    """
    if world is None:
        raise ChronosCompositionError("Cannot qualify on None.")

    if prominence is None and distinctiveness is None:
        raise ChronosCompositionError(
            "At least one qualification threshold must be provided."
        )
    if prominence is not None and prominence < 1:
        raise ChronosCompositionError(
            f"Prominence threshold must be >= 1, got {prominence}."
        )
    if distinctiveness is not None and distinctiveness < 1:
        raise ChronosCompositionError(
            f"Distinctiveness threshold must be >= 1, got {distinctiveness}."
        )

    target = _find_object(world, object_id)

    qualified = True
    if prominence is not None:
        qualified = qualified and target.occurrence_count >= prominence
    if distinctiveness is not None:
        qualified = qualified and target.evidence_count >= distinctiveness
    return qualified
