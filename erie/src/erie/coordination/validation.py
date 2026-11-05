"""Coordination-domain validation.

Engine invariants only. No infrastructure validation, no scheduling checks.
Validation recomputes deterministic identity and checks structural invariants:
unique members, dependency integrity, objective consistency, state
consistency, and summary consistency.

Terminal states (complete, failed, cancelled) are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.coordination.identity import (
    canonical_coordination_id as _canonical_coordination_id,
)
from erie.coordination.identity import (
    normalize_objective_id,
)
from erie.coordination.models import (
    Coordination,
    CoordinationDependency,
    CoordinationDependencyKind,
    CoordinationGroup,
    CoordinationIdentity,
    CoordinationMember,
    CoordinationMemberKind,
    CoordinationObjective,
    CoordinationObjectiveKind,
    CoordinationRole,
    CoordinationState,
    CoordinationSummary,
)

__all__ = [
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "is_valid_state_transition",
    "validate_state_transition",
    "validate_coordination",
    "validate_coordination_identity",
    "validate_coordination_objective",
    "validate_coordination_member",
    "validate_coordination_dependency",
    "validate_coordination_group",
    "validate_coordination_summary",
]


STATE_TRANSITIONS: dict[CoordinationState, frozenset[CoordinationState]] = {
    CoordinationState.FORMING: frozenset({CoordinationState.ACTIVE, CoordinationState.CANCELLED}),
    CoordinationState.ACTIVE: frozenset({CoordinationState.WAITING, CoordinationState.BLOCKED, CoordinationState.COMPLETE, CoordinationState.FAILED, CoordinationState.CANCELLED}),
    CoordinationState.WAITING: frozenset({CoordinationState.ACTIVE, CoordinationState.BLOCKED, CoordinationState.CANCELLED}),
    CoordinationState.BLOCKED: frozenset({CoordinationState.ACTIVE, CoordinationState.WAITING, CoordinationState.CANCELLED}),
    CoordinationState.COMPLETE: frozenset(),
    CoordinationState.FAILED: frozenset(),
    CoordinationState.CANCELLED: frozenset(),
}


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a coordination object."""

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
    current: CoordinationState, next_state: CoordinationState
) -> bool:
    """True if ``next_state`` is a valid transition from ``current``."""
    return (
        isinstance(current, CoordinationState)
        and isinstance(next_state, CoordinationState)
        and next_state in STATE_TRANSITIONS[current]
    )


