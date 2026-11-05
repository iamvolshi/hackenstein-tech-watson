"""Specialist-domain validation.

Runtime invariants only. No infrastructure validation, no LLM/orchestration
checks. Validation recomputes deterministic identity and checks structural
invariants: exactly one referenced Agent, unique expertise, valid capability
references, assignment integrity, availability consistency, and summary
consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.specialist.identity import (
    canonical_specialist_id as _canonical_specialist_id,
)
from erie.specialist.identity import (
    normalize_agent_id,
)
from erie.specialist.models import (
    Specialist,
    SpecialistAssignment,
    SpecialistAssignmentKind,
    SpecialistAvailability,
    SpecialistExpertise,
    SpecialistIdentity,
    SpecialistProfile,
    SpecialistSummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_specialist",
    "validate_specialist_identity",
    "validate_specialist_expertise",
    "validate_specialist_assignment",
    "validate_specialist_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a specialist object."""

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


def compute_summary(specialist: Specialist) -> SpecialistSummary:
    """Derive the specialist summary deterministically from a specialist."""
    return SpecialistSummary(
        specialist_id=specialist.specialist_id,
        profile=specialist.profile,
        expertise_count=len(specialist.expertise),
        assignment_count=len(specialist.assignments),
        availability=specialist.availability,
    )


