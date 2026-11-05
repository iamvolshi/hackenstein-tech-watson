"""Investigation-domain validation.

Engine invariants only. No storage validation, no Firestore validation, no
network/transport checks. Validation recomputes deterministic identities and
checks structural invariants (valid references, statistics consistency,
summary consistency, canonical consistency).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.investigation.identity import (
    canonical_investigation_id as _canonical_investigation_id,
)
from erie.investigation.identity import (
    is_canonical_investigation_id,
    normalize_investigation_id,
)
from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
    InvestigationIdentity,
    InvestigationReference,
    InvestigationStatistics,
    InvestigationSummary,
    ReferenceKind,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_investigation",
    "validate_canonical_investigation",
    "validate_investigation_reference",
    "validate_investigation_statistics",
    "validate_investigation_summary",
    "validate_investigation_identity",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an investigation object."""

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


def validate_investigation_reference(ref: InvestigationReference | None) -> ValidationResult:
    """Validate an :class:`InvestigationReference`: id present, kind valid."""
    if ref is None:
        return ValidationResult.fail(
            _issue("missing_reference", "InvestigationReference must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not ref.reference_id or not str(ref.reference_id).strip():
        issues.append(
            _issue("missing_reference_id", "InvestigationReference.reference_id is required.")
        )

    if not isinstance(ref.kind, ReferenceKind):
        issues.append(
            _issue("invalid_reference_kind", f"Unknown reference kind {ref.kind!r}.")
        )

    if ref.canonical_id is not None and not is_canonical_investigation_id(ref.canonical_id):
        # canonical_id on a reference should be a domain canonical id (not investigation_)
        # We allow domain-specific prefixes; just check non-empty if present.
        if not str(ref.canonical_id).strip():
            issues.append(
                _issue(
                    "invalid_canonical_id",
                    "InvestigationReference.canonical_id must be non-empty when set.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_investigation_statistics(
    stats: InvestigationStatistics | None,
) -> ValidationResult:
    """Validate :class:`InvestigationStatistics` consistency."""
    if stats is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    expected_total = (
        stats.evidence_count
        + stats.claim_count
        + stats.entity_count
        + stats.relationship_count
        + stats.canon_event_count
    )
    if stats.total_references != expected_total:
        issues.append(
            _issue(
                "statistics_total_mismatch",
                f"total_references ({stats.total_references}) does not match "
                f"sum of category counts ({expected_total}).",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_investigation_summary(
    summary: InvestigationSummary | None,
) -> ValidationResult:
    """Validate :class:`InvestigationSummary` bounds."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if summary.confidence < 0.0 or summary.confidence > 1.0:
        issues.append(
            _issue(
                "confidence_out_of_range",
                f"InvestigationSummary.confidence must be in [0, 1], got {summary.confidence}.",
            )
        )

    if summary.version < 1:
        issues.append(
            _issue(
                "invalid_version",
                f"InvestigationSummary.version must be >= 1, got {summary.version}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_investigation_identity(
    identity: InvestigationIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of an :class:`InvestigationIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "InvestigationIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not normalize_investigation_id(identity.investigation_id):
        issues.append(
            _issue("empty_investigation_id", "investigation_id must not be empty.")
        )

    if not identity.canonical_id or not identity.canonical_id.startswith("investigation_"):
        issues.append(
            _issue(
                "invalid_canonical_id",
                "canonical_id must be a deterministic 'investigation_' id.",
            )
        )

    # Canonical id is derived from normalized investigation_id + schema version.
    if normalize_investigation_id(identity.investigation_id):
        expected = _canonical_investigation_id(
            identity.investigation_id, schema_version=identity.schema_version
        )
        if identity.canonical_id != expected:
            issues.append(
                _issue(
                    "canonical_id_mismatch",
                    f"canonical_id {identity.canonical_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_investigation(investigation: Investigation | None) -> ValidationResult:
    """Validate an :class:`Investigation`: identity, references, statistics."""
    if investigation is None:
        return ValidationResult.fail(
            _issue("missing_investigation", "Investigation must not be null.")
        )

    issues: list[ValidationIssue] = []

    # Required id prefix.
    if not investigation.investigation_id or not str(investigation.investigation_id).strip():
        issues.append(
            _issue(
                "invalid_investigation_id",
                "investigation_id must be a non-empty string.",
            )
        )

    # Canonical id must be a valid investigation_ id.
    if not investigation.canonical_id or not investigation.canonical_id.startswith("investigation_"):
        issues.append(
            _issue("invalid_canonical_id", "canonical_id must be a 'investigation_' id.")
        )

    # Canonical id is derived from investigation_id.
    if str(investigation.investigation_id).strip():
        expected = _canonical_investigation_id(
            investigation.investigation_id, schema_version=investigation.schema_version
        )
        if investigation.canonical_id != expected:
            issues.append(
                _issue(
                    "canonical_id_mismatch",
                    f"canonical_id {investigation.canonical_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Validate each reference.
    for i, ref in enumerate(investigation.references):
        ref_result = validate_investigation_reference(ref)
        for issue in ref_result.issues:
            issues.append(_issue(issue.code, f"Reference {i}: {issue.message}"))

    # Statistics consistency.
    stats_result = validate_investigation_statistics(investigation.statistics)
    for issue in stats_result.issues:
        issues.append(issue)

    # Summary consistency.
    summary_result = validate_investigation_summary(investigation.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canonical_investigation(
    canonical: CanonicalInvestigation | None,
) -> ValidationResult:
    """Validate a :class:`CanonicalInvestigation`: canonical id, dedup lineage."""
    if canonical is None:
        return ValidationResult.fail(
            _issue("missing_canonical_investigation", "CanonicalInvestigation must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not canonical.canonical_id or not canonical.canonical_id.startswith("investigation_"):
        issues.append(
            _issue(
                "invalid_canonical_id",
                "canonical_id must be a deterministic 'investigation_' id.",
            )
        )

    if not canonical.investigation_id or not str(canonical.investigation_id).strip():
        issues.append(
            _issue("invalid_investigation_id", "investigation_id must be non-empty.")
        )

    # Canonical id is derived from investigation_id.
    if str(canonical.investigation_id).strip():
        expected = _canonical_investigation_id(
            canonical.investigation_id, schema_version=canonical.schema_version
        )
        if canonical.canonical_id != expected:
            issues.append(
                _issue(
                    "canonical_id_mismatch",
                    f"canonical_id {canonical.canonical_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # No self-as-exact-duplicate.
    if canonical.exact_duplicate_of == canonical.canonical_id:
        issues.append(
            _issue("self_duplicate", "CanonicalInvestigation must not duplicate itself.")
        )

    # If declared, exact_duplicate_of must itself be an investigation_ id.
    if (
        canonical.exact_duplicate_of is not None
        and not canonical.exact_duplicate_of.startswith("investigation_")
    ):
        issues.append(
            _issue("invalid_duplicate_of", "exact_duplicate_of must be an 'investigation_' id.")
        )

    # Validate references.
    for i, ref in enumerate(canonical.references):
        ref_result = validate_investigation_reference(ref)
        for issue in ref_result.issues:
            issues.append(_issue(issue.code, f"Reference {i}: {issue.message}"))

    # Statistics consistency.
    stats_result = validate_investigation_statistics(canonical.statistics)
    for issue in stats_result.issues:
        issues.append(issue)

    # Summary consistency.
    summary_result = validate_investigation_summary(canonical.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
