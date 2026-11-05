"""Composite claim confidence, preserved from SHERLOCK.

Formula (claimEngine.js:264-312)::

    base = avgEvidenceWeight*0.5 + corroboration*0.3 + sourceDiversity*0.2
    score = round2(clamp(base - contradictionPenalty, 0.05, 0.98))

  corroboration      = min(sourceCount / 5, 1)
  sourceCount        = len(union(findings, evidence_ids))
  sourceDivity       = min(len(specialists) / 3, 1)
  contradictionPenalty = min(contradictionCount * 0.15, 0.45)
  avgEvidenceWeight  = mean(evidenceWeights[evidence_id])  or  0.5 if none

The function is pure and deterministic: identical inputs yield identical outputs
(KNOWLEDGE_AUDIT.md §A2; KNOWLEDGE_INVARIANTS.md §3).
"""

from __future__ import annotations

from collections.abc import Mapping
from math import isfinite

from erie.claims.models import ClaimStatus, ConfidenceFactors, confidence_to_status

#: Formula weights (claimEngine.js:295).
EVIDENCE_WEIGHT = 0.5
CORROBORATION_WEIGHT = 0.3
SOURCE_DIVERSITY_WEIGHT = 0.2

#: Caps (claimEngine.js:280-282,285-288,290-292).
CORROBORATION_CAP = 5
SOURCE_DIVERSITY_CAP = 3
CONTRADICTION_PENALTY_PER_EDGE = 0.15
CONTRADICTION_PENALTY_CAP = 0.45

#: Score bounds (claimEngine.js:296).
SCORE_FLOOR = 0.05
SCORE_CEIL = 0.98

#: Default evidence weight when no weights are supplied (claimEngine.js:276-278).
DEFAULT_EVIDENCE_WEIGHT = 0.5


def _round2(value: float) -> float:
    return round(value * 100) / 100


def compute_confidence_factors(
    evidence_ids: tuple[str, ...] = (),
    finding_ids: tuple[str, ...] = (),
    specialists: tuple[str, ...] = (),
    contradiction_count: int = 0,
    evidence_weights: Mapping[str, float] | None = None,
) -> ConfidenceFactors:
    """Compute the deterministic confidence factors and final score.

    Args:
        evidence_ids: evidence identifiers backing the claim.
        finding_ids: finding identifiers backing the claim.
        specialists: distinct specialists supporting the claim.
        contradiction_count: outgoing+incoming ``contradicts`` edges.
        evidence_weights: optional mapping of evidence_id -> weight in [0,1].
            Missing weights fall back to DEFAULT_EVIDENCE_WEIGHT.

    Returns:
        :class:`ConfidenceFactors` including the final 2-dp ``score``.
    """
    if (
        not isinstance(contradiction_count, int)
        or isinstance(contradiction_count, bool)
        or contradiction_count < 0
    ):
        raise ValueError("contradiction_count must be a non-negative integer.")
    weights = tuple(
        evidence_weights.get(eid) for eid in evidence_ids if evidence_weights
    ) if evidence_weights else ()
    # Missing weights contribute the default rather than being discarded.
    resolved = tuple(
        weight if weight is not None else DEFAULT_EVIDENCE_WEIGHT
        for weight in weights
    )
    for weight in resolved:
        if (
            isinstance(weight, bool)
            or not isinstance(weight, (int, float))
            or not isfinite(weight)
            or not 0.0 <= weight <= 1.0
        ):
            raise ValueError(
                f"evidence weights must be finite numbers in [0, 1], got {weight!r}."
            )
    avg_evidence_weight = (
        sum(resolved) / len(resolved) if resolved else DEFAULT_EVIDENCE_WEIGHT
    )

    source_count = len(set(evidence_ids) | set(finding_ids))
    corroboration = min(source_count / CORROBORATION_CAP, 1.0)
    source_diversity = min(len(specialists) / SOURCE_DIVERSITY_CAP, 1.0)
    contradiction_penalty = min(
        contradiction_count * CONTRADICTION_PENALTY_PER_EDGE,
        CONTRADICTION_PENALTY_CAP,
    )

    base = (
        avg_evidence_weight * EVIDENCE_WEIGHT
        + corroboration * CORROBORATION_WEIGHT
        + source_diversity * SOURCE_DIVERSITY_WEIGHT
    )
    score = _round2(max(SCORE_FLOOR, min(SCORE_CEIL, base - contradiction_penalty)))

    return ConfidenceFactors(
        evidence_weight=_round2(avg_evidence_weight),
        corroboration=_round2(corroboration),
        source_diversity=_round2(source_diversity),
        contradiction_penalty=_round2(contradiction_penalty),
        base_score=_round2(base),
        score=score,
    )


def claim_confidence(
    evidence_ids: tuple[str, ...] = (),
    finding_ids: tuple[str, ...] = (),
    specialists: tuple[str, ...] = (),
    contradiction_count: int = 0,
    evidence_weights: Mapping[str, float] | None = None,
) -> tuple[float, ClaimStatus, ConfidenceFactors]:
    """Compute confidence and its derived status.

    Returns ``(score, status, factors)`` (claimEngine.js:299-300,134-137).
    """
    factors = compute_confidence_factors(
        evidence_ids=evidence_ids,
        finding_ids=finding_ids,
        specialists=specialists,
        contradiction_count=contradiction_count,
        evidence_weights=evidence_weights,
    )
    status = confidence_to_status(factors.score)
    return factors.score, status, factors


def clamp_confidence(value: float | None) -> float:
    """Clamp a confidence to [0, 1] (claimEngine.js:74).

    A ``None`` value (no confidence supplied) defaults to SHERLOCK's
    createClaim default of ``0.5`` (claimEngine.js:73).
    """
    if value is None:
        return 0.5
    if isinstance(value, bool):
        raise ValueError("confidence must be a finite number in [0, 1].")
    numeric_value = float(value)
    if not isfinite(numeric_value):
        raise ValueError("confidence must be finite.")
    return max(0.0, min(1.0, numeric_value))
