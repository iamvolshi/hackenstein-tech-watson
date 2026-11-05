"""Objective-domain validation.

Engine invariants only. No infrastructure validation, no scheduling checks.
Validation recomputes deterministic identity and checks structural invariants:
unique dependencies, dependency integrity, valid references, terminal state
protection, and summary consistency.

Terminal states (achieved, failed, cancelled) are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.objective.identity import (
    canonical_objective_id as _canonical_objective_id,
)
from erie.objective.identity import (
    normalize_investigation_id,
)
from erie.objective.models import (
    Objective,
    ObjectiveDependency,
    ObjectiveDependencyKind,
    ObjectiveIdentity,
    ObjectiveKind,
    ObjectivePriority,
    ObjectiveReference,
    ObjectiveReferenceKind,
    ObjectiveState,
    ObjectiveSummary,
)

__all__ = [
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "is_valid_state_transition",
    "validate_state_transition",
    "validate_objective",
    "validate_objective_identity",
    "validate_objective_reference",
    "validate_objective_dependency",
    "validate_objective_summary",
]


STATE_TRANSITIONS: dict[ObjectiveState, frozenset[ObjectiveState]] = {
    ObjectiveState.DEFINED: frozenset({ObjectiveState.ACTIVE, ObjectiveState.CANCELLED}),
    ObjectiveState.ACTIVE: frozenset({ObjectiveState.BLOCKED, ObjectiveState.ACHIEVED, ObjectiveState.FAILED, ObjectiveState.CANCELLED}),
    ObjectiveState.BLOCKED: frozenset({ObjectiveState.ACTIVE, ObjectiveState.CANCELLED}),
    ObjectiveState.ACHIEVED: frozenset(),
    ObjectiveState.FAILED: frozenset(),
    ObjectiveState.CANCELLED: frozenset(),
}


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an objective object."""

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


def is_valid_state_transition(
    current: ObjectiveState, next_state: ObjectiveState
) -> bool:
    """True if ``next_state`` is a valid transition from ``current``."""
    return (
        isinstance(current, ObjectiveState)
        and isinstance(next_state, ObjectiveState)
        and next_state in STATE_TRANSITIONS[current]
    )


