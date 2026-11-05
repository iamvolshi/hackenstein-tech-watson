"""Coordination-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no scheduling, no agents.

The Coordination engine models how multiple engine objects cooperate toward a
shared objective. It organizes and synchronizes state — it never performs
work, never schedules work, and never invokes agents.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.coordination.exceptions import (
    CoordinationCompositionError,
    CoordinationNotFoundError,
    CoordinationStateError,
    CoordinationValidationError,
)
from erie.coordination.identity import (
    canonical_coordination_id as _canonical_coordination_id,
)
from erie.coordination.identity import coordination_identity
from erie.coordination.models import (
    Coordination,
    CoordinationDependency,
    CoordinationGroup,
    CoordinationIdentity,
    CoordinationMember,
    CoordinationObjective,
    CoordinationObjectiveKind,
    CoordinationRole,
    CoordinationState,
    CoordinationSummary,
)
from erie.coordination.validation import (
    compute_summary,
    validate_coordination,
    validate_coordination_dependency,
    validate_coordination_group,
    validate_coordination_identity,
    validate_coordination_member,
    validate_coordination_objective,
    validate_coordination_summary,
    validate_state_transition,
)

__all__ = [
    "create_coordination",
    "create_identity",
    "add_member",
    "add_dependency",
    "change_state",
    "update_member",
    "derive_summary",
    "validate",
]


def create_identity(
    objective_id: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic coordination_id for an objective.

    Raises :class:`CoordinationIdentityError` if the objective id is missing.
    """
    return _canonical_coordination_id(objective_id, schema_version=schema_version)


def _rebuild_coordination(coordination: Coordination, **overrides: Any) -> Coordination:
    """Return a new Coordination with selected fields overridden (immutable)."""
    return Coordination(
        coordination_id=overrides.get("coordination_id", coordination.coordination_id),
        objective=overrides.get("objective", coordination.objective),
        group=overrides.get("group", coordination.group),
        state=overrides.get("state", coordination.state),
        dependencies=overrides.get("dependencies", coordination.dependencies),
        summary=overrides.get("summary", coordination.summary),
        metadata=deepcopy(overrides.get("metadata", coordination.metadata)),
        schema_version=overrides.get("schema_version", coordination.schema_version),
    )


