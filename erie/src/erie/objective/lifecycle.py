"""Objective-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no scheduling, no
execution, no agents.

The Objective engine defines engine intent independently of planning, workflow,
and execution. Objectives never perform work and never schedule work.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.objective.exceptions import (
    ObjectiveCompositionError,
    ObjectiveStateError,
    ObjectiveValidationError,
)
from erie.objective.identity import (
    canonical_objective_id as _canonical_objective_id,
)
from erie.objective.identity import objective_identity
from erie.objective.models import (
    Objective,
    ObjectiveDependency,
    ObjectiveIdentity,
    ObjectiveKind,
    ObjectivePriority,
    ObjectiveReference,
    ObjectiveReferenceKind,
    ObjectiveState,
    ObjectiveSummary,
)
from erie.objective.validation import (
    compute_summary,
    validate_objective,
    validate_objective_dependency,
    validate_objective_identity,
    validate_objective_reference,
    validate_objective_summary,
    validate_state_transition,
)

__all__ = [
    "create_objective",
    "create_identity",
    "link_plan",
    "link_workflow",
    "link_decision",
    "link_investigation",
    "add_reference",
    "add_dependency",
    "change_state",
    "change_priority",
    "derive_summary",
    "validate",
]


def create_identity(
    investigation_id: str,
    objective_kind: ObjectiveKind,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic objective_id.

    Raises :class:`ObjectiveIdentityError` if the inputs are not stable.
    """
    return _canonical_objective_id(
        investigation_id, objective_kind, schema_version=schema_version
    )


def _rebuild_objective(objective: Objective, **overrides: Any) -> Objective:
    """Return a new Objective with selected fields overridden (immutable)."""
    return Objective(
        objective_id=overrides.get("objective_id", objective.objective_id),
        investigation_id=overrides.get("investigation_id", objective.investigation_id),
        objective_kind=overrides.get("objective_kind", objective.objective_kind),
        description=overrides.get("description", objective.description),
        state=overrides.get("state", objective.state),
        priority=overrides.get("priority", objective.priority),
        dependencies=overrides.get("dependencies", objective.dependencies),
        references=overrides.get("references", objective.references),
        summary=overrides.get("summary", objective.summary),
        metadata=deepcopy(overrides.get("metadata", objective.metadata)),
        schema_version=overrides.get("schema_version", objective.schema_version),
    )


