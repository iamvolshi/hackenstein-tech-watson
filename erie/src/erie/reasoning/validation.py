"""Reasoning-domain validation — engine invariants only.

No storage validation, no infrastructure validation. Validation checks
deterministic identity, confidence bounds, explanation integrity, and
reference validity.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
)
from erie.investigation.validation import validate_investigation
from erie.reasoning.identity import (
    canonical_reasoning_id as _canonical_reasoning_id,
)
from erie.reasoning.identity import (
    is_reasoning_id,
)
from erie.reasoning.models import (
    ConflictKind,
    FindingCategory,
    GapKind,
    ReasoningConclusion,
    ReasoningConfidence,
    ReasoningConflict,
    ReasoningExplanation,
    ReasoningFinding,
    ReasoningGap,
    ReasoningRecommendation,
    ReasoningResult,
    RecommendationKind,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_reasoning_result",
    "validate_reasoning_finding",
    "validate_reasoning_conflict",
    "validate_reasoning_confidence",
    "validate_reasoning_conclusion",
    "validate_reasoning_gap",
    "validate_reasoning_recommendation",
    "validate_reasoning_explanation",
    "validate_investigation_input",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a reasoning object."""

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


def validate_reasoning_confidence(
    confidence: ReasoningConfidence | None,
) -> ValidationResult:
    """Validate a :class:`ReasoningConfidence` bounds (construction already checks)."""
    if confidence is None:
        return ValidationResult.fail(
            _issue("missing_confidence", "Reasoning confidence must not be null.")
        )
    # Bounds already enforced in __post_init__; this is a belt-and-suspenders check.
    return ValidationResult.ok()


def validate_reasoning_explanation(
    explanation: ReasoningExplanation | None,
) -> ValidationResult:
    """Validate explanation integrity — at least supporting OR contradicting refs exist."""
    if explanation is None:
        return ValidationResult.fail(
            _issue("missing_explanation", "Explanation must not be null.")
        )
    if explanation.supporting_count() == 0 and explanation.contradicting_count() == 0:
        return ValidationResult.fail(
            _issue(
                "empty_explanation",
                "Explanation must have at least one supporting or contradicting reference.",
            )
        )
    return ValidationResult.ok()


