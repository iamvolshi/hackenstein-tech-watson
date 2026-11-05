"""Capability-domain validation.

Engine invariants only. No infrastructure validation, no plugin/runtime
checks. Validation recomputes deterministic identity and checks structural
invariants: unique inputs, unique outputs, dependency integrity, constraint
integrity, and summary consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.capability.identity import (
    canonical_capability_id as _canonical_capability_id,
)
from erie.capability.identity import (
    normalize_capability_name,
)
from erie.capability.models import (
    Capability,
    CapabilityConstraint,
    CapabilityConstraintKind,
    CapabilityDependency,
    CapabilityDependencyKind,
    CapabilityIdentity,
    CapabilityInput,
    CapabilityKind,
    CapabilityObjectKind,
    CapabilityOutput,
    CapabilitySummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_capability",
    "validate_capability_identity",
    "validate_capability_input",
    "validate_capability_output",
    "validate_capability_constraint",
    "validate_capability_dependency",
    "validate_capability_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a capability object."""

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


def compute_summary(capability: Capability) -> CapabilitySummary:
    """Derive the capability summary deterministically from a capability."""
    return CapabilitySummary(
        capability_id=capability.capability_id,
        input_count=len(capability.inputs),
        output_count=len(capability.outputs),
        dependency_count=len(capability.dependencies),
        constraint_count=len(capability.constraints),
    )


