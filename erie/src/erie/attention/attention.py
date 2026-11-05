"""ERIE Attention Engine.

ERIE-001 — the executive function governing cognition.

> Reasoning is expensive. Attention is finite.

ERIE does not treat all knowledge equally. Before any reasoning begins, an
attention cycle determines where the next unit of cognitive effort provides
the greatest deterministic knowledge gain:

1. **Attention Context** — every cycle begins with a context derived from the
   canonical Chronos world: interaction state, objective, requested nouns,
   the noun ledger summary, frontier state, and evolution counts.
2. **Summary-first** — the context embeds the ledger summary; targets are
   derived from ledgers and the expansion queue; higher-cost reasoning
   (evidence, expansion) occurs only through selected targets — never by
   guessing.
3. **Cognitive Budget** — a finite budget is allocated across selected
   targets proportional to their deterministic priority. With no target
   meriting attention, the budget is not spent.
4. **Knowledge Gain** — targets are scored by deterministic gain weights
   (frontier reduction ranks highest), adjusted by deterministic interaction
   observations: evidence arrival favors the frontier, investigation depth
   favors requested nouns, knowledge gained favors evolving knowledge.
5. **Co-Evolution** — every completed cycle improves Chronos, and every
   Chronos improvement influences the next cycle's context and selection.

Attention never guesses, never hallucinates, never bypasses Chronos, never
ignores summaries, and never wastes cognitive effort.
"""

from __future__ import annotations

from erie.attention.exceptions import AttentionCompositionError
from erie.attention.identity import (
    canonical_attention_context_id,
    canonical_attention_target_id,
)
from erie.attention.models import (
    AttentionContext,
    AttentionDecision,
    AttentionTarget,
    AttentionTargetKind,
    CognitiveBudget,
    InteractionState,
)
from erie.chronos import (
    ChronosWorld,
    derive_noun_registry,
    is_placeholder,
)
from erie.chronos.models import EvolutionState
from erie.shared.hashing import _sha256_hex

__all__ = [
    "GAIN_WEIGHTS",
    "allocate_budget",
    "attention_targets",
    "build_attention_context",
    "run_attention_cycle",
    "world_state_fingerprint",
]


def world_state_fingerprint(world: ChronosWorld) -> str:
    """The deterministic fingerprint of a world's knowledge state.

    Computed from the world's canonical knowledge content — objects,
    relationships, events, and expansion work — so every Chronos improvement
    changes the fingerprint and therefore future attention.
    """
    if world is None:
        raise AttentionCompositionError("Cannot fingerprint None.")
    parts = [world.world_id]
    for obj in sorted(world.objects, key=lambda o: o.object_id):
        parts.append(
            f"{obj.object_id}:{obj.concept}:{obj.maturity}:"
            f"{obj.evolution_state.value}:{obj.materialization_state.value}"
        )
    for relationship in sorted(world.relationships, key=lambda r: r.relationship_id):
        parts.append(
            f"{relationship.relationship_id}:{relationship.source_id}:"
            f"{relationship.target_id}:{relationship.relationship_type.value}:"
            f"{relationship.checksum}"
        )
    for event in sorted(world.events, key=lambda e: e.event_id):
        parts.append(
            f"{event.event_id}:{event.subject_id}:{event.action.value}:"
            f"{event.object_id}:{event.when}:{event.checksum}"
        )
    parts.extend(sorted(request.request_id for request in world.expansion_requests))
    return _sha256_hex("|".join(parts))

# Deterministic knowledge-gain weights per target kind. Frontier reduction
# ranks highest (attention favors opportunities to shrink the known-unknowns);
# demand (requested nouns) follows; evolving knowledge and queued expansion
# come after. The table is architectural and deterministic.
GAIN_WEIGHTS: dict[AttentionTargetKind, int] = {
    AttentionTargetKind.UNRESOLVED_RELATIONSHIP: 10,
    AttentionTargetKind.UNRESOLVED_EVENT: 10,
    AttentionTargetKind.REQUESTED_NOUN: 9,
    AttentionTargetKind.EVOLVING_OBJECT: 7,
    AttentionTargetKind.EVOLVING_RELATIONSHIP: 7,
    AttentionTargetKind.EVOLVING_EVENT: 7,
    AttentionTargetKind.PENDING_EXPANSION: 6,
}

_EVIDENCE_ARRIVAL_BONUS = 2
_INVESTIGATION_DEPTH_BONUS = 1
_KNOWLEDGE_GAINED_BONUS = 1