def _finalize(objective: Objective) -> Objective:
    """Rebuild an objective with its derived summary and validate it."""
    rebuilt = _rebuild_objective(objective, summary=compute_summary(objective))

    result = validate_objective(rebuilt)
    if not result.valid:
        raise ObjectiveValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_objective(
    investigation_id: str,
    objective_kind: ObjectiveKind,
    *,
    description: str = "",
    priority: ObjectivePriority = ObjectivePriority.MEDIUM,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Objective:
    """Create a deterministic :class:`Objective` for an investigation."""
    if not investigation_id or not str(investigation_id).strip():
        raise ObjectiveCompositionError("An investigation id is required.")
    if not isinstance(objective_kind, ObjectiveKind):
        raise ObjectiveCompositionError(f"Invalid objective kind {objective_kind!r}.")
    if not isinstance(priority, ObjectivePriority):
        raise ObjectiveCompositionError(f"Invalid priority {priority!r}.")

    identity = objective_identity(
        investigation_id, objective_kind, schema_version=schema_version
    )

    objective = Objective(
        objective_id=identity.objective_id,
        investigation_id=identity.investigation_id,
        objective_kind=identity.objective_kind,
        description=description,
        state=ObjectiveState.DEFINED,
        priority=priority,
        dependencies=(),
        references=(),
        summary=ObjectiveSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(objective)


def _link_reference(
    objective: Objective,
    kind: ObjectiveReferenceKind,
    reference: str,
    *,
    reference_id: str | None,
    description: str | None,
) -> Objective:
    if not reference or not str(reference).strip():
        raise ObjectiveCompositionError(f"A reference is required to link a {kind.value}.")

    resolved_reference_id = (
        reference_id if reference_id is not None else f"ref_{kind.value}_{reference}"
    )
    new_reference = ObjectiveReference(
        reference_id=resolved_reference_id,
        kind=kind,
        reference=reference,
        description=description if description is not None else "",
    )

    reference_result = validate_objective_reference(new_reference)
    if not reference_result.valid:
        raise ObjectiveCompositionError(
            "; ".join(i.message for i in reference_result.issues)
        )

    retained = [
        existing
        for existing in objective.references
        if not (existing.kind == kind and existing.reference == reference)
    ]
    new_references = tuple(retained) + (new_reference,)
    return _finalize(_rebuild_objective(objective, references=new_references))


def link_plan(
    objective: Objective,
    reference: str,
    *,
    reference_id: str | None = None,
    description: str | None = None,
) -> Objective:
    """Return a new :class:`Objective` with a plan linked (immutable)."""
    if objective is None:
        raise ObjectiveCompositionError("Cannot link to a None objective.")
    return _link_reference(
        objective, ObjectiveReferenceKind.PLAN, reference,
        reference_id=reference_id, description=description,
    )


def link_workflow(
    objective: Objective,
    reference: str,
    *,
    reference_id: str | None = None,
    description: str | None = None,
) -> Objective:
    """Return a new :class:`Objective` with a workflow linked (immutable)."""
    if objective is None:
        raise ObjectiveCompositionError("Cannot link to a None objective.")
    return _link_reference(
        objective, ObjectiveReferenceKind.WORKFLOW, reference,
        reference_id=reference_id, description=description,
    )


def link_decision(
    objective: Objective,
    reference: str,
    *,
    reference_id: str | None = None,
    description: str | None = None,
) -> Objective:
    """Return a new :class:`Objective` with a decision linked (immutable)."""
    if objective is None:
        raise ObjectiveCompositionError("Cannot link to a None objective.")
    return _link_reference(
        objective, ObjectiveReferenceKind.DECISION, reference,
        reference_id=reference_id, description=description,
    )


def link_investigation(
    objective: Objective,
    reference: str,
    *,
    reference_id: str | None = None,
    description: str | None = None,
) -> Objective:
    """Return a new :class:`Objective` with an investigation linked (immutable)."""
    if objective is None:
        raise ObjectiveCompositionError("Cannot link to a None objective.")
    return _link_reference(
        objective, ObjectiveReferenceKind.INVESTIGATION, reference,
        reference_id=reference_id, description=description,
    )


def add_reference(
    objective: Objective,
    reference: ObjectiveReference,
) -> Objective:
    """Return a new :class:`Objective` with a reference added (immutable).

    If a reference with the same ``reference_id`` exists, the existing one is
    replaced.
    """
    if objective is None:
        raise ObjectiveCompositionError("Cannot add a reference to None.")
    if reference is None:
        raise ObjectiveCompositionError("Cannot add a None reference.")

    reference_result = validate_objective_reference(reference)
    if not reference_result.valid:
        raise ObjectiveCompositionError(
            "; ".join(i.message for i in reference_result.issues)
        )

    new_references: list[ObjectiveReference] = []
    seen = False
    for existing in objective.references:
        if existing.reference_id == reference.reference_id:
            new_references.append(reference)
            seen = True
        else:
            new_references.append(existing)
    if not seen:
        new_references.append(reference)

    return _finalize(_rebuild_objective(objective, references=tuple(new_references)))


def add_dependency(
    objective: Objective,
    dependency: ObjectiveDependency,
) -> Objective:
    """Return a new :class:`Objective` with a dependency added (immutable).

    The dependency's source must be this objective; the target must be another
    objective. If a dependency with the same ``dependency_id`` exists, the
    existing one is replaced.
    """
    if objective is None:
        raise ObjectiveCompositionError("Cannot add a dependency to None.")
    if dependency is None:
        raise ObjectiveCompositionError("Cannot add a None dependency.")

    dependency_result = validate_objective_dependency(dependency)
    if not dependency_result.valid:
        raise ObjectiveCompositionError(
            "; ".join(i.message for i in dependency_result.issues)
        )

    if dependency.source_objective_id != objective.objective_id:
        raise ObjectiveCompositionError(
            "A dependency's source must be the objective itself."
        )
    if dependency.target_objective_id == objective.objective_id:
        raise ObjectiveCompositionError("An objective must not depend on itself.")

    new_dependencies: list[ObjectiveDependency] = []
    seen = False
    for existing in objective.dependencies:
        if existing.dependency_id == dependency.dependency_id:
            new_dependencies.append(dependency)
            seen = True
        else:
            new_dependencies.append(existing)
    if not seen:
        new_dependencies.append(dependency)

    return _finalize(
        _rebuild_objective(objective, dependencies=tuple(new_dependencies))
    )


def change_state(
    objective: Objective,
    state: ObjectiveState,
) -> Objective:
    """Return a new :class:`Objective` advanced to ``state`` (immutable).

    Transitions are validated; terminal states are never regressed.
    """
    if objective is None:
        raise ObjectiveCompositionError("Cannot change state on None.")

    transition = validate_state_transition(objective.state, state)
    if not transition.valid:
        raise ObjectiveStateError("; ".join(i.message for i in transition.issues))

    return _finalize(_rebuild_objective(objective, state=state))


def change_priority(
    objective: Objective,
    priority: ObjectivePriority,
) -> Objective:
    """Return a new :class:`Objective` with its priority changed (immutable)."""
    if objective is None:
        raise ObjectiveCompositionError("Cannot change priority on None.")
    if not isinstance(priority, ObjectivePriority):
        raise ObjectiveCompositionError(f"Invalid priority {priority!r}.")

    return _finalize(_rebuild_objective(objective, priority=priority))


def derive_summary(objective: Objective) -> ObjectiveSummary:
    """Derive the immutable :class:`ObjectiveSummary` for an objective.

    Summary is derived only.
    """
    if objective is None:
        raise ObjectiveCompositionError("Cannot derive a summary for None.")
    return compute_summary(objective)


def validate(
    obj: (
        Objective
        | ObjectiveReference
        | ObjectiveDependency
        | ObjectiveSummary
        | ObjectiveIdentity
        | None
    ),
) -> Any:
    """Validate an objective object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.objective.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Objective):
        return validate_objective(obj)
    if isinstance(obj, ObjectiveReference):
        return validate_objective_reference(obj)
    if isinstance(obj, ObjectiveDependency):
        return validate_objective_dependency(obj)
    if isinstance(obj, ObjectiveSummary):
        return validate_objective_summary(obj)
    if isinstance(obj, ObjectiveIdentity):
        return validate_objective_identity(obj)
    return ValidationResult.ok()
