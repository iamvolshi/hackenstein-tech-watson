"""Assessment-domain contracts.

Defines engine interfaces only — what the Assessment engine requires of any
analysis/storage backend. No implementations.

The Assessment engine is the deterministic quality layer. It evaluates
investigations and produces Assessments without mutating the underlying
domains.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.assessment.models import (
    Assessment,
    AssessmentFinding,
    AssessmentIdentity,
    AssessmentOpportunity,
    AssessmentRisk,
    AssessmentScore,
    AssessmentSummary,
)
from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.policy.models import PolicyResult
from erie.reasoning.models import ReasoningResult

__all__ = [
    "AssessmentEngine",
    "AssessmentRepository",
    "AssessmentValidator",
    "AssessmentIdentityProvider",
    "assess_investigation",
    "get_assessment",
    "upsert_assessment",
    "is_assessment_id",
    "canonical_assessment_id",
    "AssessmentIdentity",
]


def is_assessment_id(aid: str | None) -> bool:
    """True if ``aid`` looks like an assessment id (``assessment_`` prefix)."""
    return bool(aid) and isinstance(aid, str) and aid.startswith("assessment_")


def canonical_assessment_id(
    investigation_canonical_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.assessment.identity import canonical_assessment_id as _cid

    return _cid(investigation_canonical_id, schema_version=schema_version)


def assess_investigation(
    engine: "AssessmentEngine",
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None = None,
    policy: PolicyResult | None = None,
) -> Assessment:
    """Assess an investigation, producing a deterministic Assessment."""
    return engine.assess(
        investigation, reasoning=reasoning, policy=policy
    )


def get_assessment(
    repo: "AssessmentRepository", assessment_id: str
) -> Assessment | None:
    """Fetch an assessment by its deterministic ``assessment_`` id."""
    if not is_assessment_id(assessment_id):
        from erie.assessment.exceptions import AssessmentIdentityError

        raise AssessmentIdentityError(
            f"{assessment_id!r} is not a valid canonical assessment id."
        )
    return repo.get_assessment(assessment_id)


def upsert_assessment(
    repo: "AssessmentRepository", assessment: Assessment
) -> Assessment:
    """Upsert an assessment (idempotent by deterministic canonical id)."""
    return repo.upsert_assessment(assessment)


@runtime_checkable
class AssessmentEngine(Protocol):
    """Analysis backend contract for the ERIE assessment layer.

    Implementations must be deterministic: identical inputs must produce
    identical Assessments (same assessment_id and scores).
    """

    @abstractmethod
    def assess(
        self,
        investigation: Investigation | CanonicalInvestigation,
        *,
        reasoning: ReasoningResult | None = None,
        policy: PolicyResult | None = None,
    ) -> Assessment:
        """Produce a complete deterministic assessment of an investigation."""

    @abstractmethod
    def calculate_scores(
        self,
        investigation: Investigation | CanonicalInvestigation,
        *,
        reasoning: ReasoningResult | None = None,
        policy: PolicyResult | None = None,
    ) -> tuple[AssessmentScore, ...]:
        """Compute a deterministic score for every assessment dimension."""

    @abstractmethod
    def identify_risks(
        self,
        investigation: Investigation | CanonicalInvestigation,
        *,
        reasoning: ReasoningResult | None = None,
        policy: PolicyResult | None = None,
    ) -> tuple[AssessmentRisk, ...]:
        """Detect engine-level risks describing the investigation state."""

    @abstractmethod
    def identify_opportunities(
        self,
        investigation: Investigation | CanonicalInvestigation,
        *,
        reasoning: ReasoningResult | None = None,
        policy: PolicyResult | None = None,
    ) -> tuple[AssessmentOpportunity, ...]:
        """Identify opportunities for improving the investigation."""

    @abstractmethod
    def build_summary(
        self,
        scores: tuple[AssessmentScore, ...],
        *,
        risks: tuple[AssessmentRisk, ...] = (),
        opportunities: tuple[AssessmentOpportunity, ...] = (),
        findings: tuple[AssessmentFinding, ...] = (),
        reasoning: ReasoningResult | None = None,
    ) -> AssessmentSummary:
        """Build an immutable summary from derived assessment data."""


@runtime_checkable
class AssessmentRepository(Protocol):
    """Storage contract the Assessment engine requires of any backend.

    All reads are by deterministic assessment id.
    """

    @abstractmethod
    def get_assessment(self, assessment_id: str) -> Assessment | None:
        """Return the assessment with ``assessment_`` id, or None."""

    @abstractmethod
    def upsert_assessment(self, assessment: Assessment) -> Assessment:
        """Insert or replace ``assessment`` (idempotent by assessment id)."""

    @abstractmethod
    def get_assessment_by_investigation(
        self, investigation_canonical_id: str
    ) -> Assessment | None:
        """Return the assessment for an investigation canonical id, or None."""


@runtime_checkable
class AssessmentValidator(Protocol):
    """Validation contract for assessment objects."""

    @abstractmethod
    def validate_assessment(self, assessment: Assessment) -> bool:
        """Return True if the assessment passes engine validation."""

    @abstractmethod
    def validate_assessment_scores(
        self, scores: tuple[AssessmentScore, ...]
    ) -> bool:
        """Return True if the scores pass engine validation."""


@runtime_checkable
class AssessmentIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for assessments."""

    @abstractmethod
    def canonical_assessment_id(
        self, investigation_canonical_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic assessment id from investigation canonical id."""
