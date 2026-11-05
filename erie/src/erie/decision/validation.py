"""Decision-domain validation.

Engine invariants only. No infrastructure validation, no execution checks.
Validation recomputes deterministic identity and checks structural invariants:
exactly one selected choice, valid references, confidence bounds, justification
integrity, and summary consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.decision.identity import (
    canonical_decision_id as _canonical_decision_id,
)
from erie.decision.identity import (
    normalize_reference,
)
from erie.decision.models import (
    Decision,
    DecisionAlternative,
    DecisionChoice,
    DecisionConfidence,
    DecisionEvidence,
    DecisionEvidenceSource,
    DecisionIdentity,
    DecisionJustification,
    DecisionSummary,
    DecisionType,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_decision",
    "validate_decision_identity",
    "validate_decision_choice",
    "validate_decision_alternative",
    "validate_decision_evidence",
    "validate_decision_justification",
    "validate_decision_confidence",
    "validate_decision_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a decision object."""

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


def compute_summary(decision: Decision) -> DecisionSummary:
    """Derive the decision summary deterministically from a decision."""
    return DecisionSummary(
        decision_id=decision.decision_id,
        decision_type=decision.decision_type,
        confidence=decision.confidence.level if decision.confidence is not None else 0.0,
        selected_reference=decision.choice.selected_reference,
        alternative_count=len(decision.alternatives),
        evidence_count=len(decision.evidence),
    )


