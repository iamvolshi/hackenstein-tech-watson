"""Supported answer draft construction — gated by answer readiness.

ERIE-011 builds deterministic supported answer drafts from readiness packets.
The draft is evidence-grounded: it only uses supported ingredients from a
`READY` packet.  When the packet is blocked or not ready, the draft is a
structured cannot-answer object.

This module does not generate final prose, does not invoke a language model,
and does not mutate the packet or any source object.  All IDs are
deterministic.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from operator import attrgetter
from typing import Any

from erie.target.retrieval.identity import (
    SADFT_PREFIX,
    SAFRG_PREFIX,
    SAREA_PREFIX,
    canonical_draft_id,
    canonical_fragment_id,
    canonical_reason_id,
)
from erie.target.retrieval.readiness import (
    AnswerBlocker,
    AnswerIngredient,
    AnswerReadinessPacket,
    AnswerReadinessState,
)

__all__ = [
    "SADFT_PREFIX",
    "SAREA_PREFIX",
    "SAFRG_PREFIX",
    "CannotAnswerReason",
    "SupportedAnswerDraft",
    "SupportedAnswerDraftState",
    "SupportedAnswerFragment",
    "build_supported_answer_draft",
    "canonical_draft_id",
    "canonical_fragment_id",
    "canonical_reason_id",
]


class SupportedAnswerDraftState(StrEnum):
    """The draft result, derived from the readiness packet state."""

    DRAFT_READY = "draft_ready"
    CANNOT_ANSWER = "cannot_answer"
    BLOCKED_CONTRADICTION = "blocked_contradiction"
    BLOCKED_STALE = "blocked_stale"
    BLOCKED_AMBIGUOUS = "blocked_ambiguous"
    BLOCKED_MISSING_DISCRIMINATOR = "blocked_missing_discriminator"
    BLOCKED_INSUFFICIENT_EVIDENCE = "blocked_insufficient_evidence"
    NO_ACTION = "no_action"


@dataclass(frozen=True)
class SupportedAnswerFragment:
    """A deterministic, evidence-grounded answer component.

    Not prose — a structured component that a later answer generator
    may compose.  Text is metadata-derived, never raw candidate content.
    """

    fragment_id: str
    criterion_id: str
    criterion_kind: str
    ingredient_id: str
    evidence_candidate_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    source_references: tuple[str, ...]
    trace_references: tuple[str, ...]
    text: str
    role: str = "ingredient"


@dataclass(frozen=True)
class CannotAnswerReason:
    """A deterministic reason why an answer must not be generated."""

    reason_id: str
    draft_state: SupportedAnswerDraftState
    blocker_ids: tuple[str, ...]
    affected_criterion_ids: tuple[str, ...]
    evidence_candidate_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    source_references: tuple[str, ...]
    trace_references: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class SupportedAnswerDraft:
    """Evidence-grounded draft produced by the readiness layer.

    This is the gate object between ERIE's investigation substrate and any
    future user-facing response layer.  It does not contain final prose.
    """

    draft_id: str
    packet_id: str
    seed_id: str
    target_id: str
    understanding_report_id: str
    state: SupportedAnswerDraftState
    fragments: tuple[SupportedAnswerFragment, ...]
    cannot_answer_reasons: tuple[CannotAnswerReason, ...]
    required_trace_ids: tuple[str, ...]
    required_source_references: tuple[str, ...]
    satisfied_criterion_ids: tuple[str, ...]
    blocked_criterion_ids: tuple[str, ...]
    reason: str


# ─── state mapping ──────────────────────────────────────────────────────


_READINESS_TO_DRAFT: dict[AnswerReadinessState, SupportedAnswerDraftState] = {
    AnswerReadinessState.READY: SupportedAnswerDraftState.DRAFT_READY,
    AnswerReadinessState.NOT_READY: SupportedAnswerDraftState.CANNOT_ANSWER,
    AnswerReadinessState.BLOCKED_CONTRADICTION: SupportedAnswerDraftState.BLOCKED_CONTRADICTION,
    AnswerReadinessState.BLOCKED_STALE: SupportedAnswerDraftState.BLOCKED_STALE,
    AnswerReadinessState.BLOCKED_AMBIGUOUS: SupportedAnswerDraftState.BLOCKED_AMBIGUOUS,
    AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR: SupportedAnswerDraftState.BLOCKED_MISSING_DISCRIMINATOR,
    AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE: SupportedAnswerDraftState.BLOCKED_INSUFFICIENT_EVIDENCE,
    AnswerReadinessState.NO_ACTION: SupportedAnswerDraftState.NO_ACTION,
}


def _map_readiness_state(
    readiness_state: AnswerReadinessState,
) -> SupportedAnswerDraftState:
    """Map AnswerReadinessState to SupportedAnswerDraftState deterministically."""
    return _READINESS_TO_DRAFT[readiness_state]


# ─── fragment / reason construction ────────────────────────────────────


def _build_fragment(
    ingredient: AnswerIngredient,
    packet: AnswerReadinessPacket,
) -> SupportedAnswerFragment:
    """Project an AnswerIngredient into a SupportedAnswerFragment.

    The ``text`` field is the ingredient's ``summary`` — a metadata-derived,
    deterministic statement that is never raw candidate content.
    """
    return SupportedAnswerFragment(
        fragment_id=canonical_fragment_id(
            ingredient.ingredient_id, packet.packet_id
        ),
        criterion_id=ingredient.criterion_id,
        criterion_kind=ingredient.criterion_kind,
        ingredient_id=ingredient.ingredient_id,
        evidence_candidate_ids=ingredient.evidence_candidate_ids,
        binding_ids=ingredient.binding_ids,
        source_references=ingredient.source_references,
        trace_references=ingredient.trace_references,
        text=ingredient.summary,
        role="ingredient",
    )


def _build_reason(
    blocker: AnswerBlocker,
    packet: AnswerReadinessPacket,
    draft_state: SupportedAnswerDraftState,
) -> CannotAnswerReason:
    """Project an AnswerBlocker into a CannotAnswerReason."""
    all_cids: set[str] = set()
    all_bids: set[str] = set()
    all_source_refs: set[str] = set()
    all_trace_refs: set[str] = set()
    all_missing: set[str] = set()

    all_cids.update(blocker.affected_criterion_ids)
    all_bids.update(blocker.binding_ids)
    all_source_refs.update(blocker.source_references)
    all_trace_refs.update(blocker.trace_references)
    all_missing.update(blocker.missing_evidence)

    return CannotAnswerReason(
        reason_id=canonical_reason_id(
            blocker.blocker_id, packet.packet_id, draft_state.value
        ),
        draft_state=draft_state,
        blocker_ids=(blocker.blocker_id,),
        affected_criterion_ids=tuple(sorted(all_cids)),
        evidence_candidate_ids=blocker.evidence_candidate_ids,
        binding_ids=tuple(sorted(all_bids)),
        source_references=tuple(sorted(all_source_refs)),
        trace_references=tuple(sorted(all_trace_refs)),
        missing_evidence=tuple(sorted(all_missing)),
        reason=blocker.reason,
    )


# ─── public entry point ─────────────────────────────────────────────────


def build_supported_answer_draft(
    packet: AnswerReadinessPacket,
) -> SupportedAnswerDraft:
    """Build a supported answer draft from an answer readiness packet.

    The draft identifies whether answering may proceed (DRAFT_READY) or
    whether it is blocked with structured ``cannot_answer_reasons``.  It does
    not mutate the packet and does not generate final prose.
    """
    if packet is None:
        raise ValueError(
            "Cannot build supported answer draft from None."
        )

    draft_state = _map_readiness_state(packet.readiness_state)
    draft_id = canonical_draft_id(packet.packet_id, draft_state.value)

    fragments: list[SupportedAnswerFragment] = []
    reasons: list[CannotAnswerReason] = []

    if draft_state == SupportedAnswerDraftState.DRAFT_READY:
        for ingredient in sorted(
            packet.answer_ingredients, key=attrgetter("ingredient_id")
        ):
            fragments.append(_build_fragment(ingredient, packet))
    elif draft_state == SupportedAnswerDraftState.NO_ACTION:
        pass  # no fragments, no reasons
    else:
        for blocker in sorted(packet.blockers, key=attrgetter("blocker_id")):
            reasons.append(_build_reason(blocker, packet, draft_state))

    return SupportedAnswerDraft(
        draft_id=draft_id,
        packet_id=packet.packet_id,
        seed_id=packet.seed_id,
        target_id=packet.target_id,
        understanding_report_id=packet.understanding_report_id,
        state=draft_state,
        fragments=tuple(fragments),
        cannot_answer_reasons=tuple(reasons),
        required_trace_ids=packet.required_trace_ids,
        required_source_references=packet.required_source_references,
        satisfied_criterion_ids=packet.satisfied_criterion_ids,
        blocked_criterion_ids=packet.unresolved_criterion_ids,
        reason=packet.reason,
    )


# ─── serialization ──────────────────────────────────────────────────────


def _string_list(
    record: Mapping[str, object], name: str
) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list):
        raise ValueError(f"draft record {name} must be a list of strings.")
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"draft record {name} must contain only strings.")
    return tuple(value)


def supported_answer_draft_to_record(
    draft: SupportedAnswerDraft,
) -> dict[str, Any]:
    """Serialize a SupportedAnswerDraft into a deterministic record."""
    if not isinstance(draft, SupportedAnswerDraft):
        raise ValueError(
            "supported_answer_draft_to_record requires a SupportedAnswerDraft."
        )
    return {
        "draft_id": draft.draft_id,
        "packet_id": draft.packet_id,
        "seed_id": draft.seed_id,
        "target_id": draft.target_id,
        "understanding_report_id": draft.understanding_report_id,
        "state": draft.state.value,
        "fragments": [
            {
                "fragment_id": frag.fragment_id,
                "criterion_id": frag.criterion_id,
                "criterion_kind": frag.criterion_kind,
                "ingredient_id": frag.ingredient_id,
                "evidence_candidate_ids": list(frag.evidence_candidate_ids),
                "binding_ids": list(frag.binding_ids),
                "source_references": list(frag.source_references),
                "trace_references": list(frag.trace_references),
                "text": frag.text,
                "role": frag.role,
            }
            for frag in draft.fragments
        ],
        "cannot_answer_reasons": [
            {
                "reason_id": r.reason_id,
                "draft_state": r.draft_state.value,
                "blocker_ids": list(r.blocker_ids),
                "affected_criterion_ids": list(r.affected_criterion_ids),
                "evidence_candidate_ids": list(r.evidence_candidate_ids),
                "binding_ids": list(r.binding_ids),
                "source_references": list(r.source_references),
                "trace_references": list(r.trace_references),
                "missing_evidence": list(r.missing_evidence),
                "reason": r.reason,
            }
            for r in draft.cannot_answer_reasons
        ],
        "required_trace_ids": list(draft.required_trace_ids),
        "required_source_references": list(draft.required_source_references),
        "satisfied_criterion_ids": list(draft.satisfied_criterion_ids),
        "blocked_criterion_ids": list(draft.blocked_criterion_ids),
        "reason": draft.reason,
    }


def supported_answer_draft_from_record(
    record: Mapping[str, object],
) -> SupportedAnswerDraft:
    """Rebuild a SupportedAnswerDraft from a persisted record."""
    if not isinstance(record, Mapping):
        raise ValueError("a supported answer draft record must be an object.")

    fragments_data = record.get("fragments", [])
    if not isinstance(fragments_data, list):
        raise ValueError("fragments must be a list.")

    fragments: list[SupportedAnswerFragment] = []
    for item in fragments_data:
        if not isinstance(item, Mapping):
            raise ValueError("each answer fragment must be an object.")
        fragments.append(
            SupportedAnswerFragment(
                fragment_id=str(item.get("fragment_id", "")),
                criterion_id=str(item.get("criterion_id", "")),
                criterion_kind=str(item.get("criterion_kind", "")),
                ingredient_id=str(item.get("ingredient_id", "")),
                evidence_candidate_ids=_string_list(
                    item, "evidence_candidate_ids"
                ),
                binding_ids=_string_list(item, "binding_ids"),
                source_references=_string_list(item, "source_references"),
                trace_references=_string_list(item, "trace_references"),
                text=str(item.get("text", "")),
                role=str(item.get("role", "ingredient")),
            )
        )

    reasons_data = record.get("cannot_answer_reasons", [])
    if not isinstance(reasons_data, list):
        raise ValueError("cannot_answer_reasons must be a list.")

    reasons: list[CannotAnswerReason] = []
    for item in reasons_data:
        if not isinstance(item, Mapping):
            raise ValueError("each cannot-answer reason must be an object.")
        reasons.append(
            CannotAnswerReason(
                reason_id=str(item.get("reason_id", "")),
                draft_state=SupportedAnswerDraftState(
                    str(
                        item.get(
                            "draft_state",
                            SupportedAnswerDraftState.CANNOT_ANSWER,
                        )
                    )
                ),
                blocker_ids=_string_list(item, "blocker_ids"),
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
                trace_references=_string_list(item, "trace_references"),
                missing_evidence=_string_list(item, "missing_evidence"),
                reason=str(item.get("reason", "")),
            )
        )

    return SupportedAnswerDraft(
        draft_id=str(record.get("draft_id", "")),
        packet_id=str(record.get("packet_id", "")),
        seed_id=str(record.get("seed_id", "")),
        target_id=str(record.get("target_id", "")),
        understanding_report_id=str(
            record.get("understanding_report_id", "")
        ),
        state=SupportedAnswerDraftState(
            str(record.get("state", SupportedAnswerDraftState.CANNOT_ANSWER))
        ),
        fragments=tuple(fragments),
        cannot_answer_reasons=tuple(reasons),
        required_trace_ids=_string_list(record, "required_trace_ids"),
        required_source_references=_string_list(
            record, "required_source_references"
        ),
        satisfied_criterion_ids=_string_list(
            record, "satisfied_criterion_ids"
        ),
        blocked_criterion_ids=_string_list(
            record, "blocked_criterion_ids"
        ),
        reason=str(record.get("reason", "")),
    )
