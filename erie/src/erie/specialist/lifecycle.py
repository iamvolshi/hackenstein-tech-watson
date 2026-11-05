"""Specialist-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no orchestration,
no delegation, no scheduling.

Specialists consume the Runtime. They never mutate Agents, never execute engine
capabilities, never invoke LLMs, never orchestrate, and never schedule work.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.specialist.exceptions import (
    SpecialistCompositionError,
    SpecialistValidationError,
)
from erie.specialist.identity import (
    canonical_specialist_id as _canonical_specialist_id,
)
from erie.specialist.identity import specialist_identity
from erie.specialist.models import (
    Specialist,
    SpecialistAssignment,
    SpecialistAvailability,
    SpecialistExpertise,
    SpecialistIdentity,
    SpecialistProfile,
    SpecialistSummary,
)
from erie.specialist.validation import (
    compute_summary,
    validate_specialist,
    validate_specialist_assignment,
    validate_specialist_expertise,
    validate_specialist_identity,
    validate_specialist_summary,
)

__all__ = [
    "create_specialist",
    "create_identity",
    "attach_agent",
    "add_expertise",
    "assign",
    "change_availability",
    "derive_summary",
    "validate",
]


def create_identity(
    agent_id: str,
    profile: SpecialistProfile,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic specialist_id.

    Raises :class:`SpecialistIdentityError` if the inputs are not stable.
    """
    return _canonical_specialist_id(agent_id, profile, schema_version=schema_version)


def _rebuild_specialist(specialist: Specialist, **overrides: Any) -> Specialist:
    """Return a new Specialist with selected fields overridden (immutable)."""
    return Specialist(
        specialist_id=overrides.get("specialist_id", specialist.specialist_id),
        agent_id=overrides.get("agent_id", specialist.agent_id),
        profile=overrides.get("profile", specialist.profile),
        availability=overrides.get("availability", specialist.availability),
        expertise=overrides.get("expertise", specialist.expertise),
        assignments=overrides.get("assignments", specialist.assignments),
        summary=overrides.get("summary", specialist.summary),
        metadata=deepcopy(overrides.get("metadata", specialist.metadata)),
        schema_version=overrides.get("schema_version", specialist.schema_version),
    )