def validate_specialist_identity(
    identity: SpecialistIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`SpecialistIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "SpecialistIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.specialist_id or not identity.specialist_id.startswith(
        "specialist_"
    ):
        issues.append(
            _issue(
                "invalid_specialist_id",
                "specialist_id must be a 'specialist_' id.",
            )
        )

    if not identity.agent_id or not str(identity.agent_id).strip():
        issues.append(_issue("missing_agent_id", "agent_id must be non-empty."))

    if not isinstance(identity.profile, SpecialistProfile):
        issues.append(
            _issue("invalid_profile", f"Unknown profile {identity.profile!r}.")
        )

    if normalize_agent_id(identity.agent_id) and isinstance(identity.profile, SpecialistProfile):
        expected = _canonical_specialist_id(
            identity.agent_id,
            identity.profile,
            schema_version=identity.schema_version,
        )
        if identity.specialist_id != expected:
            issues.append(
                _issue(
                    "specialist_id_mismatch",
                    f"specialist_id {identity.specialist_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_specialist_expertise(
    expertise: SpecialistExpertise | None,
) -> ValidationResult:
    """Validate a :class:`SpecialistExpertise`: id and capability reference."""
    if expertise is None:
        return ValidationResult.fail(
            _issue("missing_expertise", "SpecialistExpertise must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not expertise.expertise_id or not str(expertise.expertise_id).strip():
        issues.append(
            _issue(
                "missing_expertise_id",
                "SpecialistExpertise.expertise_id is required.",
            )
        )

    if not expertise.capability_reference or not str(
        expertise.capability_reference
    ).strip():
        issues.append(
            _issue(
                "missing_capability_reference",
                "SpecialistExpertise.capability_reference is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_specialist_assignment(
    assignment: SpecialistAssignment | None,
) -> ValidationResult:
    """Validate a :class:`SpecialistAssignment`: id, kind, reference."""
    if assignment is None:
        return ValidationResult.fail(
            _issue("missing_assignment", "SpecialistAssignment must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not assignment.assignment_id or not str(assignment.assignment_id).strip():
        issues.append(
            _issue(
                "missing_assignment_id",
                "SpecialistAssignment.assignment_id is required.",
            )
        )

    if not isinstance(assignment.kind, SpecialistAssignmentKind):
        issues.append(
            _issue(
                "invalid_assignment_kind",
                f"Unknown assignment kind {assignment.kind!r}.",
            )
        )

    if not assignment.reference or not str(assignment.reference).strip():
        issues.append(
            _issue("missing_reference", "SpecialistAssignment.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_specialist_summary(
    summary: SpecialistSummary | None,
) -> ValidationResult:
    """Validate a :class:`SpecialistSummary`: profile, availability, counts."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if summary.profile is not None and not isinstance(summary.profile, SpecialistProfile):
        issues.append(
            _issue("invalid_profile", f"Unknown profile {summary.profile!r}.")
        )

    if not isinstance(summary.availability, SpecialistAvailability):
        issues.append(
            _issue(
                "invalid_availability",
                f"Unknown availability {summary.availability!r}.",
            )
        )

    for name in ("expertise_count", "assignment_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"SpecialistSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: SpecialistSummary, computed: SpecialistSummary) -> bool:
    return (
        stored.specialist_id == computed.specialist_id
        and stored.profile == computed.profile
        and stored.expertise_count == computed.expertise_count
        and stored.assignment_count == computed.assignment_count
        and stored.availability == computed.availability
    )


def validate_specialist(specialist: Specialist | None) -> ValidationResult:
    """Validate a :class:`Specialist`: identity, agent, expertise, assignments."""
    if specialist is None:
        return ValidationResult.fail(
            _issue("missing_specialist", "Specialist must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not specialist.specialist_id or not specialist.specialist_id.startswith(
        "specialist_"
    ):
        issues.append(
            _issue(
                "invalid_specialist_id",
                "specialist_id must be a 'specialist_' id.",
            )
        )

    # Exactly one referenced Agent.
    if not specialist.agent_id or not str(specialist.agent_id).strip():
        issues.append(
            _issue("missing_agent", "A specialist must reference exactly one agent.")
        )

    if not isinstance(specialist.profile, SpecialistProfile):
        issues.append(
            _issue("invalid_profile", f"Unknown profile {specialist.profile!r}.")
        )

    if normalize_agent_id(specialist.agent_id) and isinstance(specialist.profile, SpecialistProfile):
        expected = _canonical_specialist_id(
            specialist.agent_id,
            specialist.profile,
            schema_version=specialist.schema_version,
        )
        if specialist.specialist_id != expected:
            issues.append(
                _issue(
                    "specialist_id_mismatch",
                    f"specialist_id {specialist.specialist_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(specialist.availability, SpecialistAvailability):
        issues.append(
            _issue(
                "invalid_availability",
                f"Unknown availability {specialist.availability!r}.",
            )
        )

    # Expertise integrity: unique expertise ids, valid capability references.
    expertise_ids: set[str] = set()
    for i, expertise in enumerate(specialist.expertise):
        expertise_result = validate_specialist_expertise(expertise)
        for issue in expertise_result.issues:
            issues.append(_issue(issue.code, f"Expertise {i}: {issue.message}"))
        if expertise.expertise_id in expertise_ids:
            issues.append(
                _issue(
                    "duplicate_expertise_id",
                    f"Duplicate expertise_id {expertise.expertise_id!r}.",
                )
            )
        expertise_ids.add(expertise.expertise_id)

    # Assignment integrity: unique assignment ids.
    assignment_ids: set[str] = set()
    for i, assignment in enumerate(specialist.assignments):
        assignment_result = validate_specialist_assignment(assignment)
        for issue in assignment_result.issues:
            issues.append(_issue(issue.code, f"Assignment {i}: {issue.message}"))
        if assignment.assignment_id in assignment_ids:
            issues.append(
                _issue(
                    "duplicate_assignment_id",
                    f"Duplicate assignment_id {assignment.assignment_id!r}.",
                )
            )
        assignment_ids.add(assignment.assignment_id)

    # Summary consistency. Do not derive a summary from malformed enum fields;
    # those errors are already reported above and validation must remain total.
    if (
        isinstance(specialist.profile, SpecialistProfile)
        and isinstance(specialist.availability, SpecialistAvailability)
    ):
        computed_summary = compute_summary(specialist)
        if not _summary_fields_match(specialist.summary, computed_summary):
            issues.append(
                _issue(
                    "summary_consistency",
                    "Specialist.summary must match the derived summary.",
                )
            )
    summary_result = validate_specialist_summary(specialist.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