def validate_state_transition(
    current: ObjectiveState, next_state: ObjectiveState
) -> ValidationResult:
    """Validate a single objective state transition."""
    issues: list[ValidationIssue] = []

    if not isinstance(current, ObjectiveState):
        issues.append(_issue("invalid_state", f"Unknown state {current!r}."))
    if not isinstance(next_state, ObjectiveState):
        issues.append(_issue("invalid_state", f"Unknown state {next_state!r}."))

    if not issues and not is_valid_state_transition(current, next_state):
        issues.append(
            _issue(
                "invalid_transition",
                f"State {current.value} -> {next_state.value} is not a valid transition.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_summary(objective: Objective) -> ObjectiveSummary:
    """Derive the objective summary deterministically from an objective."""
    workflow_count = sum(
        1
        for reference in objective.references
        if reference.kind == ObjectiveReferenceKind.WORKFLOW
    )
    plan_count = sum(
        1
        for reference in objective.references
        if reference.kind == ObjectiveReferenceKind.PLAN
    )
    decision_count = sum(
        1
        for reference in objective.references
        if reference.kind == ObjectiveReferenceKind.DECISION
    )
    investigation_count = sum(
        1
        for reference in objective.references
        if reference.kind == ObjectiveReferenceKind.INVESTIGATION
    )

    return ObjectiveSummary(
        objective_id=objective.objective_id,
        objective_kind=objective.objective_kind,
        current_state=objective.state,
        priority=objective.priority,
        dependency_count=len(objective.dependencies),
        linked_workflow_count=workflow_count,
        linked_plan_count=plan_count,
        linked_decision_count=decision_count,
        linked_investigation_count=investigation_count,
    )


def validate_objective_identity(identity: ObjectiveIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`ObjectiveIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "ObjectiveIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.objective_id or not identity.objective_id.startswith("objective_"):
        issues.append(
            _issue("invalid_objective_id", "objective_id must be an 'objective_' id.")
        )

    if not identity.investigation_id or not str(identity.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if not isinstance(identity.objective_kind, ObjectiveKind):
        issues.append(
            _issue(
                "invalid_objective_kind",
                f"Unknown objective kind {identity.objective_kind!r}.",
            )
        )

    if normalize_investigation_id(identity.investigation_id) and isinstance(identity.objective_kind, ObjectiveKind):
        expected = _canonical_objective_id(
            identity.investigation_id,
            identity.objective_kind,
            schema_version=identity.schema_version,
        )
        if identity.objective_id != expected:
            issues.append(
                _issue(
                    "objective_id_mismatch",
                    f"objective_id {identity.objective_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_objective_reference(
    reference: ObjectiveReference | None,
) -> ValidationResult:
    """Validate a :class:`ObjectiveReference`: id, kind, reference."""
    if reference is None:
        return ValidationResult.fail(
            _issue("missing_reference", "ObjectiveReference must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not reference.reference_id or not str(reference.reference_id).strip():
        issues.append(
            _issue(
                "missing_reference_id",
                "ObjectiveReference.reference_id is required.",
            )
        )

    if not isinstance(reference.kind, ObjectiveReferenceKind):
        issues.append(
            _issue("invalid_kind", f"Unknown reference kind {reference.kind!r}.")
        )

    if not reference.reference or not str(reference.reference).strip():
        issues.append(
            _issue("missing_reference", "ObjectiveReference.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_objective_dependency(
    dependency: ObjectiveDependency | None,
) -> ValidationResult:
    """Validate a :class:`ObjectiveDependency`: id, endpoints, kind."""
    if dependency is None:
        return ValidationResult.fail(
            _issue("missing_dependency", "ObjectiveDependency must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not dependency.dependency_id or not str(dependency.dependency_id).strip():
        issues.append(
            _issue(
                "missing_dependency_id",
                "ObjectiveDependency.dependency_id is required.",
            )
        )

    if not dependency.source_objective_id or not str(
        dependency.source_objective_id
    ).strip():
        issues.append(
            _issue(
                "missing_source",
                "ObjectiveDependency.source_objective_id is required.",
            )
        )

    if not dependency.target_objective_id or not str(
        dependency.target_objective_id
    ).strip():
        issues.append(
            _issue(
                "missing_target",
                "ObjectiveDependency.target_objective_id is required.",
            )
        )

    if not isinstance(dependency.kind, ObjectiveDependencyKind):
        issues.append(
            _issue(
                "invalid_dependency_kind",
                f"Unknown dependency kind {dependency.kind!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_objective_summary(summary: ObjectiveSummary | None) -> ValidationResult:
    """Validate a :class:`ObjectiveSummary`: counts, state, priority."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if summary.objective_kind is not None and not isinstance(summary.objective_kind, ObjectiveKind):
        issues.append(
            _issue(
                "invalid_objective_kind",
                f"Unknown objective kind {summary.objective_kind!r}.",
            )
        )

    if not isinstance(summary.current_state, ObjectiveState):
        issues.append(
            _issue("invalid_state", f"Unknown state {summary.current_state!r}.")
        )

    if not isinstance(summary.priority, ObjectivePriority):
        issues.append(
            _issue("invalid_priority", f"Unknown priority {summary.priority!r}.")
        )

    for name in (
        "dependency_count",
        "linked_workflow_count",
        "linked_plan_count",
        "linked_decision_count",
        "linked_investigation_count",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"ObjectiveSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: ObjectiveSummary, computed: ObjectiveSummary) -> bool:
    return (
        stored.objective_id == computed.objective_id
        and stored.objective_kind == computed.objective_kind
        and stored.current_state == computed.current_state
        and stored.priority == computed.priority
        and stored.dependency_count == computed.dependency_count
        and stored.linked_workflow_count == computed.linked_workflow_count
        and stored.linked_plan_count == computed.linked_plan_count
        and stored.linked_decision_count == computed.linked_decision_count
        and stored.linked_investigation_count == computed.linked_investigation_count
    )


def validate_objective(objective: Objective | None) -> ValidationResult:
    """Validate an :class:`Objective`: identity, state, dependencies, summary."""
    if objective is None:
        return ValidationResult.fail(
            _issue("missing_objective", "Objective must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not objective.objective_id or not objective.objective_id.startswith("objective_"):
        issues.append(
            _issue("invalid_objective_id", "objective_id must be an 'objective_' id.")
        )

    if not objective.investigation_id or not str(objective.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if not isinstance(objective.objective_kind, ObjectiveKind):
        issues.append(
            _issue(
                "invalid_objective_kind",
                f"Unknown objective kind {objective.objective_kind!r}.",
            )
        )

    if normalize_investigation_id(objective.investigation_id):
        expected = _canonical_objective_id(
            objective.investigation_id,
            objective.objective_kind,
            schema_version=objective.schema_version,
        )
        if objective.objective_id != expected:
            issues.append(
                _issue(
                    "objective_id_mismatch",
                    f"objective_id {objective.objective_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(objective.state, ObjectiveState):
        issues.append(_issue("invalid_state", f"Unknown state {objective.state!r}."))

    if not isinstance(objective.priority, ObjectivePriority):
        issues.append(
            _issue("invalid_priority", f"Unknown priority {objective.priority!r}.")
        )

    # Dependency integrity.
    dependency_ids: set[str] = set()
    for i, dependency in enumerate(objective.dependencies):
        dependency_result = validate_objective_dependency(dependency)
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
        if dependency.source_objective_id != objective.objective_id:
            issues.append(
                _issue(
                    "dependency_source_mismatch",
                    "A dependency's source must be the objective itself.",
                )
            )
        if dependency.target_objective_id == objective.objective_id:
            issues.append(
                _issue("self_dependency", "An objective must not depend on itself.")
            )

    # Reference integrity.
    reference_ids: set[str] = set()
    for i, reference in enumerate(objective.references):
        reference_result = validate_objective_reference(reference)
        for issue in reference_result.issues:
            issues.append(_issue(issue.code, f"Reference {i}: {issue.message}"))
        if reference.reference_id in reference_ids:
            issues.append(
                _issue(
                    "duplicate_reference_id",
                    f"Duplicate reference_id {reference.reference_id!r}.",
                )
            )
        reference_ids.add(reference.reference_id)

    # Summary consistency.
    computed_summary = compute_summary(objective)
    if not _summary_fields_match(objective.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Objective.summary must match the derived summary.",
            )
        )
    summary_result = validate_objective_summary(objective.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