def _interaction_adjustment(
    kind: AttentionTargetKind, interaction: InteractionState
) -> tuple[int, list[str]]:
    """Deterministic interaction influence on a target's priority."""
    bonus = 0
    reasons: list[str] = []
    if interaction.evidence_arrival and kind in (
        AttentionTargetKind.UNRESOLVED_RELATIONSHIP,
        AttentionTargetKind.UNRESOLVED_EVENT,
    ):
        bonus += _EVIDENCE_ARRIVAL_BONUS
        reasons.append("evidence arrived")
    if interaction.investigation_depth > 0 and kind == AttentionTargetKind.REQUESTED_NOUN:
        bonus += _INVESTIGATION_DEPTH_BONUS
        reasons.append("deep investigation")
    if interaction.knowledge_gained > 0 and kind in (
        AttentionTargetKind.EVOLVING_OBJECT,
        AttentionTargetKind.EVOLVING_RELATIONSHIP,
        AttentionTargetKind.EVOLVING_EVENT,
    ):
        bonus += _KNOWLEDGE_GAINED_BONUS
        reasons.append("knowledge momentum")
    return bonus, reasons


def build_attention_context(
    world: ChronosWorld,
    *,
    interaction: InteractionState | None = None,
    objective: str = "",
    active_investigation: str = "",
    requested_nouns: tuple[str, ...] = (),
    schema_version: int = 1,
) -> AttentionContext:
    """Derive the deterministic attention context from the canonical world.

    Summary-first cognition is structural: the context embeds the noun ledger
    summary and every count is derived from Chronos state. Nothing is
    guessed.
    """
    if world is None:
        raise AttentionCompositionError("Cannot build a context for None.")

    resolved_interaction = interaction or InteractionState()
    resolved_requested = tuple(
        sorted({str(name).lower().strip() for name in requested_nouns if name})
    )
    fingerprint = resolved_interaction.fingerprint()

    summary = derive_noun_registry(world).summary
    unresolved_relationships = 0
    unresolved_events = 0
    evolving_objects = 0
    evolving_relationships = 0
    evolving_events = 0
    materialized_objects = 0

    for relationship in world.relationships:
        if is_placeholder(relationship.source_id) or is_placeholder(
            relationship.target_id
        ):
            unresolved_relationships += 1
        if relationship.evolution_state == EvolutionState.EVOLVING:
            evolving_relationships += 1

    for event in world.events:
        if (
            is_placeholder(event.subject_id)
            or is_placeholder(event.object_id)
            or is_placeholder(event.when)
        ):
            unresolved_events += 1
        if event.evolution_state == EvolutionState.EVOLVING:
            evolving_events += 1

    for obj in world.objects:
        if obj.evolution_state == EvolutionState.EVOLVING:
            evolving_objects += 1
        if obj.materialization_state.value == "materialized":
            materialized_objects += 1

    return AttentionContext(
        context_id=canonical_attention_context_id(
            world_state_fingerprint(world),
            fingerprint,
            objective,
            schema_version=schema_version,
        ),
        world_id=world.world_id,
        interaction=resolved_interaction,
        objective=objective,
        active_investigation=active_investigation,
        requested_nouns=resolved_requested,
        summary=summary,
        frontier_count=unresolved_relationships + unresolved_events,
        unresolved_relationships=unresolved_relationships,
        unresolved_events=unresolved_events,
        evolving_objects=evolving_objects,
        evolving_relationships=evolving_relationships,
        evolving_events=evolving_events,
        pending_expansions=len(world.expansion_requests),
        materialized_objects=materialized_objects,
        total_objects=len(world.objects),
        total_relationships=len(world.relationships),
        total_events=len(world.events),
    )


def _make_target(
    context: AttentionContext,
    kind: AttentionTargetKind,
    reference: str,
    reason: str,
) -> AttentionTarget:
    bonus, bonus_reasons = _interaction_adjustment(kind, context.interaction)
    if bonus_reasons:
        reason = f"{reason}; {', '.join(bonus_reasons)}"
    return AttentionTarget(
        target_id=canonical_attention_target_id(
            context.context_id, kind, reference
        ),
        kind=kind,
        reference=reference,
        priority=GAIN_WEIGHTS[kind] + bonus,
        reason=reason,
    )


