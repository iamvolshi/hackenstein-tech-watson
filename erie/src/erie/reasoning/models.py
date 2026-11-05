"""Reasoning-domain immutable models.

The Reasoning Domain evaluates an Investigation and produces deterministic
conclusions. It never changes the Investigation, Evidence, Claims, Entities,
Relationships, or Canon domains. Reasoning consumes them; it never owns them.

All models are frozen dataclasses with ``__post_init__`` bounds checking
mirroring the entity/canon confidence patterns.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class FindingCategory(StrEnum):
    """Category of a reasoning finding."""

    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNRESOLVED = "unresolved"
    CORROBORATED = "corroborated"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class ConflictKind(StrEnum):
    """Kind of semantic conflict described by a reasoning result."""

    CLAIM_CONFLICT = "conflicting_claims"
    EVIDENCE_CONFLICT = "conflicting_evidence"
    CHRONOLOGY_CONFLICT = "conflicting_chronology"
    ENTITY_CONFLICT = "conflicting_entities"
    RELATIONSHIP_CONFLICT = "conflicting_relationships"


class GapKind(StrEnum):
    """Kind of missing information described by a reasoning result."""

    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    MISSING_ENTITY = "missing_entity"
    MISSING_EVIDENCE = "missing_evidence"
    UNRESOLVED_CHRONOLOGY = "unresolved_chronology"
    UNSUPPORTED_CLAIM = "unsupported_claim"
    ORPHAN_RELATIONSHIP = "orphan_relationship"


class RecommendationKind(StrEnum):
    """Kind of deterministic engine recommendation."""

    COLLECT_EVIDENCE = "collect_more_evidence"
    REVIEW_CLAIMS = "review_conflicting_claims"
    VERIFY_CHRONOLOGY = "verify_chronology"
    INVESTIGATE_ENTITY = "investigate_missing_entity"
    RESOLVE_CLAIM = "resolve_unresolved_claim"
    STRENGTHEN_RELATIONSHIP = "strengthen_weak_relationship"
    RESOLVE_CONFLICT = "resolve_conflicting_claims"


@dataclass(frozen=True)
class ReasoningExplanation:
    """Explainable evidence trail for a reasoning conclusion.

    Tracks supporting and contradicting references to the underlying engine
    domains. Every conclusion must remain explainable.
    """

    supporting_evidence: tuple[str, ...] = ()
    supporting_claims: tuple[str, ...] = ()
    supporting_entities: tuple[str, ...] = ()
    supporting_relationships: tuple[str, ...] = ()
    supporting_canon_events: tuple[str, ...] = ()
    contradicting_evidence: tuple[str, ...] = ()
    contradicting_claims: tuple[str, ...] = ()
    contradicting_canon_events: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def supporting_count(self) -> int:
        """Total number of supporting references across all domains."""
        return (
            len(self.supporting_evidence)
            + len(self.supporting_claims)
            + len(self.supporting_entities)
            + len(self.supporting_relationships)
            + len(self.supporting_canon_events)
        )

    def contradicting_count(self) -> int:
        """Total number of contradicting references across all domains."""
        return (
            len(self.contradicting_evidence)
            + len(self.contradicting_claims)
            + len(self.contradicting_canon_events)
        )


@dataclass(frozen=True)
class ReasoningConfidence:
    """Reasoning-specific confidence model.

    Separate from claim confidence / entity confidence / canon confidence.
    Contains conclusion confidence, evidence confidence, and overall reasoning
    confidence.

    Mirrors :class:`erie.entities.models.EntityConfidence` pattern: level,
    method, evidence_ids, claim_ids, weight, sources, metadata.

    ``level`` is the composite confidence. ``evidence_confidence`` and
    ``conclusion_confidence`` break it down.
    """

    level: float
    method: str
    evidence_confidence: float
    conclusion_confidence: float
    evidence_ids: tuple[str, ...] = ()
    claim_ids: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    weight: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("level", "evidence_confidence", "conclusion_confidence"):
            val = getattr(self, name)
            if val < 0.0 or val > 1.0:
                raise ValueError(
                    f"ReasoningConfidence.{name} must be in [0, 1], got {val}."
                )
        if self.weight < 0.0:
            raise ValueError(
                f"ReasoningConfidence.weight must be non-negative, got {self.weight}."
            )
        if not str(self.method).strip():
            raise ValueError("ReasoningConfidence.method is required.")


@dataclass(frozen=True)
class ReasoningFinding:
    """An immutable finding produced by reasoning.

    A finding asserts that some conclusion is supported or contradicted
    by evidence, with full explanation.
    """

    conclusion: str
    category: FindingCategory
    confidence: ReasoningConfidence
    explanation: ReasoningExplanation
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReasoningConflict:
    """An immutable semantic conflict between domain objects.

    Conflicts never modify source domains — they simply describe them.
    """

    kind: ConflictKind
    description: str
    evidence_ids: tuple[str, ...] = ()
    claim_ids: tuple[str, ...] = ()
    entity_ids: tuple[str, ...] = ()
    canon_event_ids: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReasoningGap:
    """An immutable observation of missing information.

    Gaps are observations, not workflow tasks.
    """

    kind: GapKind
    description: str
    target_ids: tuple[str, ...] = ()
    suggested_action: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReasoningRecommendation:
    """An immutable, deterministic recommendation for next steps.

    Recommendations are engine outputs, not agent actions.
    """

    kind: RecommendationKind
    description: str
    priority: float
    supporting_findings: tuple[str, ...] = ()
    supporting_gaps: tuple[str, ...] = ()
    supporting_conflicts: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.kind or not str(self.kind).strip():
            raise ValueError("ReasoningRecommendation.kind is required.")
        if self.priority < 0.0 or self.priority > 1.0:
            raise ValueError(
                f"ReasoningRecommendation.priority must be in [0, 1], got {self.priority}."
            )


@dataclass(frozen=True)
class ReasoningConclusion:
    """An immutable reasoning conclusion about an investigation.

    A conclusion bundles findings, conflicts, gaps, recommendations, and
    overall confidence into a single explainable result.
    """

    conclusion: str
    confidence: ReasoningConfidence
    findings: tuple[ReasoningFinding, ...] = ()
    conflicts: tuple[ReasoningConflict, ...] = ()
    gaps: tuple[ReasoningGap, ...] = ()
    recommendations: tuple[ReasoningRecommendation, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReasoningResult:
    """A deterministic, immutable reasoning result for an investigation.

    The ReasoningResult is the complete output of evaluating an investigation:
    a set of conclusions, each with findings, conflicts, gaps, and
    recommendations, plus an overall reasoning confidence.

    Identity is deterministic from the investigation canonical id + reasoning
    inputs + schema version. No UUIDs, no execution timestamps.
    """

    reasoning_id: str
    investigation_id: str
    investigation_canonical_id: str
    conclusions: tuple[ReasoningConclusion, ...] = ()
    findings: tuple[ReasoningFinding, ...] = ()
    conflicts: tuple[ReasoningConflict, ...] = ()
    gaps: tuple[ReasoningGap, ...] = ()
    recommendations: tuple[ReasoningRecommendation, ...] = ()
    overall_confidence: ReasoningConfidence | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1


__all__ = [
    "FindingCategory",
    "ConflictKind",
    "GapKind",
    "RecommendationKind",
    "ReasoningConfidence",
    "ReasoningConclusion",
    "ReasoningConflict",
    "ReasoningExplanation",
    "ReasoningFinding",
    "ReasoningGap",
    "ReasoningRecommendation",
    "ReasoningResult",
]