def validate_decision_identity(identity: DecisionIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`DecisionIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "DecisionIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.decision_id or not identity.decision_id.startswith("decision_"):
        issues.append(
            _issue("invalid_decision_id", "decision_id must be a 'decision_' id.")
        )

    if not isinstance(identity.decision_type, DecisionType):
        issues.append(
            _issue("invalid_decision_type", f"Unknown decision type {identity.decision_type!r}.")
        )

    if normalize_reference(identity.selected_reference):
        expected = _canonical_decision_id(
            identity.decision_type,
            identity.selected_reference,
            schema_version=identity.schema_version,
        )
        if identity.decision_id != expected:
            issues.append(
                _issue(
                    "decision_id_mismatch",
                    f"decision_id {identity.decision_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_decision_choice(choice: DecisionChoice | None) -> ValidationResult:
    """Validate a :class:`DecisionChoice`: id, type, reference, rationale."""
    if choice is None:
        return ValidationResult.fail(
            _issue("missing_choice", "DecisionChoice must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not choice.choice_id or not str(choice.choice_id).strip():
        issues.append(_issue("missing_choice_id", "DecisionChoice.choice_id is required."))

    if not isinstance(choice.decision_type, DecisionType):
        issues.append(
            _issue("invalid_decision_type", f"Unknown decision type {choice.decision_type!r}.")
        )

    if not choice.selected_reference or not str(choice.selected_reference).strip():
        issues.append(
            _issue(
                "missing_selected_reference",
                "DecisionChoice.selected_reference is required.",
            )
        )

    if not choice.rationale or not str(choice.rationale).strip():
        issues.append(_issue("missing_rationale", "DecisionChoice.rationale is required."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_decision_alternative(
    alternative: DecisionAlternative | None,
) -> ValidationResult:
    """Validate a :class:`DecisionAlternative`: id, reference, reason."""
    if alternative is None:
        return ValidationResult.fail(
            _issue("missing_alternative", "DecisionAlternative must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not alternative.alternative_id or not str(alternative.alternative_id).strip():
        issues.append(
            _issue(
                "missing_alternative_id",
                "DecisionAlternative.alternative_id is required.",
            )
        )

    if not alternative.reference or not str(alternative.reference).strip():
        issues.append(
            _issue("missing_reference", "DecisionAlternative.reference is required.")
        )

    if not alternative.reason_not_selected or not str(
        alternative.reason_not_selected
    ).strip():
        issues.append(
            _issue(
                "missing_reason",
                "DecisionAlternative.reason_not_selected is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_decision_evidence(evidence: DecisionEvidence | None) -> ValidationResult:
    """Validate a :class:`DecisionEvidence`: id, reference, source."""
    if evidence is None:
        return ValidationResult.fail(
            _issue("missing_evidence", "DecisionEvidence must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not evidence.evidence_id or not str(evidence.evidence_id).strip():
        issues.append(
            _issue("missing_evidence_id", "DecisionEvidence.evidence_id is required.")
        )

    if not evidence.reference or not str(evidence.reference).strip():
        issues.append(
            _issue("missing_reference", "DecisionEvidence.reference is required.")
        )

    if not isinstance(evidence.source, DecisionEvidenceSource):
        issues.append(
            _issue("invalid_source", f"Unknown evidence source {evidence.source!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_decision_justification(
    justification: DecisionJustification | None,
) -> ValidationResult:
    """Validate a :class:`DecisionJustification`: id present."""
    if justification is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not justification.justification_id or not str(
        justification.justification_id
    ).strip():
        issues.append(
            _issue(
                "missing_justification_id",
                "DecisionJustification.justification_id is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_decision_confidence(
    confidence: DecisionConfidence | None,
) -> ValidationResult:
    """Validate a :class:`DecisionConfidence`: bounds and method."""
    if confidence is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if confidence.level < 0.0 or confidence.level > 1.0:
        issues.append(
            _issue(
                "confidence_out_of_range",
                f"Confidence must be in [0, 1], got {confidence.level}.",
            )
        )

    if not confidence.method or not str(confidence.method).strip():
        issues.append(
            _issue("missing_method", "DecisionConfidence.method is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_decision_summary(summary: DecisionSummary | None) -> ValidationResult:
    """Validate a :class:`DecisionSummary`: bounds and type validity."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if summary.decision_type is not None and not isinstance(summary.decision_type, DecisionType):
        issues.append(
            _issue(
                "invalid_decision_type",
                f"Unknown decision type {summary.decision_type!r}.",
            )
        )

    if summary.confidence < 0.0 or summary.confidence > 1.0:
        issues.append(
            _issue(
                "confidence_out_of_range",
                f"Confidence must be in [0, 1], got {summary.confidence}.",
            )
        )

    for name in ("alternative_count", "evidence_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"DecisionSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: DecisionSummary, computed: DecisionSummary) -> bool:
    return (
        stored.decision_id == computed.decision_id
        and stored.decision_type == computed.decision_type
        and stored.confidence == computed.confidence
        and stored.selected_reference == computed.selected_reference
        and stored.alternative_count == computed.alternative_count
        and stored.evidence_count == computed.evidence_count
    )


def validate_decision(decision: Decision | None) -> ValidationResult:
    """Validate a :class:`Decision`: identity, choice, alternatives, summary."""
    if decision is None:
        return ValidationResult.fail(
            _issue("missing_decision", "Decision must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not decision.decision_id or not decision.decision_id.startswith("decision_"):
        issues.append(
            _issue("invalid_decision_id", "decision_id must be a 'decision_' id.")
        )

    if not isinstance(decision.decision_type, DecisionType):
        issues.append(
            _issue("invalid_decision_type", f"Unknown decision type {decision.decision_type!r}.")
        )

    if isinstance(decision.decision_type, DecisionType):
        expected = _canonical_decision_id(
            decision.decision_type,
            decision.choice.selected_reference,
            schema_version=decision.schema_version,
        )
        if decision.decision_id != expected:
            issues.append(
                _issue(
                    "decision_id_mismatch",
                    f"decision_id {decision.decision_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Choice integrity: exactly one selected choice, consistent with the decision.
    choice_result = validate_decision_choice(decision.choice)
    for issue in choice_result.issues:
        issues.append(issue)
    if decision.choice is not None and decision.choice.decision_type != decision.decision_type:
        issues.append(
            _issue(
                "choice_type_mismatch",
                "Choice.decision_type must match the decision's decision_type.",
            )
        )

    # Alternative integrity.
    alternative_ids: set[str] = set()
    for i, alternative in enumerate(decision.alternatives):
        alternative_result = validate_decision_alternative(alternative)
        for issue in alternative_result.issues:
            issues.append(_issue(issue.code, f"Alternative {i}: {issue.message}"))
        if alternative.alternative_id in alternative_ids:
            issues.append(
                _issue(
                    "duplicate_alternative_id",
                    f"Duplicate alternative_id {alternative.alternative_id!r}.",
                )
            )
        alternative_ids.add(alternative.alternative_id)
        if alternative.reference == decision.choice.selected_reference:
            issues.append(
                _issue(
                    "alternative_matches_selected",
                    "An alternative must not reference the selected object.",
                )
            )

    # Evidence integrity.
    evidence_ids: set[str] = set()
    for i, evidence in enumerate(decision.evidence):
        evidence_result = validate_decision_evidence(evidence)
        for issue in evidence_result.issues:
            issues.append(_issue(issue.code, f"Evidence {i}: {issue.message}"))
        if evidence.evidence_id in evidence_ids:
            issues.append(
                _issue(
                    "duplicate_evidence_id",
                    f"Duplicate evidence_id {evidence.evidence_id!r}.",
                )
            )
        evidence_ids.add(evidence.evidence_id)

    # Justification integrity.
    justification_result = validate_decision_justification(decision.justification)
    for issue in justification_result.issues:
        issues.append(issue)

    # Confidence integrity.
    confidence_result = validate_decision_confidence(decision.confidence)
    for issue in confidence_result.issues:
        issues.append(issue)

    # Summary consistency.
    computed_summary = compute_summary(decision)
    if not _summary_fields_match(decision.summary, computed_summary):
        issues.append(
            _issue("summary_consistency", "Decision.summary must match the derived summary.")
        )
    summary_result = validate_decision_summary(decision.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