def attention_targets(
    world: ChronosWorld,
    context: AttentionContext,
) -> tuple[AttentionTarget, ...]:
    """Enumerate and rank deterministic attention targets.

    Targets compete for attention; selection is deterministic: priority
    descending, target id as the stable tie-break. Every target references
    real knowledge that exists in the world.
    """
    if world is None:
        raise AttentionCompositionError("Cannot select targets on None.")
    if context is None:
        raise AttentionCompositionError("Cannot select targets without a context.")

    candidates: list[AttentionTarget] = []

    for relationship in world.relationships:
        if is_placeholder(relationship.source_id) or is_placeholder(
            relationship.target_id
        ):
            candidates.append(
                _make_target(
                    context,
                    AttentionTargetKind.UNRESOLVED_RELATIONSHIP,
                    relationship.relationship_id,
                    "unresolved relationship placeholder",
                )
            )
        if relationship.evolution_state == EvolutionState.EVOLVING:
            candidates.append(
                _make_target(
                    context,
                    AttentionTargetKind.EVOLVING_RELATIONSHIP,
                    relationship.relationship_id,
                    "relationship currently evolving",
                )
            )

    for event in world.events:
        if (
            is_placeholder(event.subject_id)
            or is_placeholder(event.object_id)
            or is_placeholder(event.when)
        ):
            candidates.append(
                _make_target(
                    context,
                    AttentionTargetKind.UNRESOLVED_EVENT,
                    event.event_id,
                    "unresolved event placeholder",
                )
            )
        if event.evolution_state == EvolutionState.EVOLVING:
            candidates.append(
                _make_target(
                    context,
                    AttentionTargetKind.EVOLVING_EVENT,
                    event.event_id,
                    "event currently evolving",
                )
            )

    for obj in world.objects:
        if obj.evolution_state == EvolutionState.EVOLVING:
            candidates.append(
                _make_target(
                    context,
                    AttentionTargetKind.EVOLVING_OBJECT,
                    obj.object_id,
                    "object currently evolving",
                )
            )

    for request in world.expansion_requests:
        candidates.append(
            _make_target(
                context,
                AttentionTargetKind.PENDING_EXPANSION,
                request.request_id,
                "queued expansion work",
            )
        )

    requested_ids: set[str] = set()
    if context.requested_nouns:
        for obj in world.objects:
            if obj.object_key in context.requested_nouns:
                requested_ids.add(obj.object_id)
    for object_id in sorted(requested_ids):
        candidates.append(
            _make_target(
                context,
                AttentionTargetKind.REQUESTED_NOUN,
                object_id,
                "direct investigation demand",
            )
        )

    return tuple(
        sorted(
            candidates,
            key=lambda target: (-target.priority, target.target_id),
        )
    )


def allocate_budget(
    context: AttentionContext,
    targets: tuple[AttentionTarget, ...],
    total: int = 100,
) -> AttentionDecision:
    """Allocate the finite cognitive budget across the selected targets.

    Deterministic proportional allocation: each target receives a share
    weighted by its priority; the remainder flows to the highest-priority
    targets. With no targets, the budget is not spent — unnecessary
    investigation never happens.
    """
    if context is None:
        raise AttentionCompositionError("Cannot allocate without a context.")
    if total < 0:
        raise AttentionCompositionError(
            f"Cognitive budget must be >= 0, got {total}."
        )
    if not targets or total == 0:
        return AttentionDecision(
            context_id=context.context_id,
            world_id=context.world_id,
            targets=targets,
            budget=CognitiveBudget(total=total, allocation=()),
            total_priority=sum(target.priority for target in targets),
        )

    total_priority = sum(target.priority for target in targets)
    if total_priority == 0:
        return AttentionDecision(
            context_id=context.context_id,
            world_id=context.world_id,
            targets=targets,
            budget=CognitiveBudget(total=total, allocation=()),
            total_priority=0,
        )

    shares: list[tuple[str, int]] = []
    remaining = total
    for target in targets:
        share = (target.priority * total) // total_priority
        shares.append((target.target_id, share))
        remaining -= share

    # Deterministic remainder: highest-priority targets first, id tie-break.
    index = 0
    while remaining > 0 and index < len(targets):
        target_id, share = shares[index]
        shares[index] = (target_id, share + 1)
        remaining -= 1
        index += 1

    return AttentionDecision(
        context_id=context.context_id,
        world_id=context.world_id,
        targets=targets,
        budget=CognitiveBudget(total=total, allocation=tuple(shares)),
        total_priority=total_priority,
    )


def run_attention_cycle(
    world: ChronosWorld,
    *,
    interaction: InteractionState | None = None,
    objective: str = "",
    active_investigation: str = "",
    requested_nouns: tuple[str, ...] = (),
    budget: int = 100,
) -> AttentionDecision:
    """The executive function: one complete attention cycle.

    Build the context from the canonical world, select deterministic targets,
    and allocate the finite budget. Deterministic: identical inputs produce
    identical decisions, and reasoning follows the returned order.
    """
    context = build_attention_context(
        world,
        interaction=interaction,
        objective=objective,
        active_investigation=active_investigation,
        requested_nouns=requested_nouns,
    )
    targets = attention_targets(world, context)
    return allocate_budget(context, targets, total=budget)