def _finalize(coordination: Coordination) -> Coordination:
    """Rebuild a coordination with its derived summary and validate it."""
    rebuilt = _rebuild_coordination(
        coordination, summary=compute_summary(coordination)
    )

    result = validate_coordination(rebuilt)
    if not result.valid:
        raise CoordinationValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_coordination(
    objective_id: str,
    objective_kind: CoordinationObjectiveKind,
    *,
    description: str = "",
    group_id: str | None = None,
    members: tuple[CoordinationMember, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Coordination:
    """Create a deterministic :class:`Coordination` for a shared objective."""
    if not objective_id or not str(objective_id).strip():
        raise CoordinationCompositionError("An objective id is required.")

    identity = coordination_identity(objective_id, schema_version=schema_version)

    objective = CoordinationObjective(
        objective_id=identity.objective_id,
        kind=objective_kind,
        description=description,
    )

    objective_result = validate_coordination_objective(objective)
    if not objective_result.valid:
        raise CoordinationCompositionError(
            "; ".join(i.message for i in objective_result.issues)
        )

    group = CoordinationGroup(
        group_id=group_id if group_id is not None else "group_1",
        members=tuple(members) if members is not None else (),
    )

    coordination = Coordination(
        coordination_id=identity.coordination_id,
        objective=objective,
        group=group,
        state=CoordinationState.FORMING,
        dependencies=(),
        summary=CoordinationSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(coordination)


def add_member(
    coordination: Coordination,
    member: CoordinationMember,
) -> Coordination:
    """Return a new :class:`Coordination` with a member added (immutable).

    If a member with the same ``member_id`` exists, the existing one is
    replaced.
    """
    if coordination is None:
        raise CoordinationCompositionError("Cannot add a member to None.")
    if member is None:
        raise CoordinationCompositionError("Cannot add a None member.")

    member_result = validate_coordination_member(member)
    if not member_result.valid:
        raise CoordinationCompositionError(
            "; ".join(i.message for i in member_result.issues)
        )

    new_members: list[CoordinationMember] = []
    seen = False
    for existing in coordination.group.members:
        if existing.member_id == member.member_id:
            new_members.append(member)
            seen = True
        else:
            new_members.append(existing)
    if not seen:
        new_members.append(member)

    group = _rebuild_group(coordination.group, members=tuple(new_members))
    return _finalize(_rebuild_coordination(coordination, group=group))


def _rebuild_group(group: CoordinationGroup, **overrides: Any) -> CoordinationGroup:
    return CoordinationGroup(
        group_id=overrides.get("group_id", group.group_id),
        members=overrides.get("members", group.members),
        metadata=deepcopy(overrides.get("metadata", group.metadata)),
    )


def add_dependency(
    coordination: Coordination,
    dependency: CoordinationDependency,
) -> Coordination:
    """Return a new :class:`Coordination` with a dependency added (immutable).

    Both endpoints must already exist as members. If a dependency with the same
    ``dependency_id`` exists, the existing one is replaced.
    """
    if coordination is None:
        raise CoordinationCompositionError("Cannot add a dependency to None.")
    if dependency is None:
        raise CoordinationCompositionError("Cannot add a None dependency.")

    dependency_result = validate_coordination_dependency(dependency)
    if not dependency_result.valid:
        raise CoordinationCompositionError(
            "; ".join(i.message for i in dependency_result.issues)
        )

    member_ids = {member.member_id for member in coordination.group.members}
    if dependency.source_member_id not in member_ids:
        raise CoordinationCompositionError(
            f"Dependency source {dependency.source_member_id!r} is not a known member."
        )
    if dependency.target_member_id not in member_ids:
        raise CoordinationCompositionError(
            f"Dependency target {dependency.target_member_id!r} is not a known member."
        )

    new_dependencies: list[CoordinationDependency] = []
    seen = False
    for existing in coordination.dependencies:
        if existing.dependency_id == dependency.dependency_id:
            new_dependencies.append(dependency)
            seen = True
        else:
            new_dependencies.append(existing)
    if not seen:
        new_dependencies.append(dependency)

    return _finalize(
        _rebuild_coordination(coordination, dependencies=tuple(new_dependencies))
    )


def _find_member(coordination: Coordination, member_id: str) -> CoordinationMember:
    for member in coordination.group.members:
        if member.member_id == member_id:
            return member
    raise CoordinationNotFoundError(f"Member {member_id!r} not found.")


def change_state(
    coordination: Coordination,
    state: CoordinationState,
) -> Coordination:
    """Return a new :class:`Coordination` advanced to ``state`` (immutable).

    Transitions are validated; terminal states are never regressed.
    """
    if coordination is None:
        raise CoordinationCompositionError("Cannot change state on None.")

    transition = validate_state_transition(coordination.state, state)
    if not transition.valid:
        raise CoordinationStateError("; ".join(i.message for i in transition.issues))

    return _finalize(_rebuild_coordination(coordination, state=state))


def update_member(
    coordination: Coordination,
    member_id: str,
    *,
    state: CoordinationState | None = None,
    role: CoordinationRole | None = None,
) -> Coordination:
    """Return a new :class:`Coordination` with a member updated (immutable).

    ``state`` transitions are validated against the member's current state.
    """
    if coordination is None:
        raise CoordinationCompositionError("Cannot update a member on None.")

    target = _find_member(coordination, member_id)

    new_state = state if state is not None else target.state
    if state is not None:
        transition = validate_state_transition(target.state, new_state)
        if not transition.valid:
            raise CoordinationStateError("; ".join(i.message for i in transition.issues))

    new_role = role if role is not None else target.role

    new_member = CoordinationMember(
        member_id=target.member_id,
        kind=target.kind,
        reference=target.reference,
        role=new_role,
        state=new_state,
        metadata=deepcopy(target.metadata),
    )

    new_members = tuple(
        new_member if member.member_id == member_id else member
        for member in coordination.group.members
    )
    group = _rebuild_group(coordination.group, members=new_members)
    return _finalize(_rebuild_coordination(coordination, group=group))


def derive_summary(coordination: Coordination) -> CoordinationSummary:
    """Derive the immutable :class:`CoordinationSummary` for a coordination.

    Summary is derived only.
    """
    if coordination is None:
        raise CoordinationCompositionError("Cannot derive a summary for None.")
    return compute_summary(coordination)


def validate(
    obj: (
        Coordination
        | CoordinationObjective
        | CoordinationMember
        | CoordinationDependency
        | CoordinationGroup
        | CoordinationSummary
        | CoordinationIdentity
        | None
    ),
) -> Any:
    """Validate a coordination object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.coordination.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Coordination):
        return validate_coordination(obj)
    if isinstance(obj, CoordinationObjective):
        return validate_coordination_objective(obj)
    if isinstance(obj, CoordinationMember):
        return validate_coordination_member(obj)
    if isinstance(obj, CoordinationDependency):
        return validate_coordination_dependency(obj)
    if isinstance(obj, CoordinationGroup):
        return validate_coordination_group(obj)
    if isinstance(obj, CoordinationSummary):
        return validate_coordination_summary(obj)
    if isinstance(obj, CoordinationIdentity):
        return validate_coordination_identity(obj)
    return ValidationResult.ok()