def _finalize(specialist: Specialist) -> Specialist:
    """Rebuild a specialist with its derived summary and validate it."""
    rebuilt = _rebuild_specialist(specialist, summary=compute_summary(specialist))

    result = validate_specialist(rebuilt)
    if not result.valid:
        raise SpecialistValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_specialist(
    agent_id: str,
    profile: SpecialistProfile,
    *,
    availability: SpecialistAvailability = SpecialistAvailability.AVAILABLE,
    expertise: tuple[SpecialistExpertise, ...] | None = None,
    assignments: tuple[SpecialistAssignment, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Specialist:
    """Create a deterministic :class:`Specialist` for an agent and profile."""
    if not agent_id or not str(agent_id).strip():
        raise SpecialistCompositionError("An agent id is required.")
    if not isinstance(profile, SpecialistProfile):
        raise SpecialistCompositionError(f"Invalid profile {profile!r}.")
    if not isinstance(availability, SpecialistAvailability):
        raise SpecialistCompositionError(f"Invalid availability {availability!r}.")

    identity = specialist_identity(agent_id, profile, schema_version=schema_version)

    specialist = Specialist(
        specialist_id=identity.specialist_id,
        agent_id=identity.agent_id,
        profile=identity.profile,
        availability=availability,
        expertise=tuple(expertise) if expertise is not None else (),
        assignments=tuple(assignments) if assignments is not None else (),
        summary=SpecialistSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(specialist)


def attach_agent(specialist: Specialist, agent_id: str) -> Specialist:
    """Return a new :class:`Specialist` referencing a different Agent.

    Because identity includes the agent id, rebinding the agent produces a new
    specialist identity. The profile, expertise, and assignments are preserved.
    """
    if specialist is None:
        raise SpecialistCompositionError("Cannot attach to a None specialist.")
    if not agent_id or not str(agent_id).strip():
        raise SpecialistCompositionError("An agent id is required.")

    identity = specialist_identity(
        agent_id, specialist.profile, schema_version=specialist.schema_version
    )

    return _finalize(
        _rebuild_specialist(
            specialist,
            specialist_id=identity.specialist_id,
            agent_id=identity.agent_id,
        )
    )


def add_expertise(
    specialist: Specialist,
    expertise: SpecialistExpertise,
) -> Specialist:
    """Return a new :class:`Specialist` with an expertise added.

    If an expertise with the same ``expertise_id`` exists, the existing one is
    replaced. Expertise is descriptive only.
    """
    if specialist is None:
        raise SpecialistCompositionError("Cannot add expertise to None.")
    if expertise is None:
        raise SpecialistCompositionError("Cannot add None expertise.")

    expertise_result = validate_specialist_expertise(expertise)
    if not expertise_result.valid:
        raise SpecialistCompositionError(
            "; ".join(i.message for i in expertise_result.issues)
        )

    new_expertise: list[SpecialistExpertise] = []
    seen = False
    for existing in specialist.expertise:
        if existing.expertise_id == expertise.expertise_id:
            new_expertise.append(expertise)
            seen = True
        else:
            new_expertise.append(existing)
    if not seen:
        new_expertise.append(expertise)

    return _finalize(_rebuild_specialist(specialist, expertise=tuple(new_expertise)))


def assign(specialist: Specialist, assignment: SpecialistAssignment) -> Specialist:
    """Return a new :class:`Specialist` with an assignment added.

    If an assignment with the same ``assignment_id`` exists, the existing one
    is replaced. Assignments never schedule work and never execute work.
    """
    if specialist is None:
        raise SpecialistCompositionError("Cannot assign a None specialist.")
    if assignment is None:
        raise SpecialistCompositionError("Cannot assign None.")

    assignment_result = validate_specialist_assignment(assignment)
    if not assignment_result.valid:
        raise SpecialistCompositionError(
            "; ".join(i.message for i in assignment_result.issues)
        )

    new_assignments: list[SpecialistAssignment] = []
    seen = False
    for existing in specialist.assignments:
        if existing.assignment_id == assignment.assignment_id:
            new_assignments.append(assignment)
            seen = True
        else:
            new_assignments.append(existing)
    if not seen:
        new_assignments.append(assignment)

    return _finalize(
        _rebuild_specialist(specialist, assignments=tuple(new_assignments))
    )


def change_availability(
    specialist: Specialist,
    availability: SpecialistAvailability,
) -> Specialist:
    """Return a new :class:`Specialist` with its availability changed.

    Availability is independent of AgentState — it is semantic only.
    """
    if specialist is None:
        raise SpecialistCompositionError("Cannot change availability on None.")
    if not isinstance(availability, SpecialistAvailability):
        raise SpecialistCompositionError(f"Invalid availability {availability!r}.")

    return _finalize(_rebuild_specialist(specialist, availability=availability))


def derive_summary(specialist: Specialist) -> SpecialistSummary:
    """Derive the immutable :class:`SpecialistSummary` for a specialist.

    Summary is derived only.
    """
    if specialist is None:
        raise SpecialistCompositionError("Cannot derive a summary for None.")
    return compute_summary(specialist)


def validate(
    obj: (
        Specialist
        | SpecialistExpertise
        | SpecialistAssignment
        | SpecialistSummary
        | SpecialistIdentity
        | None
    ),
) -> Any:
    """Validate a specialist object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.specialist.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Specialist):
        return validate_specialist(obj)
    if isinstance(obj, SpecialistExpertise):
        return validate_specialist_expertise(obj)
    if isinstance(obj, SpecialistAssignment):
        return validate_specialist_assignment(obj)
    if isinstance(obj, SpecialistSummary):
        return validate_specialist_summary(obj)
    if isinstance(obj, SpecialistIdentity):
        return validate_specialist_identity(obj)
    return ValidationResult.ok()
