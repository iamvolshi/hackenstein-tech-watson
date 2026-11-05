"""Temporal confidence computation.

Confidence in temporal assignments, independent of chronology.

Mirrors SHERLOCK's confidence model (claimModel.js:55-62; claimEngine.js:
264-312) but scoped to temporal certainty: how sure we are that a
timestamp, interval, or ordering is correct — separate from the event's
epistemic confidence (handled by the claims domain).

The temporal confidence formula adapts the composite structure:
  - ``evidence_weight``: weight of evidence supporting this timestamp
    (defaults to 0.5 when no evidence — mirrors claimEngine.js:275-278).
  - ``authority``: L1/L2/L3 timestamp authority (INGESTION_GLOSSARY.md:62-67).
  - ``corroboration``: count of independent sources agreeing.
  - ``contradiction_penalty``: penalty for conflicting timestamps.

The engine never generates timestamps for identity. These computations
are confidence-only.
"""

from __future__ import annotations

from math import isfinite
from typing import Any

from erie.tempus.models import (
    TemporalConfidence,
    TimestampAuthority,
)

__all__ = [
    "compute_temporal_confidence",
    "confidence_factors",
    "TemporalConfidenceFactors",
    "TEMPORAL_CONFIDENCE_FLOOR",
    "TEMPORAL_CONFIDENCE_CEILING",
]

TEMPORAL_CONFIDENCE_FLOOR = 0.05
TEMPORAL_CONFIDENCE_CEILING = 0.98


class TemporalConfidenceFactors:
    """Explainable components of the temporal confidence score.

    Parallel to ``ConfidenceFactors`` in the claims domain
    (claimEngine.js:305-310).
    """

    __slots__ = (
        "authority_weight",
        "corroboration",
        "contradiction_penalty",
        "evidence_weight",
        "level",
        "method",
        "basis",
    )

    def __init__(
        self,
        authority_weight: float,
        corroboration: float,
        contradiction_penalty: float,
        evidence_weight: float,
        level: float,
        method: str = "composite",
        basis: str = "evidence",
    ) -> None:
        self.authority_weight = authority_weight
        self.corroboration = corroboration
        self.contradiction_penalty = contradiction_penalty
        self.evidence_weight = evidence_weight
        self.level = level
        self.method = method
        self.basis = basis


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _round2(value: float) -> float:
    return round(value, 2)


def compute_temporal_confidence(
    *,
    evidence_weight: float | None = None,
    authority: TimestampAuthority = TimestampAuthority.L1,
    corroboration_count: int = 0,
    contradiction_count: int = 0,
    evidence_count: int = 0,
) -> TemporalConfidence:
    """Compute a deterministic :class:`TemporalConfidence` score.

    Formula (adapted from claimEngine.js:264-299, scoped to temporal):

    ``level = round2(clamp(floor,
        authority_weight * 0.4 +
        min(0.5, evidence_weight or 0.5) * 0.3 +
        min(corroboration_count / 3, 1) * 0.3 -
        min(contradiction_count * 0.15, 0.3),
        ceiling))``

    - ``authority_weight``: L1=1.0, L2=0.6, L3=0.3 (L1 is most authoritative).
    - ``evidence_weight``: falls back to 0.5 when no evidence present.
    - ``corroboration``: independent sources agreeing, capped at 3.
    - ``contradiction_penalty``: each contradicting source deducts 0.15,
      capped at 0.3.
    - Floor = 0.05, ceiling = 0.98, rounded to 2 decimal places.
    """
    if not isinstance(authority, TimestampAuthority):
        raise ValueError(f"authority must be a TimestampAuthority, got {authority!r}.")
    if evidence_weight is not None and (
        isinstance(evidence_weight, bool)
        or not isinstance(evidence_weight, (int, float))
        or not isfinite(evidence_weight)
        or not 0.0 <= evidence_weight <= 1.0
    ):
        raise ValueError(
            f"evidence_weight must be a finite number in [0, 1], got {evidence_weight!r}."
        )
    for name, count in (
        ("corroboration_count", corroboration_count),
        ("contradiction_count", contradiction_count),
        ("evidence_count", evidence_count),
    ):
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError(f"{name} must be a non-negative integer, got {count!r}.")

    authority_weights = {
        TimestampAuthority.L1: 1.0,
        TimestampAuthority.L2: 0.6,
        TimestampAuthority.L3: 0.3,
    }
    aw = authority_weights.get(authority, 0.5)

    ew = evidence_weight if evidence_weight is not None else 0.5
    # Bound integer counts before division/multiplication so arbitrarily large
    # validated counts cannot overflow during conversion to float.
    corr = min(corroboration_count, 3) / 3.0
    penalty = min(contradiction_count, 2) * 0.15

    base = aw * 0.4 + ew * 0.3 + corr * 0.3 - penalty
    level = _round2(_clamp(base, TEMPORAL_CONFIDENCE_FLOOR, TEMPORAL_CONFIDENCE_CEILING))

    factors = TemporalConfidenceFactors(
        authority_weight=aw,
        corroboration=corr,
        contradiction_penalty=penalty,
        evidence_weight=ew,
        level=level,
    )

    return TemporalConfidence(
        level=level,
        basis="composite_temporal",
        method=factors.method,
        authority=authority,
        evidence_count=evidence_count,
    )


def confidence_factors(
    confidence: TemporalConfidence,
) -> dict[str, Any]:
    """Extract the explainable factor breakdown for a confidence object."""
    return {
        "level": confidence.level,
        "evidence_count": confidence.evidence_count,
        "authority": confidence.authority.value if hasattr(confidence.authority, "value") else str(confidence.authority),
    }
