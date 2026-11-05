"""Claim lifecycle orchestration.

Wires identity, confidence, transitions, revisions and validation into a
cohesive create/update lifecycle — preserving SHERLOCK semantics
(claimEngine.js:49-105 createClaim, 111-158 updateClaim, 264-312 confidence).

This is engine logic only: no persistence (adapters implement ClaimRepository),
no UI. (OCME-008 §Explicitly Preserve / Do Not Copy.)
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from typing import Any

from erie.claims.confidence import (
    claim_confidence,
    clamp_confidence,
)
from erie.claims.identity import claim_id
from erie.claims.models import (
    Claim,
    ClaimRevision,
    ClaimStatus,
    ConfidenceFactors,
    RevisionType,
    confidence_to_status,
)
from erie.claims.revisions import (
    classify_revision_type,
    create_base_revision,
)
from erie.claims.transitions import can_transition
from erie.claims.validation import MIN_STATEMENT_LENGTH, validate_claim


def make_claim(
    statement: str,
    confidence: float | None = None,
    domain: str = "overall",
    evidence_ids: tuple[str, ...] = (),
    finding_ids: tuple[str, ...] = (),
    questions: tuple[str, ...] = (),
    specialists: tuple[str, ...] = (),
    metadata: dict[str, Any] | None = None,
    *,
    evidence_weights: dict[str, float] | None = None,
) -> tuple[Claim, ConfidenceFactors]:
    """Create a new claim with deterministic id, clamped confidence and derived status.

    Mirrors ``claimEngine.js:49-86`` (createClaim): statement must be >= 10 chars,
    confidence clamped to [0,1], status derived from confidence, revision_count=1,
    current_revision=created.
    """
    if not statement or len(statement) < MIN_STATEMENT_LENGTH:
        raise ValueError(
            "Claim statement must be at least "
            f"{MIN_STATEMENT_LENGTH} characters."
        )

    cid = claim_id(statement)

    # Confidence authority: evidence-derived (formula) > externally supplied >
    # SHERLOCK's createClaim default of 0.5 (claimEngine.js:73,76-78).
    if evidence_weights or evidence_ids or finding_ids or specialists:
        score, status, factors = claim_confidence(
            evidence_ids=tuple(evidence_ids),
            finding_ids=tuple(finding_ids),
            specialists=tuple(specialists),
            contradiction_count=0,
            evidence_weights=evidence_weights,
        )
        used_confidence = clamp_confidence(score)
        used_status = status
    else:
        used_confidence = (
            clamp_confidence(confidence) if confidence is not None else 0.5
        )
        used_status = confidence_to_status(used_confidence)
        factors = _unit_factors(used_confidence)

    claim = Claim(
        claim_id=cid,
        statement=statement.strip(),
        confidence=used_confidence,
        status=used_status,
        domain=domain,
        evidence_ids=tuple(evidence_ids),
        finding_ids=tuple(finding_ids),
        questions=tuple(questions),
        specialists=tuple(specialists),
        metadata=deepcopy(metadata or {}),
        revision_count=1,
        current_revision=RevisionType.CREATED,
    )
    validation = validate_claim(claim)
    if not validation.valid:
        raise ValueError("; ".join(i.message for i in validation.issues))

    return claim, factors


def _unit_factors(confidence: float) -> ConfidenceFactors:
    """Factors for an externally-supplied confidence (no evidence weight pool).

    When confidence is supplied directly, evidence_weight is the supplied
    confidence and there are no corroboration/diversity/contradiction
    contributions.
    """
    return ConfidenceFactors(
        evidence_weight=round(confidence, 2),
        corroboration=0.0,
        source_diversity=0.0,
        contradiction_penalty=0.0,
        base_score=round(confidence, 2),
        score=round(confidence, 2),
    )


def update_claim(
    claim: Claim,
    prior: ClaimRevision | None,
    *,
    confidence: float | None = None,
    status: ClaimStatus | None = None,
    evidence_ids: tuple[str, ...] | None = None,
    finding_ids: tuple[str, ...] | None = None,
    questions: tuple[str, ...] | None = None,
    specialists: tuple[str, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    retired: bool = False,
    merge_into: str | None = None,
    evidence_weights: dict[str, float] | None = None,
) -> tuple[Claim, ClaimRevision, bool]:
    """Apply an update to a claim, returning the new claim and its revision.

    Mirrors ``claimEngine.js:111-158`` (updateClaim): increments revision_count,
    classifies the revision type per the rules, recomputes status when
    confidence changes, records previous_confidence/previous_status.

    Confidence authority: evidence-derived (formula) > externally supplied >
    inherited. Status is derived from confidence unless explicitly passed
    (claimEngine.js:73).

    Returns ``(updated_claim, revision, already_existed)`` where
    ``already_existed`` is always False on update (updates always advance).
    """
    new_evidence_ids = (
        tuple(evidence_ids) if evidence_ids is not None else claim.evidence_ids
    )
    new_finding_ids = (
        tuple(finding_ids) if finding_ids is not None else claim.finding_ids
    )
    new_specialists = (
        tuple(specialists) if specialists is not None else claim.specialists
    )
    new_questions = tuple(questions) if questions is not None else claim.questions

    evidence_supplied = bool(
        evidence_weights or evidence_ids is not None or finding_ids is not None
        or specialists is not None
    )

    # Compute the new confidence + status.
    if evidence_supplied:
        score, derived_status, factors = claim_confidence(
            evidence_ids=new_evidence_ids,
            finding_ids=new_finding_ids,
            specialists=new_specialists,
            contradiction_count=0,
            evidence_weights=evidence_weights,
        )
        new_confidence = clamp_confidence(score)
        new_confidence = new_confidence if new_confidence is not None else 0.5
        new_status = derived_status
    else:
        new_confidence = (
            clamp_confidence(confidence) if confidence is not None else claim.confidence
        )
        new_status = (
            confidence_to_status(new_confidence)
            if confidence is not None
            else (status if status is not None else claim.status)
        )

    confidence_changed = confidence is not None or evidence_supplied
    confidence_decreased = confidence_changed and new_confidence < claim.confidence

    new_revision_type = classify_revision_type(
        retired=retired,
        merge_into=merge_into,
        confidence_changed=confidence_changed,
        confidence_decreased=confidence_decreased,
    )

    base = prior if prior is not None else create_base_revision(claim)
    next_revision = base.revision + 1

    revision = ClaimRevision(
        revision=next_revision,
        revision_type=new_revision_type,
        statement=claim.statement,
        confidence=new_confidence,
        status=new_status,
        evidence_ids=new_evidence_ids if evidence_ids is not None else claim.evidence_ids,
        finding_ids=new_finding_ids if finding_ids is not None else claim.finding_ids,
        questions=new_questions if questions is not None else claim.questions,
        previous_confidence=claim.confidence,
        previous_status=claim.status,
        created_at=datetime.now(),
    )

    updated = Claim(
        claim_id=claim.claim_id,
        statement=claim.statement,
        confidence=new_confidence,
        status=new_status,
        domain=claim.domain,
        evidence_ids=revision.evidence_ids,
        finding_ids=revision.finding_ids,
        questions=revision.questions,
        specialists=new_specialists,
        metadata=deepcopy(metadata if metadata is not None else dict(claim.metadata)),
        revision_count=next_revision,
        current_revision=new_revision_type,
        created_at=claim.created_at,
    )

    validation = validate_claim(updated)
    if not validation.valid:
        raise ValueError("; ".join(i.message for i in validation.issues))

    return updated, revision, False


def transition_claim_status(
    claim: Claim, target: ClaimStatus
) -> Claim:
    """Return a new claim with status transitioned, validating the transition.

    Raises :class:`TransitionError` for illegal transitions.
    (OCME-008 §State Transitions — centralized rule.)
    """
    if not isinstance(claim.status, ClaimStatus):
        raise ValueError("claim.status must be a ClaimStatus value.")
    if not isinstance(target, ClaimStatus):
        raise ValueError("target must be a ClaimStatus value.")
    if not can_transition(claim.status, target):
        from erie.claims.transitions import TransitionError as _TE

        raise _TE(claim.status, target)
    return replace(claim, status=target)


__all__ = [
    "make_claim",
    "update_claim",
    "transition_claim_status",
]
