"""Answer readiness packets — evidence-grounded gate for answer generation.

ERIE-010 prepares a deterministic answer-readiness packet from a retrieval
understanding seed.  The packet tells an answer layer whether it may proceed
to generate a response, and provides the traceable evidence ingredients and
blockers that justify the decision.

This module does not generate final answers.  It does not mutate the seed or
any source object.  All IDs are deterministic.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from operator import attrgetter
from typing import Any

from erie.target.retrieval.identity import (
    ARBLK_PREFIX,
    ARING_PREFIX,
    ARPKT_PREFIX,
    canonical_blocker_id,
    canonical_ingredient_id,
    canonical_packet_id,
)
from erie.target.retrieval.seed import (
    RetrievalCriterionSeed,
    RetrievalEvidenceSeed,
    RetrievalUnderstandingSeed,
    SeedTrace,
)
from erie.target.retrieval.semantics import (
    SufficiencyState,
    criterion_effectively_satisfied,
    required_or_blocking,
    required_temporal,
)
from erie.target.retrieval.understanding import UnderstandingNextAction

__all__ = [
    "ARBLK_PREFIX",
    "ARING_PREFIX",
    "ARPKT_PREFIX",
    "AnswerBlocker",
    "AnswerIngredient",
    "AnswerReadinessPacket",
    "AnswerReadinessState",
    "answer_readiness_packet_from_record",
    "answer_readiness_packet_to_record",
    "build_answer_readiness_packet",
    "canonical_blocker_id",
    "canonical_ingredient_id",
    "canonical_packet_id",
]


class AnswerReadinessState(StrEnum):
    """Whether an answer layer may proceed to generate a response."""

    READY = "ready"
    NOT_READY = "not_ready"
    BLOCKED_CONTRADICTION = "blocked_contradiction"
    BLOCKED_STALE = "blocked_stale"
    BLOCKED_AMBIGUOUS = "blocked_ambiguous"
    BLOCKED_MISSING_DISCRIMINATOR = "blocked_missing_discriminator"
    BLOCKED_INSUFFICIENT_EVIDENCE = "blocked_insufficient_evidence"
    NO_ACTION = "no_action"


@dataclass(frozen=True)
class AnswerIngredient:
    """A structured answer component grounded in evidence traces.

    This is not prose.  It is a metadata-derived signal that a later answer
    generator may consume to construct a response.  No raw candidate content
    is included.
    """

    ingredient_id: str
    criterion_id: str
    criterion_description: str
    criterion_kind: str
    required: bool
    evidence_candidate_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    source_references: tuple[str, ...]
    trace_references: tuple[str, ...]
    sufficiency_state: SufficiencyState
    summary: str


@dataclass(frozen=True)
class AnswerBlocker:
    """A deterministic explanation of why an answer must not be generated.

    Each blocker identifies the affected criteria, evidence, bindings, and
    traces.  Multiple blockers may be present; the readiness state reflects
    the dominant one.
    """

    blocker_id: str
    blocker_state: AnswerReadinessState
    affected_criterion_ids: tuple[str, ...]
    evidence_candidate_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    source_references: tuple[str, ...]
    trace_references: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class AnswerReadinessPacket:
    """Evidence-grounded gate between ERIE's investigation and answer layers.

    The packet is deterministic, compact, and serializable.  It does not
    carry raw candidate content.  It does not generate the final answer.
    """

    packet_id: str
    seed_id: str
    target_id: str
    target_objective: str
    understanding_report_id: str
    next_action: UnderstandingNextAction
    reason: str
    readiness_state: AnswerReadinessState
    answer_ingredients: tuple[AnswerIngredient, ...]
    blockers: tuple[AnswerBlocker, ...]
    required_trace_ids: tuple[str, ...]
    required_source_references: tuple[str, ...]
    satisfied_criterion_ids: tuple[str, ...]
    unresolved_criterion_ids: tuple[str, ...]


# ─── trace / source helpers ─────────────────────────────────────────────


def _candidate_lookup(
    seed: RetrievalUnderstandingSeed,
) -> dict[str, RetrievalEvidenceSeed]:
    """Map candidate_id -> evidence_seed for quick lookup."""
    return {es.candidate_id: es for es in seed.evidence_seeds}


def _source_refs_for_candidates(
    seed: RetrievalUnderstandingSeed,
    candidate_ids: tuple[str, ...],
) -> tuple[str, ...]:
    """Return sorted, de-duplicated source references for the given candidates."""
    es_map = _candidate_lookup(seed)
    refs = [
        es_map[cid].source_reference
        for cid in candidate_ids
        if cid in es_map
    ]
    return tuple(sorted(set(refs)))


def _trace_values(trace: SeedTrace) -> tuple[str, ...]:
    """Return non-empty, sorted trace reference values from a SeedTrace."""
    return tuple(
        sorted(
            v
            for v in (
                trace.target_id,
                trace.criterion_id,
                trace.plan_id,
                trace.step_id,
                trace.run_id,
                trace.candidate_id,
                trace.binding_id,
                trace.sufficiency_id,
                trace.understanding_report_id,
            )
            if v
        )
    )


# ─── blocker detection ──────────────────────────────────────────────────


def _seed_state_lookups(
    seed: RetrievalUnderstandingSeed,
) -> tuple[
    dict[str, SufficiencyState],
    dict[str, tuple[str, ...]],
]:
    """State-by-id and alternative-group member lookups for a seed."""
    state_by_id = {
        cs.criterion_id: cs.sufficiency_state
        for cs in seed.criterion_seeds
    }
    members: dict[str, list[str]] = {}
    for cs in seed.criterion_seeds:
        if cs.alternative_group:
            members.setdefault(
                cs.alternative_group, []
            ).append(cs.criterion_id)
    group_members = {
        group: tuple(ids) for group, ids in members.items()
    }
    return state_by_id, group_members


def _find_blocker_criteria(
    seed: RetrievalUnderstandingSeed,
    state: SufficiencyState,
    required_check: bool,
    state_by_id: dict[str, SufficiencyState],
    group_members: dict[str, tuple[str, ...]],
) -> tuple[RetrievalCriterionSeed, ...]:
    """Find criteria in *state* that are not group-satisfied.

    When *required_check* is ``True``, only required/blocking criteria are
    considered — for STALE this additionally requires TEMPORAL kind.
    Unresolved optional criteria are refinement gaps, never blockers.
    """
    results: list[RetrievalCriterionSeed] = []
    for cs in seed.criterion_seeds:
        if criterion_effectively_satisfied(
            cs.criterion_id,
            cs.alternative_group,
            state_by_id,
            group_members.get(cs.alternative_group, ()),
        ):
            continue
        if cs.sufficiency_state != state:
            continue
        if required_check:
            if state == SufficiencyState.STALE:
                if not required_temporal(cs.required, cs.criterion_kind):
                    continue
            elif not required_or_blocking(cs.required, cs.blocking):
                continue
        results.append(cs)
    return tuple(sorted(results, key=attrgetter("criterion_id")))


def _find_all_blockers(
    seed: RetrievalUnderstandingSeed,
) -> dict[AnswerReadinessState, tuple[RetrievalCriterionSeed, ...]]:
    """Find all blocker criteria for each blocker type, group-aware."""
    state_by_id, group_members = _seed_state_lookups(seed)
    return {
        AnswerReadinessState.BLOCKED_CONTRADICTION: _find_blocker_criteria(
            seed, SufficiencyState.CONTRADICTORY, required_check=True,
            state_by_id=state_by_id, group_members=group_members,
        ),
        AnswerReadinessState.BLOCKED_STALE: _find_blocker_criteria(
            seed, SufficiencyState.STALE, required_check=True,
            state_by_id=state_by_id, group_members=group_members,
        ),
        AnswerReadinessState.BLOCKED_AMBIGUOUS: _find_blocker_criteria(
            seed, SufficiencyState.AMBIGUOUS, required_check=True,
            state_by_id=state_by_id, group_members=group_members,
        ),
        AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR: _find_blocker_criteria(
            seed, SufficiencyState.MISSING_DISCRIMINATOR, required_check=True,
            state_by_id=state_by_id, group_members=group_members,
        ),
        AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE: _find_blocker_criteria(
            seed, SufficiencyState.INSUFFICIENT, required_check=True,
            state_by_id=state_by_id, group_members=group_members,
        ),
    }


# ─── readiness determination ────────────────────────────────────────────


def _determine_readiness(
    seed: RetrievalUnderstandingSeed,
) -> AnswerReadinessState:
    """Determine the readiness state following the priority order.

    Priority:
      1. BLOCKED_CONTRADICTION
      2. BLOCKED_STALE
      3. BLOCKED_AMBIGUOUS
      4. BLOCKED_MISSING_DISCRIMINATOR
      5. BLOCKED_INSUFFICIENT_EVIDENCE
      6. READY
      7. NO_ACTION
      8. NOT_READY
    """
    blockers_map = _find_all_blockers(seed)

    for state in (
        AnswerReadinessState.BLOCKED_CONTRADICTION,
        AnswerReadinessState.BLOCKED_STALE,
        AnswerReadinessState.BLOCKED_AMBIGUOUS,
        AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR,
        AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE,
    ):
        if blockers_map[state]:
            return state

    if seed.next_action == UnderstandingNextAction.ANSWER_READY:
        return AnswerReadinessState.READY

    if seed.next_action == UnderstandingNextAction.NO_ACTION:
        return AnswerReadinessState.NO_ACTION

    return AnswerReadinessState.NOT_READY


# ─── ingredient / blocker construction ──────────────────────────────────


def _build_ingredient(
    seed: RetrievalUnderstandingSeed,
    cs: RetrievalCriterionSeed,
) -> AnswerIngredient:
    """Construct an AnswerIngredient from a sufficient criterion seed."""
    return AnswerIngredient(
        ingredient_id=canonical_ingredient_id(cs.criterion_id, seed.seed_id),
        criterion_id=cs.criterion_id,
        criterion_description=cs.criterion_description,
        criterion_kind=cs.criterion_kind,
        required=cs.required,
        evidence_candidate_ids=cs.evidence_candidate_ids,
        binding_ids=cs.binding_ids,
        source_references=_source_refs_for_candidates(
            seed, cs.evidence_candidate_ids
        ),
        trace_references=_trace_values(cs.trace),
        sufficiency_state=cs.sufficiency_state,
        summary=cs.summary,
    )


def _build_blocker(
    seed: RetrievalUnderstandingSeed,
    blocker_state: AnswerReadinessState,
    affected: tuple[RetrievalCriterionSeed, ...],
) -> AnswerBlocker:
    """Construct an AnswerBlocker from affected criterion seeds."""
    es_map = _candidate_lookup(seed)

    all_candidate_ids: set[str] = set()
    all_binding_ids: set[str] = set()
    all_source_refs: set[str] = set()
    all_trace_refs: set[str] = set()
    all_missing: set[str] = set()
    reasons: list[str] = []

    for cs in affected:
        all_candidate_ids.update(cs.evidence_candidate_ids)
        all_binding_ids.update(cs.binding_ids)
        all_source_refs.update(
            _source_refs_for_candidates(seed, cs.evidence_candidate_ids)
        )
        all_trace_refs.update(_trace_values(cs.trace))
        all_missing.update(cs.missing_evidence)
        if cs.unresolved_reason:
            reasons.append(cs.unresolved_reason)
        # Also pull trace values from evidence seeds for these candidates
        for cid in cs.evidence_candidate_ids:
            es = es_map.get(cid)
            if es is not None:
                all_trace_refs.update(_trace_values(es.trace))

    affected_ids = tuple(sorted(cs.criterion_id for cs in affected))
    if reasons:
        reason = "; ".join(sorted(reasons))
    else:
        reason = f"{blocker_state.value} on criterion(s): {', '.join(affected_ids)}"

    return AnswerBlocker(
        blocker_id=canonical_blocker_id(
            blocker_state.value, seed.seed_id, affected_ids
        ),
        blocker_state=blocker_state,
        affected_criterion_ids=affected_ids,
        evidence_candidate_ids=tuple(sorted(all_candidate_ids)),
        binding_ids=tuple(sorted(all_binding_ids)),
        source_references=tuple(sorted(all_source_refs)),
        trace_references=tuple(sorted(all_trace_refs)),
        missing_evidence=tuple(sorted(all_missing)),
        reason=reason,
    )


def _build_blockers(
    seed: RetrievalUnderstandingSeed,
) -> tuple[AnswerBlocker, ...]:
    """Build blockers for all applicable blocker types."""
    blockers_map = _find_all_blockers(seed)
    result: list[AnswerBlocker] = []
    for state in (
        AnswerReadinessState.BLOCKED_CONTRADICTION,
        AnswerReadinessState.BLOCKED_STALE,
        AnswerReadinessState.BLOCKED_AMBIGUOUS,
        AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR,
        AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE,
    ):
        affected = blockers_map[state]
        if affected:
            result.append(_build_blocker(seed, state, affected))
    return tuple(result)


def _build_ingredients(
    seed: RetrievalUnderstandingSeed,
) -> tuple[AnswerIngredient, ...]:
    """Build ingredients from sufficient criteria.

    A SUFFICIENT criterion always satisfies its own alternative group, so
    no separate group-satisfaction gate is needed here.
    """
    results: list[AnswerIngredient] = []
    for cs in seed.criterion_seeds:
        if cs.sufficiency_state != SufficiencyState.SUFFICIENT:
            continue
        results.append(_build_ingredient(seed, cs))
    return tuple(sorted(results, key=attrgetter("criterion_id")))


def _all_required_source_refs(
    seed: RetrievalUnderstandingSeed,
) -> tuple[str, ...]:
    """All source references from bound evidence seeds."""
    refs = [
        es.source_reference
        for es in seed.evidence_seeds
        if es.criterion_ids
    ]
    return tuple(sorted(set(refs)))


def _all_required_trace_ids(
    seed: RetrievalUnderstandingSeed,
) -> tuple[str, ...]:
    """All non-empty trace reference values from bound criterion/evidence seeds."""
    all_traces: set[str] = set()
    for cs in seed.criterion_seeds:
        all_traces.update(_trace_values(cs.trace))
    for es in seed.evidence_seeds:
        if not es.criterion_ids:
            continue
        all_traces.update(_trace_values(es.trace))
    return tuple(sorted(all_traces))


# ─── public entry point ─────────────────────────────────────────────────


def build_answer_readiness_packet(
    seed: RetrievalUnderstandingSeed,
) -> AnswerReadinessPacket:
    """Prepare an evidence-grounded answer readiness packet from a seed.

    The packet identifies whether an answer layer may proceed, the supported
    answer ingredients, the required trace IDs and source references, and any
    blockers that prevent answering.

    The packet does **not** mutate the seed or any nested object.  It does
    **not** generate the final answer.
    """
    if seed is None:
        raise ValueError(
            "Cannot build answer readiness packet from None."
        )

    readiness_state = _determine_readiness(seed)
    ingredients = _build_ingredients(seed)
    blockers = _build_blockers(seed)

    packet_id = canonical_packet_id(seed.seed_id, readiness_state.value)

    return AnswerReadinessPacket(
        packet_id=packet_id,
        seed_id=seed.seed_id,
        target_id=seed.target_id,
        target_objective=seed.target_objective,
        understanding_report_id=seed.understanding_report_id,
        next_action=seed.next_action,
        reason=seed.reason,
        readiness_state=readiness_state,
        answer_ingredients=ingredients,
        blockers=blockers,
        required_trace_ids=_all_required_trace_ids(seed),
        required_source_references=_all_required_source_refs(seed),
        satisfied_criterion_ids=seed.satisfied_criterion_ids,
        unresolved_criterion_ids=seed.unresolved_criterion_ids,
    )


# ─── serialization ──────────────────────────────────────────────────────


def _string_list(
    record: Mapping[str, object], name: str
) -> tuple[str, ...]:
    """Extract a tuple of strings from a record field."""
    value = record.get(name)
    if not isinstance(value, list):
        raise ValueError(f"packet record {name} must be a list of strings.")
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"packet record {name} must contain only strings.")
    return tuple(value)


def _required_item_string(
    record: Mapping[str, object], name: str
) -> str:
    """A required string field inside a nested list-item record.

    Ingredient and blocker fields are epistemic content: an absent value
    is malformed history, never a silent default (OCME 015).
    """
    value = record.get(name)
    if not isinstance(value, str):
        raise ValueError(f"packet item {name} must be a string.")
    return value

def _required_item_bool(
    record: Mapping[str, object], name: str
) -> bool:
    """Extract a required boolean without truthiness coercion."""
    value = record.get(name)
    if not isinstance(value, bool):
        raise ValueError(f"packet item {name} must be a boolean.")
    return value


def answer_readiness_packet_to_record(
    packet: AnswerReadinessPacket,
) -> dict[str, Any]:
    """Serialize an AnswerReadinessPacket into a deterministic record."""
    if not isinstance(packet, AnswerReadinessPacket):
        raise ValueError(
            "answer_readiness_packet_to_record requires an AnswerReadinessPacket."
        )
    return {
        "packet_id": packet.packet_id,
        "seed_id": packet.seed_id,
        "target_id": packet.target_id,
        "target_objective": packet.target_objective,
        "understanding_report_id": packet.understanding_report_id,
        "next_action": packet.next_action.value,
        "reason": packet.reason,
        "readiness_state": packet.readiness_state.value,
        "answer_ingredients": [
            {
                "ingredient_id": ing.ingredient_id,
                "criterion_id": ing.criterion_id,
                "criterion_description": ing.criterion_description,
                "criterion_kind": ing.criterion_kind,
                "required": ing.required,
                "evidence_candidate_ids": list(ing.evidence_candidate_ids),
                "binding_ids": list(ing.binding_ids),
                "source_references": list(ing.source_references),
                "trace_references": list(ing.trace_references),
                "sufficiency_state": ing.sufficiency_state.value,
                "summary": ing.summary,
            }
            for ing in packet.answer_ingredients
        ],
        "blockers": [
            {
                "blocker_id": blk.blocker_id,
                "blocker_state": blk.blocker_state.value,
                "affected_criterion_ids": list(blk.affected_criterion_ids),
                "evidence_candidate_ids": list(blk.evidence_candidate_ids),
                "binding_ids": list(blk.binding_ids),
                "source_references": list(blk.source_references),
                "trace_references": list(blk.trace_references),
                "missing_evidence": list(blk.missing_evidence),
                "reason": blk.reason,
            }
            for blk in packet.blockers
        ],
        "required_trace_ids": list(packet.required_trace_ids),
        "required_source_references": list(
            packet.required_source_references
        ),
        "satisfied_criterion_ids": list(packet.satisfied_criterion_ids),
        "unresolved_criterion_ids": list(packet.unresolved_criterion_ids),
    }


def answer_readiness_packet_from_record(
    record: Mapping[str, object],
) -> AnswerReadinessPacket:
    """Rebuild an AnswerReadinessPacket from a persisted record."""
    if not isinstance(record, Mapping):
        raise ValueError("a readiness packet record must be an object.")

    ingredients_data = record.get("answer_ingredients", [])
    if not isinstance(ingredients_data, list):
        raise ValueError("answer_ingredients must be a list.")

    ingredients: list[AnswerIngredient] = []
    for item in ingredients_data:
        if not isinstance(item, Mapping):
            raise ValueError("each answer ingredient must be an object.")
        ingredients.append(
            AnswerIngredient(
                ingredient_id=_required_item_string(item, "ingredient_id"),
                criterion_id=_required_item_string(item, "criterion_id"),
                criterion_description=_required_item_string(
                    item, "criterion_description"
                ),
                criterion_kind=_required_item_string(item, "criterion_kind"),
                required=_required_item_bool(item, "required"),
                evidence_candidate_ids=_string_list(
                    item, "evidence_candidate_ids"
                ),
                binding_ids=_string_list(item, "binding_ids"),
                source_references=_string_list(
                    item, "source_references"
                ),
                trace_references=_string_list(
                    item, "trace_references"
                ),
                sufficiency_state=SufficiencyState(
                    _required_item_string(item, "sufficiency_state")
                ),
                summary=_required_item_string(item, "summary"),
            )
        )

    blockers_data = record.get("blockers", [])
    if not isinstance(blockers_data, list):
        raise ValueError("blockers must be a list.")

    blockers: list[AnswerBlocker] = []
    for item in blockers_data:
        if not isinstance(item, Mapping):
            raise ValueError("each blocker must be an object.")
        blockers.append(
            AnswerBlocker(
                blocker_id=_required_item_string(item, "blocker_id"),
                blocker_state=AnswerReadinessState(
                    _required_item_string(item, "blocker_state")
                ),
                affected_criterion_ids=_string_list(
                    item, "affected_criterion_ids"
                ),
                evidence_candidate_ids=_string_list(
                    item, "evidence_candidate_ids"
                ),
                binding_ids=_string_list(item, "binding_ids"),
                source_references=_string_list(
                    item, "source_references"
                ),
                trace_references=_string_list(
                    item, "trace_references"
                ),
                missing_evidence=_string_list(
                    item, "missing_evidence"
                ),
                reason=_required_item_string(item, "reason"),
            )
        )

    def required(name: str) -> str:
        value = record.get(name)
        if not isinstance(value, str):
            raise ValueError(f"packet record {name} must be a string.")
        return value

    next_action_value = record.get("next_action")
    if not isinstance(next_action_value, str):
        raise ValueError("packet record next_action must be a string.")
    readiness_state_value = record.get("readiness_state")
    if not isinstance(readiness_state_value, str):
        raise ValueError("packet record readiness_state must be a string.")

    return AnswerReadinessPacket(
        packet_id=required("packet_id"),
        seed_id=required("seed_id"),
        target_id=required("target_id"),
        target_objective=required("target_objective"),
        understanding_report_id=required("understanding_report_id"),
        # Epistemic fields are never defaulted: a persisted packet without
        # its next action or readiness state is malformed history (OCME 015).
        next_action=UnderstandingNextAction(next_action_value),
        reason=required("reason"),
        readiness_state=AnswerReadinessState(readiness_state_value),
        answer_ingredients=tuple(ingredients),
        blockers=tuple(blockers),
        required_trace_ids=_string_list(record, "required_trace_ids"),
        required_source_references=_string_list(
            record, "required_source_references"
        ),
        satisfied_criterion_ids=_string_list(
            record, "satisfied_criterion_ids"
        ),
        unresolved_criterion_ids=_string_list(
            record, "unresolved_criterion_ids"
        ),
    )