def validate_capability_identity(
    identity: CapabilityIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`CapabilityIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "CapabilityIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.capability_id or not identity.capability_id.startswith(
        "capability_"
    ):
        issues.append(
            _issue(
                "invalid_capability_id",
                "capability_id must be a 'capability_' id.",
            )
        )

    if not identity.capability_name or not str(identity.capability_name).strip():
        issues.append(
            _issue("missing_capability_name", "capability_name must be non-empty.")
        )

    if normalize_capability_name(identity.capability_name):
        expected = _canonical_capability_id(
            identity.capability_name, schema_version=identity.schema_version
        )
        if identity.capability_id != expected:
            issues.append(
                _issue(
                    "capability_id_mismatch",
                    f"capability_id {identity.capability_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_capability_input(input_: CapabilityInput | None) -> ValidationResult:
    """Validate a :class:`CapabilityInput`: id, kind."""
    if input_ is None:
        return ValidationResult.fail(
            _issue("missing_input", "CapabilityInput must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not input_.input_id or not str(input_.input_id).strip():
        issues.append(_issue("missing_input_id", "CapabilityInput.input_id is required."))

    if not isinstance(input_.kind, CapabilityObjectKind):
        issues.append(
            _issue("invalid_kind", f"Unknown input kind {input_.kind!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_capability_output(
    output: CapabilityOutput | None,
) -> ValidationResult:
    """Validate a :class:`CapabilityOutput`: id, kind."""
    if output is None:
        return ValidationResult.fail(
            _issue("missing_output", "CapabilityOutput must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not output.output_id or not str(output.output_id).strip():
        issues.append(
            _issue("missing_output_id", "CapabilityOutput.output_id is required.")
        )

    if not isinstance(output.kind, CapabilityObjectKind):
        issues.append(
            _issue("invalid_kind", f"Unknown output kind {output.kind!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_capability_constraint(
    constraint: CapabilityConstraint | None,
) -> ValidationResult:
    """Validate a :class:`CapabilityConstraint`: id, kind."""
    if constraint is None:
        return ValidationResult.fail(
            _issue("missing_constraint", "CapabilityConstraint must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not constraint.constraint_id or not str(constraint.constraint_id).strip():
        issues.append(
            _issue(
                "missing_constraint_id",
                "CapabilityConstraint.constraint_id is required.",
            )
        )

    if not isinstance(constraint.kind, CapabilityConstraintKind):
        issues.append(
            _issue(
                "invalid_constraint_kind",
                f"Unknown constraint kind {constraint.kind!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_capability_dependency(
    dependency: CapabilityDependency | None,
) -> ValidationResult:
    """Validate a :class:`CapabilityDependency`: id, endpoints, kind."""
    if dependency is None:
        return ValidationResult.fail(
            _issue("missing_dependency", "CapabilityDependency must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not dependency.dependency_id or not str(dependency.dependency_id).strip():
        issues.append(
            _issue(
                "missing_dependency_id",
                "CapabilityDependency.dependency_id is required.",
            )
        )

    if not dependency.source_capability_id or not str(
        dependency.source_capability_id
    ).strip():
        issues.append(
            _issue(
                "missing_source",
                "CapabilityDependency.source_capability_id is required.",
            )
        )

    if not dependency.target_capability_id or not str(
        dependency.target_capability_id
    ).strip():
        issues.append(
            _issue(
                "missing_target",
                "CapabilityDependency.target_capability_id is required.",
            )
        )

    if not isinstance(dependency.kind, CapabilityDependencyKind):
        issues.append(
            _issue(
                "invalid_dependency_kind",
                f"Unknown dependency kind {dependency.kind!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_capability_summary(
    summary: CapabilitySummary | None,
) -> ValidationResult:
    """Validate a :class:`CapabilitySummary`: counts non-negative."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    for name in (
        "input_count",
        "output_count",
        "dependency_count",
        "constraint_count",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"CapabilitySummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: CapabilitySummary, computed: CapabilitySummary) -> bool:
    return (
        stored.capability_id == computed.capability_id
        and stored.input_count == computed.input_count
        and stored.output_count == computed.output_count
        and stored.dependency_count == computed.dependency_count
        and stored.constraint_count == computed.constraint_count
    )


def validate_capability(capability: Capability | None) -> ValidationResult:
    """Validate a :class:`Capability`: identity, inputs, outputs, summary."""
    if capability is None:
        return ValidationResult.fail(
            _issue("missing_capability", "Capability must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not capability.capability_id or not capability.capability_id.startswith(
        "capability_"
    ):
        issues.append(
            _issue(
                "invalid_capability_id",
                "capability_id must be a 'capability_' id.",
            )
        )

    if normalize_capability_name(capability.capability_name):
        expected = _canonical_capability_id(
            capability.capability_name, schema_version=capability.schema_version
        )
        if capability.capability_id != expected:
            issues.append(
                _issue(
                    "capability_id_mismatch",
                    f"capability_id {capability.capability_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(capability.kind, CapabilityKind):
        issues.append(
            _issue("invalid_kind", f"Unknown capability kind {capability.kind!r}.")
        )

    # Input integrity.
    input_ids: set[str] = set()
    for i, input_ in enumerate(capability.inputs):
        input_result = validate_capability_input(input_)
        for issue in input_result.issues:
            issues.append(_issue(issue.code, f"Input {i}: {issue.message}"))
        if input_.input_id in input_ids:
            issues.append(
                _issue("duplicate_input_id", f"Duplicate input_id {input_.input_id!r}.")
            )
        input_ids.add(input_.input_id)

    # Output integrity.
    output_ids: set[str] = set()
    for i, output in enumerate(capability.outputs):
        output_result = validate_capability_output(output)
        for issue in output_result.issues:
            issues.append(_issue(issue.code, f"Output {i}: {issue.message}"))
        if output.output_id in output_ids:
            issues.append(
                _issue(
                    "duplicate_output_id",
                    f"Duplicate output_id {output.output_id!r}.",
                )
            )
        output_ids.add(output.output_id)

    # Constraint integrity.
    constraint_ids: set[str] = set()
    for i, constraint in enumerate(capability.constraints):
        constraint_result = validate_capability_constraint(constraint)
        for issue in constraint_result.issues:
            issues.append(_issue(issue.code, f"Constraint {i}: {issue.message}"))
        if constraint.constraint_id in constraint_ids:
            issues.append(
                _issue(
                    "duplicate_constraint_id",
                    f"Duplicate constraint_id {constraint.constraint_id!r}.",
                )
            )
        constraint_ids.add(constraint.constraint_id)

    # Dependency integrity.
    dependency_ids: set[str] = set()
    for i, dependency in enumerate(capability.dependencies):
        dependency_result = validate_capability_dependency(dependency)
        for issue in dependency_result.issues:
            issues.append(_issue(issue.code, f"Dependency {i}: {issue.message}"))
        if dependency.dependency_id in dependency_ids:
            issues.append(
                _issue(
                    "duplicate_dependency_id",
                    f"Duplicate dependency_id {dependency.dependency_id!r}.",
                )
            )
        dependency_ids.add(dependency.dependency_id)
        if dependency.source_capability_id != capability.capability_id:
            issues.append(
                _issue(
                    "dependency_source_mismatch",
                    "A dependency's source must be the capability itself.",
                )
            )
        if dependency.target_capability_id == capability.capability_id:
            issues.append(
                _issue("self_dependency", "A capability must not depend on itself.")
            )

    # Summary consistency.
    computed_summary = compute_summary(capability)
    if not _summary_fields_match(capability.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Capability.summary must match the derived summary.",
            )
        )
    summary_result = validate_capability_summary(capability.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