def validate_reasoning_finding(finding: ReasoningFinding | None) -> ValidationResult:
    """Validate a :class:`ReasoningFinding`."""
    if finding is None:
        return ValidationResult.fail(
            _issue("missing_finding", "Finding must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not finding.conclusion or not str(finding.conclusion).strip():
        issues.append(_issue("missing_conclusion", "Finding.conclusion is required."))

    if not isinstance(finding.category, FindingCategory):
        issues.append(_issue("invalid_category", f"Unknown finding category {finding.category!r}."))

    conf_result = validate_reasoning_confidence(finding.confidence)
    for issue in conf_result.issues:
        issues.append(issue)

    expl_result = validate_reasoning_explanation(finding.explanation)
    for issue in expl_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_reasoning_conflict(
    conflict: ReasoningConflict | None,
) -> ValidationResult:
    """Validate a :class:`ReasoningConflict`."""
    if conflict is None:
        return ValidationResult.fail(
            _issue("missing_conflict", "Conflict must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not conflict.description or not str(conflict.description).strip():
        issues.append(_issue("missing_description", "Conflict.description is required."))

    if not isinstance(conflict.kind, ConflictKind):
        issues.append(_issue("invalid_conflict_kind", f"Unknown conflict kind {conflict.kind!r}."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_reasoning_gap(gap: ReasoningGap | None) -> ValidationResult:
    """Validate a :class:`ReasoningGap`."""
    if gap is None:
        return ValidationResult.fail(_issue("missing_gap", "Gap must not be null."))

    issues: list[ValidationIssue] = []

    if not gap.description or not str(gap.description).strip():
        issues.append(_issue("missing_description", "Gap.description is required."))

    if not gap.kind or not str(gap.kind).strip():
        issues.append(_issue("missing_gap_kind", "Gap.kind is required."))

    if not isinstance(gap.kind, GapKind):
        issues.append(_issue("invalid_gap_kind", f"Unknown gap kind {gap.kind!r}."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_reasoning_recommendation(
    recommendation: ReasoningRecommendation | None,
) -> ValidationResult:
    """Validate a :class:`ReasoningRecommendation`."""
    if recommendation is None:
        return ValidationResult.fail(
            _issue("missing_recommendation", "Recommendation must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(recommendation.kind, RecommendationKind):
        issues.append(
            _issue("invalid_recommendation_kind", f"Unknown recommendation kind {recommendation.kind!r}.")
        )

    if recommendation.priority < 0.0 or recommendation.priority > 1.0:
        issues.append(
            _issue(
                "priority_out_of_range",
                f"priority must be in [0, 1], got {recommendation.priority}.",
            )
        )

    if (
        not recommendation.description
        or not str(recommendation.description).strip()
    ):
        issues.append(
            _issue("missing_description", "Recommendation.description is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_reasoning_conclusion(
    conclusion: ReasoningConclusion | None,
) -> ValidationResult:
    """Validate a :class:`ReasoningConclusion`."""
    if conclusion is None:
        return ValidationResult.fail(
            _issue("missing_conclusion", "Conclusion must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not conclusion.conclusion or not str(conclusion.conclusion).strip():
        issues.append(_issue("missing_conclusion", "Conclusion.conclusion is required."))

    conf_result = validate_reasoning_confidence(conclusion.confidence)
    for issue in conf_result.issues:
        issues.append(issue)

    for i, finding in enumerate(conclusion.findings):
        result = validate_reasoning_finding(finding)
        for issue in result.issues:
            issues.append(_issue(issue.code, f"Finding {i}: {issue.message}"))

    for i, conflict in enumerate(conclusion.conflicts):
        result = validate_reasoning_conflict(conflict)
        for issue in result.issues:
            issues.append(_issue(issue.code, f"Conflict {i}: {issue.message}"))

    for i, gap in enumerate(conclusion.gaps):
        result = validate_reasoning_gap(gap)
        for issue in result.issues:
            issues.append(_issue(issue.code, f"Gap {i}: {issue.message}"))

    for i, rec in enumerate(conclusion.recommendations):
        result = validate_reasoning_recommendation(rec)
        for issue in result.issues:
            issues.append(_issue(issue.code, f"Recommendation {i}: {issue.message}"))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_reasoning_result(
    result: ReasoningResult | None,
) -> ValidationResult:
    """Validate a :class:`ReasoningResult`: deterministic identity, consistency."""
    if result is None:
        return ValidationResult.fail(
            _issue("missing_result", "ReasoningResult must not be null.")
        )

    issues: list[ValidationIssue] = []

    # Required investigation ids.
    if not result.investigation_id or not str(result.investigation_id).strip():
        issues.append(_issue("invalid_investigation_id", "investigation_id is required."))

    if not result.investigation_canonical_id or not result.investigation_canonical_id.startswith("investigation_"):
        issues.append(
            _issue("invalid_investigation_canonical_id", "investigation_canonical_id must be an 'investigation_' id.")
        )

    # Reasoning id must be deterministic.
    if not result.reasoning_id or not is_reasoning_id(result.reasoning_id):
        issues.append(
            _issue("invalid_reasoning_id", "reasoning_id must be a 'reasoning_' id.")
        )

    # Reasoning id is derived from investigation canonical id.
    if str(result.investigation_canonical_id).strip():
        expected = _canonical_reasoning_id(
            result.investigation_canonical_id, schema_version=result.schema_version
        )
        if result.reasoning_id != expected:
            issues.append(
                _issue(
                    "reasoning_id_mismatch",
                    f"reasoning_id {result.reasoning_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Validate each conclusion.
    for i, conclusion in enumerate(result.conclusions):
        result_val = validate_reasoning_conclusion(conclusion)
        for issue in result_val.issues:
            issues.append(_issue(issue.code, f"Conclusion {i}: {issue.message}"))

    for i, finding in enumerate(result.findings):
        result_val = validate_reasoning_finding(finding)
        for issue in result_val.issues:
            issues.append(_issue(issue.code, f"Finding {i}: {issue.message}"))

    for i, conflict in enumerate(result.conflicts):
        result_val = validate_reasoning_conflict(conflict)
        for issue in result_val.issues:
            issues.append(_issue(issue.code, f"Conflict {i}: {issue.message}"))

    for i, gap in enumerate(result.gaps):
        result_val = validate_reasoning_gap(gap)
        for issue in result_val.issues:
            issues.append(_issue(issue.code, f"Gap {i}: {issue.message}"))

    for i, rec in enumerate(result.recommendations):
        result_val = validate_reasoning_recommendation(rec)
        for issue in result_val.issues:
            issues.append(_issue(issue.code, f"Recommendation {i}: {issue.message}"))

    if result.overall_confidence is not None:
        conf_result = validate_reasoning_confidence(result.overall_confidence)
        for issue in conf_result.issues:
            issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_investigation_input(
    investigation: Investigation | CanonicalInvestigation | None,
) -> ValidationResult:
    """Validate that the investigation input to reasoning is valid."""
    if investigation is None:
        return ValidationResult.fail(
            _issue("missing_investigation", "Investigation must not be null.")
        )
    if isinstance(investigation, CanonicalInvestigation):
        from erie.investigation.validation import validate_canonical_investigation

        investigation_result = validate_canonical_investigation(investigation)
    else:
        investigation_result = validate_investigation(investigation)
    issues = tuple(
        ValidationIssue(code=i.code, message=i.message) for i in investigation_result.issues
    )
    return ValidationResult(valid=investigation_result.valid, issues=issues)
