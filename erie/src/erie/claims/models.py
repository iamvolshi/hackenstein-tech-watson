"""Claim domain models.

Frozen, immutable records. These are the shapes the Claim System moves;
they carry no vendor types and no persistence concerns.

Semantics preserved from SHERLOCK:
  - 7 claim statuses with fixed confidence thresholds
    (claimModel.js:4-7,55-62; claimEngine.js:242-249)
  - 5 revision types with transition rules
    (claimEngine.js:15-17,119-123)
  - 7 relationship types (matches erie.knowledge.models.RelationshipType)
    (claimModel.js:9-12; models.py:75-84)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from math import isfinite
from typing import Any

from erie.api.evidence import EvidenceReference


class ClaimStatus(StrEnum):
    """The seven-state claim lifecycle.

    Preserved exactly from SHERLOCK (claimModel.js:4-7; CLAIM_STATUSES).
    """

    CONFIRMED = "confirmed"
    SUPPORTED = "supported"
    LIKELY = "likely"
    POSSIBLE = "possible"
    DISPUTED = "disputed"
    CONTRADICTED = "contradicted"
    UNKNOWN = "unknown"


_STATUS_ORDER: tuple[ClaimStatus, ...] = (
    ClaimStatus.CONFIRMED,
    ClaimStatus.SUPPORTED,
    ClaimStatus.LIKELY,
    ClaimStatus.POSSIBLE,
    ClaimStatus.DISPUTED,
    ClaimStatus.CONTRADICTED,
    ClaimStatus.UNKNOWN,
)

#: Confidence thresholds -> status (claimModel.js:55-62; claimEngine.js:242-249).
CONFIDENCE_THRESHOLDS: tuple[tuple[float, ClaimStatus], ...] = (
    (0.85, ClaimStatus.CONFIRMED),
    (0.65, ClaimStatus.SUPPORTED),
    (0.45, ClaimStatus.LIKELY),
    (0.25, ClaimStatus.POSSIBLE),
)


def confidence_to_status(confidence: float | None) -> ClaimStatus:
    """Map a confidence in [0,1] (or None) to a ClaimStatus.

    `None` -> UNKNOWN; <0.25 -> UNKNOWN (claimModel.js:56,61).
    """
    if confidence is None:
        return ClaimStatus.UNKNOWN
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not isfinite(confidence)
        or not 0.0 <= confidence <= 1.0
    ):
        raise ValueError("confidence must be a finite number in [0, 1].")
    for threshold, status in CONFIDENCE_THRESHOLDS:
        if confidence >= threshold:
            return status
    return ClaimStatus.UNKNOWN


def status_to_confidence_range(status: ClaimStatus) -> tuple[float, float]:
    """Inverse of :func:`confidence_to_status` (claimModel.js:64-74)."""
    ranges: dict[ClaimStatus, tuple[float, float]] = {
        ClaimStatus.CONFIRMED: (0.85, 1.0),
        ClaimStatus.SUPPORTED: (0.65, 0.85),
        ClaimStatus.LIKELY: (0.45, 0.65),
        ClaimStatus.POSSIBLE: (0.25, 0.45),
        ClaimStatus.DISPUTED: (0.0, 0.5),
        ClaimStatus.CONTRADICTED: (0.0, 0.3),
        ClaimStatus.UNKNOWN: (0.0, 0.25),
    }
    return ranges.get(status, (0.0, 0.0))


class RevisionType(StrEnum):
    """Revision classification (claimEngine.js:15-17; CLAIM_REVISION_TYPES)."""

    CREATED = "created"
    UPDATED = "updated"
    CORRECTED = "corrected"
    MERGED = "merged"
    RETIRED = "retired"


class RelationshipType(StrEnum):
    """Claim relationship vocabulary (claimModel.js:9-12; models.py:75-84)."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DEPENDS_ON = "depends_on"
    DERIVED_FROM = "derived_from"
    DUPLICATES = "duplicates"
    REFINES = "refines"
    SUPERSEDES = "supersedes"


@dataclass(frozen=True)
class ConfidenceFactors:
    """Explainable components of the composite confidence score.

    (claimEngine.js:305-310 `factors`; confidence formula :264-299).
    """

    evidence_weight: float
    corroboration: float
    source_diversity: float
    contradiction_penalty: float
    base_score: float
    score: float


@dataclass(frozen=True)
class Claim:
    """A candidate proposition extracted from an artifact.

    (claimEngine.js:71-86 claim record; models.py:32-37 Claim).
    """

    claim_id: str
    statement: str
    confidence: float
    status: ClaimStatus
    domain: str = "overall"
    evidence_ids: tuple[str, ...] = ()
    finding_ids: tuple[str, ...] = ()
    questions: tuple[str, ...] = ()
    specialists: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    revision_count: int = 1
    current_revision: RevisionType = RevisionType.CREATED
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class CanonicalClaim:
    """A resolved, canonical claim stored in engine knowledge.

    (models.py:41-45; claimEngine.js:88 claim record).
    """

    claim_id: str
    text: str
    confidence: float = 0.5
    status: ClaimStatus = ClaimStatus.UNKNOWN
    domain: str = "overall"
    evidence_ids: tuple[str, ...] = ()
    finding_ids: tuple[str, ...] = ()
    specialists: tuple[str, ...] = ()
    revision_count: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ClaimRevision:
    """An immutable history snapshot of a claim at one revision.

    (claimEngine.js:90-101 rev_1, 142-156 history record; previousConfidence,
    previousStatus, revisionType).
    """

    revision: int
    revision_type: RevisionType
    statement: str
    confidence: float
    status: ClaimStatus
    evidence_ids: tuple[str, ...] = ()
    finding_ids: tuple[str, ...] = ()
    questions: tuple[str, ...] = ()
    previous_confidence: float | None = None
    previous_status: ClaimStatus | None = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class ClaimProvenance:
    """Provenance bound to a claim id.

    (models.py:108-112 ClaimProvenance; provenanceModel.js normalizeFinding).
    """

    claim_id: str
    sources: tuple[EvidenceReference, ...] = ()
    supporting: tuple[EvidenceReference, ...] = ()
    conflicting: tuple[EvidenceReference, ...] = ()
    confidence: float = 1.0
    evidence_sufficiency: str = "unknown"
    acquired_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)
