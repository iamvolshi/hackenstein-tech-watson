"""Assessment-domain models.

The Assessment Domain answers one question:

  "Given everything the engine currently knows, how healthy, complete,
   trustworthy, and actionable is this investigation?"

Assessment consumes the engine domains (evidence, claims, entities,
relationships, canon, investigation, reasoning, policy) and produces
deterministic scores, findings, risks, opportunities, and a summary. It never
changes them.

All models are frozen dataclasses with ``__post_init__`` bounds checking,
mirroring the investigation/reasoning domain patterns. Scores are floats in
``[0, 1]``. No UUIDs, no timestamps, no runtime state participate in identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class AssessmentDimension(StrEnum):
    """Independent dimensions of investigative quality.

    Each dimension must remain independent — a dimension never folds another
    dimension's inputs into its own score.
    """

    EVIDENCE_QUALITY = "evidence_quality"
    EVIDENCE_COVERAGE = "evidence_coverage"
    CLAIM_SUPPORT = "claim_support"
    ENTITY_RESOLUTION = "entity_resolution"
    RELATIONSHIP_INTEGRITY = "relationship_integrity"
    CANON_COMPLETENESS = "canon_completeness"
    INVESTIGATION_COMPLETENESS = "investigation_completeness"
    REASONING_QUALITY = "reasoning_quality"


class FindingKind(StrEnum):
    """Kind of finding an assessment emits for a dimension."""

    STRENGTH = "strength"
    WEAKNESS = "weakness"
    NOTE = "note"


class AssessmentSeverity(StrEnum):
    """Severity of a finding or risk."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class AssessmentReadiness(StrEnum):
    """Descriptive readiness of an investigation for use."""

    NOT_READY = "not_ready"
    DEVELOPING = "developing"
    READY = "ready"


class RiskKind(StrEnum):
    """Kind of engine-detected risk."""

    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    UNRESOLVED_CONFLICTS = "unresolved_conflicts"
    WEAK_CHRONOLOGY = "weak_chronology"
    UNSUPPORTED_CONCLUSIONS = "unsupported_conclusions"
    LOW_CONFIDENCE = "low_confidence"
    ORPHAN_ENTITIES = "orphan_entities"


class OpportunityKind(StrEnum):
    """Kind of observation about how an investigation could improve."""

    CORROBORATE_EVIDENCE = "corroborate_evidence"
    STRENGTHEN_RELATIONSHIPS = "strengthen_relationships"
    RESOLVE_CONFLICTS = "resolve_conflicts"
    IMPROVE_CHRONOLOGY = "improve_chronology"
    IDENTIFY_MISSING_ENTITIES = "identify_missing_entities"


@dataclass(frozen=True)
class AssessmentScore:
    """A deterministic score for one assessment dimension.

    ``value`` is in ``[0, 1]``. ``weight`` scales the dimension's contribution
    to the overall score. ``basis`` records which engine inputs drove the score
    so the score remains explainable.
    """

    dimension: AssessmentDimension
    value: float
    weight: float = 1.0
    basis: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.dimension, AssessmentDimension):
            raise ValueError(f"AssessmentScore.dimension is invalid: {self.dimension!r}.")
        if self.value < 0.0 or self.value > 1.0:
            raise ValueError(
                f"AssessmentScore.value must be in [0, 1], got {self.value}."
            )
        if self.weight <= 0.0:
            raise ValueError(
                f"AssessmentScore.weight must be > 0, got {self.weight}."
            )


@dataclass(frozen=True)
class AssessmentFinding:
    """A strength, weakness, or note observed for a dimension."""

    finding_id: str
    dimension: AssessmentDimension
    kind: FindingKind
    description: str
    severity: AssessmentSeverity = AssessmentSeverity.MEDIUM
    basis: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.finding_id or not str(self.finding_id).strip():
            raise ValueError("AssessmentFinding.finding_id is required.")
        if not isinstance(self.dimension, AssessmentDimension):
            raise ValueError(f"AssessmentFinding.dimension is invalid: {self.dimension!r}.")
        if not isinstance(self.kind, FindingKind):
            raise ValueError(f"AssessmentFinding.kind is invalid: {self.kind!r}.")
        if not isinstance(self.severity, AssessmentSeverity):
            raise ValueError(f"AssessmentFinding.severity is invalid: {self.severity!r}.")
        if not self.description or not str(self.description).strip():
            raise ValueError("AssessmentFinding.description is required.")


