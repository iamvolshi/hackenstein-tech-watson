"""Assessment-domain validation.

Engine invariants only. No storage validation, no Firestore validation, no
network/transport checks. Validation recomputes deterministic identity and
checks structural invariants: score bounds, dimension consistency, risk
integrity, opportunity integrity, and summary consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.assessment.identity import (
    canonical_assessment_id as _canonical_assessment_id,
)
from erie.assessment.identity import (
    normalize_investigation_canonical_id,
)
from erie.assessment.models import (
    Assessment,
    AssessmentDimension,
    AssessmentFinding,
    AssessmentIdentity,
    AssessmentOpportunity,
    AssessmentReadiness,
    AssessmentRisk,
    AssessmentScore,
    AssessmentSeverity,
    AssessmentSummary,
    FindingKind,
    OpportunityKind,
    RiskKind,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_assessment",
    "validate_assessment_identity",
    "validate_assessment_score",
    "validate_assessment_finding",
    "validate_assessment_risk",
    "validate_assessment_opportunity",
    "validate_assessment_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an assessment object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def validate_assessment_identity(
    identity: AssessmentIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of an :class:`AssessmentIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "AssessmentIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.assessment_id or not identity.assessment_id.startswith("assessment_"):
        issues.append(
            _issue("invalid_assessment_id", "assessment_id must be an 'assessment_' id.")
        )

    if not identity.investigation_canonical_id or not str(
        identity.investigation_canonical_id
    ).strip():
        issues.append(
            _issue(
                "missing_investigation_canonical_id",
                "investigation_canonical_id must be non-empty.",
            )
        )

    # assessment_id is derived from the investigation canonical id + schema version.
    if normalize_investigation_canonical_id(identity.investigation_canonical_id):
        expected = _canonical_assessment_id(
            identity.investigation_canonical_id,
            schema_version=identity.schema_version,
        )
        if identity.assessment_id != expected:
            issues.append(
                _issue(
                    "assessment_id_mismatch",
                    f"assessment_id {identity.assessment_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_assessment_score(score: AssessmentScore | None) -> ValidationResult:
    """Validate an :class:`AssessmentScore`: dimension, bounds, weight."""
    if score is None:
        return ValidationResult.fail(
            _issue("missing_score", "AssessmentScore must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(score.dimension, AssessmentDimension):
        issues.append(
            _issue("invalid_dimension", f"Unknown dimension {score.dimension!r}.")
        )

    if score.value < 0.0 or score.value > 1.0:
        issues.append(
            _issue("score_out_of_range", f"Score must be in [0, 1], got {score.value}.")
        )

    if score.weight <= 0.0:
        issues.append(
            _issue("invalid_weight", f"Score weight must be > 0, got {score.weight}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_assessment_finding(finding: AssessmentFinding | None) -> ValidationResult:
    """Validate an :class:`AssessmentFinding`: id, dimension, kind, severity."""
    if finding is None:
        return ValidationResult.fail(
            _issue("missing_finding", "AssessmentFinding must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not finding.finding_id or not str(finding.finding_id).strip():
        issues.append(_issue("missing_finding_id", "AssessmentFinding.finding_id is required."))

    if not isinstance(finding.dimension, AssessmentDimension):
        issues.append(
            _issue("invalid_dimension", f"Unknown dimension {finding.dimension!r}.")
        )

    if not isinstance(finding.kind, FindingKind):
        issues.append(_issue("invalid_finding_kind", f"Unknown finding kind {finding.kind!r}."))

    if not isinstance(finding.severity, AssessmentSeverity):
        issues.append(
            _issue("invalid_severity", f"Unknown severity {finding.severity!r}.")
        )

    if not finding.description or not str(finding.description).strip():
        issues.append(
            _issue("missing_description", "AssessmentFinding.description is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_assessment_risk(risk: AssessmentRisk | None) -> ValidationResult:
    """Validate an :class:`AssessmentRisk`: id, kind, dimension, severity."""
    if risk is None:
        return ValidationResult.fail(
            _issue("missing_risk", "AssessmentRisk must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not risk.risk_id or not str(risk.risk_id).strip():
        issues.append(_issue("missing_risk_id", "AssessmentRisk.risk_id is required."))

    if not isinstance(risk.kind, RiskKind):
        issues.append(_issue("invalid_risk_kind", f"Unknown risk kind {risk.kind!r}."))

    if not isinstance(risk.dimension, AssessmentDimension):
        issues.append(
            _issue("invalid_dimension", f"Unknown dimension {risk.dimension!r}.")
        )

    if not isinstance(risk.severity, AssessmentSeverity):
        issues.append(
            _issue("invalid_severity", f"Unknown severity {risk.severity!r}.")
        )

    if not risk.description or not str(risk.description).strip():
        issues.append(_issue("missing_description", "AssessmentRisk.description is required."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_assessment_opportunity(
    opportunity: AssessmentOpportunity | None,
) -> ValidationResult:
    """Validate an :class:`AssessmentOpportunity`: id, kind, dimension, bounds."""
    if opportunity is None:
        return ValidationResult.fail(
            _issue("missing_opportunity", "AssessmentOpportunity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not opportunity.opportunity_id or not str(opportunity.opportunity_id).strip():
        issues.append(
            _issue(
                "missing_opportunity_id",
                "AssessmentOpportunity.opportunity_id is required.",
            )
        )

    if not isinstance(opportunity.kind, OpportunityKind):
        issues.append(
            _issue(
                "invalid_opportunity_kind",
                f"Unknown opportunity kind {opportunity.kind!r}.",
            )
        )

    if not isinstance(opportunity.dimension, AssessmentDimension):
        issues.append(
            _issue("invalid_dimension", f"Unknown dimension {opportunity.dimension!r}.")
        )

    if opportunity.potential < 0.0 or opportunity.potential > 1.0:
        issues.append(
            _issue(
                "potential_out_of_range",
                f"Potential must be in [0, 1], got {opportunity.potential}.",
            )
        )

    if not opportunity.description or not str(opportunity.description).strip():
        issues.append(
            _issue(
                "missing_description",
                "AssessmentOpportunity.description is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_assessment_summary(summary: AssessmentSummary | None) -> ValidationResult:
    """Validate an :class:`AssessmentSummary`: score/confidence bounds, readiness."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if summary.overall_score < 0.0 or summary.overall_score > 1.0:
        issues.append(
            _issue(
                "overall_score_out_of_range",
                f"overall_score must be in [0, 1], got {summary.overall_score}.",
            )
        )

    if summary.confidence < 0.0 or summary.confidence > 1.0:
        issues.append(
            _issue(
                "confidence_out_of_range",
                f"confidence must be in [0, 1], got {summary.confidence}.",
            )
        )

    if not isinstance(summary.readiness, AssessmentReadiness):
        issues.append(
            _issue("invalid_readiness", f"Unknown readiness {summary.readiness!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_assessment(assessment: Assessment | None) -> ValidationResult:
    """Validate an :class:`Assessment`: identity, scores, findings, risks, summary."""
    if assessment is None:
        return ValidationResult.fail(
            _issue("missing_assessment", "Assessment must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not assessment.assessment_id or not assessment.assessment_id.startswith("assessment_"):
        issues.append(
            _issue("invalid_assessment_id", "assessment_id must be an 'assessment_' id.")
        )

    if not assessment.investigation_id or not str(assessment.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if not assessment.investigation_canonical_id or not str(
        assessment.investigation_canonical_id
    ).strip():
        issues.append(
            _issue(
                "missing_investigation_canonical_id",
                "investigation_canonical_id must be non-empty.",
            )
        )

    # assessment_id is derived from the investigation canonical id.
    if normalize_investigation_canonical_id(assessment.investigation_canonical_id):
        expected = _canonical_assessment_id(
            assessment.investigation_canonical_id,
            schema_version=assessment.schema_version,
        )
        if assessment.assessment_id != expected:
            issues.append(
                _issue(
                    "assessment_id_mismatch",
                    f"assessment_id {assessment.assessment_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Score integrity: one score per dimension, all dimensions valid.
    seen_dimensions: set[AssessmentDimension] = set()
    for i, score in enumerate(assessment.scores):
        score_result = validate_assessment_score(score)
        for issue in score_result.issues:
            issues.append(_issue(issue.code, f"Score {i}: {issue.message}"))
        if score.dimension in seen_dimensions:
            issues.append(
                _issue(
                    "duplicate_dimension",
                    f"Duplicate score for dimension {score.dimension!r}.",
                )
            )
        seen_dimensions.add(score.dimension)

    # Finding integrity.
    for i, finding in enumerate(assessment.findings):
        finding_result = validate_assessment_finding(finding)
        for issue in finding_result.issues:
            issues.append(_issue(issue.code, f"Finding {i}: {issue.message}"))

    # Risk integrity.
    for i, risk in enumerate(assessment.risks):
        risk_result = validate_assessment_risk(risk)
        for issue in risk_result.issues:
            issues.append(_issue(issue.code, f"Risk {i}: {issue.message}"))

    # Opportunity integrity.
    for i, opportunity in enumerate(assessment.opportunities):
        opp_result = validate_assessment_opportunity(opportunity)
        for issue in opp_result.issues:
            issues.append(_issue(issue.code, f"Opportunity {i}: {issue.message}"))

    # Summary consistency.
    summary_result = validate_assessment_summary(assessment.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