def validate_state_transition(
    current: CoordinationState, next_state: CoordinationState
) -> ValidationResult:
    """Validate a single coordination state transition."""
    issues: list[ValidationIssue] = []

    if not isinstance(current, CoordinationState):
        issues.append(_issue("invalid_state", f"Unknown state {current!r}."))
    if not isinstance(next_state, CoordinationState):
        issues.append(_issue("invalid_state", f"Unknown state {next_state!r}."))

    if not issues and not is_valid_state_transition(current, next_state):
        issues.append(
            _issue(
                "invalid_transition",
                f"State {current.value} -> {next_state.value} is not a valid transition.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_summary(coordination: Coordination) -> CoordinationSummary:
    """Derive the coordination summary deterministically from a coordination."""
    members = coordination.group.members
    return CoordinationSummary(
        coordination_id=coordination.coordination_id,
        member_count=len(members),
        completed_members=sum(
            1 for member in members if member.state == CoordinationState.COMPLETE
        ),
        blocked_members=sum(
            1 for member in members if member.state == CoordinationState.BLOCKED
        ),
        failed_members=sum(
            1 for member in members if member.state == CoordinationState.FAILED
        ),
        dependency_count=len(coordination.dependencies),
        overall_state=coordination.state,
    )


def validate_coordination_identity(
    identity: CoordinationIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`CoordinationIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "CoordinationIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.coordination_id or not identity.coordination_id.startswith(
        "coordination_"
    ):
        issues.append(
            _issue(
                "invalid_coordination_id",
                "coordination_id must be a 'coordination_' id.",
            )
        )

    if not identity.objective_id or not str(identity.objective_id).strip():
        issues.append(
            _issue("missing_objective_id", "objective_id must be non-empty.")
        )

    if normalize_objective_id(identity.objective_id):
        expected = _canonical_coordination_id(
            identity.objective_id, schema_version=identity.schema_version
        )
        if identity.coordination_id != expected:
            issues.append(
                _issue(
                    "coordination_id_mismatch",
                    f"coordination_id {identity.coordination_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_coordination_objective(
    objective: CoordinationObjective | None,
) -> ValidationResult:
    """Validate a :class:`CoordinationObjective`: id, kind."""
    if objective is None:
        return ValidationResult.fail(
            _issue("missing_objective", "CoordinationObjective must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not objective.objective_id or not str(objective.objective_id).strip():
        issues.append(
            _issue(
                "missing_objective_id",
                "CoordinationObjective.objective_id is required.",
            )
        )

    if not isinstance(objective.kind, CoordinationObjectiveKind):
        issues.append(
            _issue(
                "invalid_objective_kind",
                f"Unknown objective kind {objective.kind!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_coordination_member(
    member: CoordinationMember | None,
) -> ValidationResult:
    """Validate a :class:`CoordinationMember`: id, kind, reference, role, state."""
    if member is None:
        return ValidationResult.fail(
            _issue("missing_member", "CoordinationMember must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not member.member_id or not str(member.member_id).strip():
        issues.append(_issue("missing_member_id", "CoordinationMember.member_id is required."))

    if not isinstance(member.kind, CoordinationMemberKind):
        issues.append(_issue("invalid_kind", f"Unknown member kind {member.kind!r}."))

    if not member.reference or not str(member.reference).strip():
        issues.append(
            _issue("missing_reference", "CoordinationMember.reference is required.")
        )

    if not isinstance(member.role, CoordinationRole):
        issues.append(_issue("invalid_role", f"Unknown role {member.role!r}."))

    if not isinstance(member.state, CoordinationState):
        issues.append(_issue("invalid_state", f"Unknown state {member.state!r}."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_coordination_dependency(
    dependency: CoordinationDependency | None,
) -> ValidationResult:
    """Validate a :class:`CoordinationDependency`: id, endpoints, kind."""
    if dependency is None:
        return ValidationResult.fail(
            _issue("missing_dependency", "CoordinationDependency must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not dependency.dependency_id or not str(dependency.dependency_id).strip():
        issues.append(
            _issue(
                "missing_dependency_id",
                "CoordinationDependency.dependency_id is required.",
            )
        )

    if not dependency.source_member_id or not str(dependency.source_member_id).strip():
        issues.append(
            _issue(
                "missing_source",
                "CoordinationDependency.source_member_id is required.",
            )
        )

    if not dependency.target_member_id or not str(dependency.target_member_id).strip():
        issues.append(
            _issue(
                "missing_target",
                "CoordinationDependency.target_member_id is required.",
            )
        )

    if not isinstance(dependency.kind, CoordinationDependencyKind):
        issues.append(
            _issue(
                "invalid_dependency_kind",
                f"Unknown dependency kind {dependency.kind!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_coordination_group(group: CoordinationGroup | None) -> ValidationResult:
    """Validate a :class:`CoordinationGroup`: id and member integrity."""
    if group is None:
        return ValidationResult.fail(
            _issue("missing_group", "CoordinationGroup must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not group.group_id or not str(group.group_id).strip():
        issues.append(_issue("missing_group_id", "CoordinationGroup.group_id is required."))

    member_ids: set[str] = set()
    for i, member in enumerate(group.members):
        member_result = validate_coordination_member(member)
        for issue in member_result.issues:
            issues.append(_issue(issue.code, f"Member {i}: {issue.message}"))
        if member.member_id in member_ids:
            issues.append(
                _issue("duplicate_member_id", f"Duplicate member_id {member.member_id!r}.")
            )
        member_ids.add(member.member_id)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_coordination_summary(
    summary: CoordinationSummary | None,
) -> ValidationResult:
    """Validate a :class:`CoordinationSummary`: counts and state."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.overall_state, CoordinationState):
        issues.append(
            _issue(
                "invalid_state",
                f"Unknown state {summary.overall_state!r}.",
            )
        )

    for name in (
        "member_count",
        "completed_members",
        "blocked_members",
        "failed_members",
        "dependency_count",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"CoordinationSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: CoordinationSummary, computed: CoordinationSummary) -> bool:
    return (
        stored.coordination_id == computed.coordination_id
        and stored.member_count == computed.member_count
        and stored.completed_members == computed.completed_members
        and stored.blocked_members == computed.blocked_members
        and stored.failed_members == computed.failed_members
        and stored.dependency_count == computed.dependency_count
        and stored.overall_state == computed.overall_state
    )


def validate_coordination(coordination: Coordination | None) -> ValidationResult:
    """Validate a :class:`Coordination`: identity, objective, group, summary."""
    if coordination is None:
        return ValidationResult.fail(
            _issue("missing_coordination", "Coordination must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not coordination.coordination_id or not coordination.coordination_id.startswith(
        "coordination_"
    ):
        issues.append(
            _issue(
                "invalid_coordination_id",
                "coordination_id must be a 'coordination_' id.",
            )
        )

    if normalize_objective_id(coordination.objective.objective_id):
        expected = _canonical_coordination_id(
            coordination.objective.objective_id,
            schema_version=coordination.schema_version,
        )
        if coordination.coordination_id != expected:
            issues.append(
                _issue(
                    "coordination_id_mismatch",
                    f"coordination_id {coordination.coordination_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    objective_result = validate_coordination_objective(coordination.objective)
    for issue in objective_result.issues:
        issues.append(issue)

    if not isinstance(coordination.state, CoordinationState):
        issues.append(_issue("invalid_state", f"Unknown state {coordination.state!r}."))

    group_result = validate_coordination_group(coordination.group)
    for issue in group_result.issues:
        issues.append(issue)

    member_ids = {member.member_id for member in coordination.group.members}

    dependency_ids: set[str] = set()
    for i, dependency in enumerate(coordination.dependencies):
        dependency_result = validate_coordination_dependency(dependency)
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
        if dependency.source_member_id not in member_ids:
            issues.append(
                _issue(
                    "dependency_unknown_source",
                    "A dependency references an unknown source member.",
                )
            )
        if dependency.target_member_id not in member_ids:
            issues.append(
                _issue(
                    "dependency_unknown_target",
                    "A dependency references an unknown target member.",
                )
            )
        if dependency.source_member_id == dependency.target_member_id:
            issues.append(
                _issue("self_dependency", "A dependency must not reference itself.")
            )

    # State consistency: a complete coordination requires all members complete.
    if coordination.state == CoordinationState.COMPLETE and member_ids:
        incomplete = sorted(
            member.member_id
            for member in coordination.group.members
            if member.state != CoordinationState.COMPLETE
        )
        if incomplete:
            issues.append(
                _issue(
                    "incomplete_members_on_complete",
                    f"Complete coordination has incomplete members: {incomplete}.",
                )
            )

    # Summary consistency.
    computed_summary = compute_summary(coordination)
    if not _summary_fields_match(coordination.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Coordination.summary must match the derived summary.",
            )
        )
    summary_result = validate_coordination_summary(coordination.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