@dataclass(frozen=True)
class AssessmentRisk:
    """An engine-detected risk describing current engine state.

    Risks describe the engine state — they are not workflow tasks.
    """

    risk_id: str
    kind: RiskKind
    dimension: AssessmentDimension
    severity: AssessmentSeverity
    description: str
    basis: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.risk_id or not str(self.risk_id).strip():
            raise ValueError("AssessmentRisk.risk_id is required.")
        if not isinstance(self.kind, RiskKind):
            raise ValueError(f"AssessmentRisk.kind is invalid: {self.kind!r}.")
        if not isinstance(self.dimension, AssessmentDimension):
            raise ValueError(f"AssessmentRisk.dimension is invalid: {self.dimension!r}.")
        if not isinstance(self.severity, AssessmentSeverity):
            raise ValueError(f"AssessmentRisk.severity is invalid: {self.severity!r}.")
        if not self.description or not str(self.description).strip():
            raise ValueError("AssessmentRisk.description is required.")


@dataclass(frozen=True)
class AssessmentOpportunity:
    """An observation about how an investigation could improve.

    Opportunities are observations — they are not agent actions.
    """

    opportunity_id: str
    kind: OpportunityKind
    dimension: AssessmentDimension
    description: str
    potential: float = 0.5
    basis: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.opportunity_id or not str(self.opportunity_id).strip():
            raise ValueError("AssessmentOpportunity.opportunity_id is required.")
        if not isinstance(self.kind, OpportunityKind):
            raise ValueError(
                f"AssessmentOpportunity.kind is invalid: {self.kind!r}."
            )
        if not isinstance(self.dimension, AssessmentDimension):
            raise ValueError(
                f"AssessmentOpportunity.dimension is invalid: {self.dimension!r}."
            )
        if self.potential < 0.0 or self.potential > 1.0:
            raise ValueError(
                f"AssessmentOpportunity.potential must be in [0, 1], got {self.potential}."
            )
        if not self.description or not str(self.description).strip():
            raise ValueError("AssessmentOpportunity.description is required.")


@dataclass(frozen=True)
class AssessmentSummary:
    """Immutable summary of an assessment.

    Contains only derived assessment information: overall score, readiness,
    assessment confidence, strengths, and weaknesses.
    """

    overall_score: float = 0.0
    readiness: AssessmentReadiness = AssessmentReadiness.NOT_READY
    confidence: float = 0.0
    strengths: tuple[str, ...] = ()
    weaknesses: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.overall_score < 0.0 or self.overall_score > 1.0:
            raise ValueError(
                f"AssessmentSummary.overall_score must be in [0, 1], got {self.overall_score}."
            )
        if self.confidence < 0.0 or self.confidence > 1.0:
            raise ValueError(
                f"AssessmentSummary.confidence must be in [0, 1], got {self.confidence}."
            )
        if not isinstance(self.readiness, AssessmentReadiness):
            raise ValueError(
                f"AssessmentSummary.readiness is invalid: {self.readiness!r}."
            )


@dataclass(frozen=True)
class AssessmentIdentity:
    """The deterministic identity bundle for an assessment.

    ``assessment_id`` is derived from the investigation's canonical id + schema
    version. Never a UUID, timestamp, runtime state, or storage id.
    """

    assessment_id: str
    investigation_id: str
    investigation_canonical_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Assessment:
    """A complete, immutable assessment of an investigation.

    The Assessment composes scores, findings, risks, opportunities, and a
    summary into a single object. It consumes the engine domains — it never
    owns or mutates them.
    """

    assessment_id: str
    investigation_id: str
    investigation_canonical_id: str
    scores: tuple[AssessmentScore, ...] = ()
    findings: tuple[AssessmentFinding, ...] = ()
    risks: tuple[AssessmentRisk, ...] = ()
    opportunities: tuple[AssessmentOpportunity, ...] = ()
    summary: AssessmentSummary = field(default_factory=AssessmentSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.assessment_id


__all__ = [
    "Assessment",
    "AssessmentDimension",
    "AssessmentFinding",
    "AssessmentIdentity",
    "AssessmentOpportunity",
    "AssessmentReadiness",
    "AssessmentRisk",
    "AssessmentScore",
    "AssessmentSeverity",
    "AssessmentSummary",
    "FindingKind",
    "OpportunityKind",
    "RiskKind",
]
