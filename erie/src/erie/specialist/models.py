"""Specialist-domain models.

The Specialist Domain models specialized runtime Agents. A Specialist is an
Agent with a declared area of expertise. It references exactly one Agent and
never duplicates Agent state. It does not introduce new engine semantics, does
not execute work — it describes specialization only.

Specialists reference the runtime and engine domains (agent, runtime,
capability, session, context, objective, workflow, decision, investigation)
but own none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or randomness.
Profiles are semantic — they never determine execution. Availability is
independent of AgentState.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class SpecialistProfile(StrEnum):
    """Descriptive specialization of an agent.

    Profiles are semantic — they never determine execution.
    """

    EVIDENCE_ANALYST = "evidence_analyst"
    REASONING_SPECIALIST = "reasoning_specialist"
    ENTITY_RESOLUTION_SPECIALIST = "entity_resolution_specialist"
    RELATIONSHIP_ANALYST = "relationship_analyst"
    POLICY_SPECIALIST = "policy_specialist"
    PLANNING_SPECIALIST = "planning_specialist"
    ASSESSMENT_SPECIALIST = "assessment_specialist"
    INVESTIGATION_SPECIALIST = "investigation_specialist"


class SpecialistAvailability(StrEnum):
    """Semantic availability of a specialist.

    Availability is independent of AgentState — an Agent may be idle but
    unavailable, and a Specialist may be available while assigned.
    """

    AVAILABLE = "available"
    BUSY = "busy"
    RESERVED = "reserved"
    UNAVAILABLE = "unavailable"
    OFFLINE = "offline"


class SpecialistAssignmentKind(StrEnum):
    """Kind of engine object a specialist assignment references."""

    OBJECTIVE = "objective"
    WORKFLOW = "workflow"
    DECISION = "decision"
    INVESTIGATION = "investigation"
    SESSION = "session"


@dataclass(frozen=True)
class SpecialistExpertise:
    """A declared area of expertise.

    References a Capability object — never duplicates it. Expertise is
    descriptive only.
    """

    expertise_id: str
    capability_reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.expertise_id or not str(self.expertise_id).strip():
            raise ValueError("SpecialistExpertise.expertise_id is required.")
        if not self.capability_reference or not str(self.capability_reference).strip():
            raise ValueError(
                "SpecialistExpertise.capability_reference is required."
            )


@dataclass(frozen=True)
class SpecialistAssignment:
    """A specialization-specific assignment.

    References only — assignments never schedule work and never execute work.
    """

    assignment_id: str
    kind: SpecialistAssignmentKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.assignment_id or not str(self.assignment_id).strip():
            raise ValueError("SpecialistAssignment.assignment_id is required.")
        if not isinstance(self.kind, SpecialistAssignmentKind):
            raise ValueError(
                f"SpecialistAssignment.kind is invalid: {self.kind!r}."
            )
        if not self.reference or not str(self.reference).strip():
            raise ValueError("SpecialistAssignment.reference is required.")


@dataclass(frozen=True)
class SpecialistSummary:
    """Immutable, derived summary of a specialist.

    Contains only derived specialist information.
    """

    specialist_id: str = ""
    profile: SpecialistProfile | None = None
    expertise_count: int = 0
    assignment_count: int = 0
    availability: SpecialistAvailability = SpecialistAvailability.AVAILABLE
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.profile is not None and not isinstance(self.profile, SpecialistProfile):
            raise ValueError(f"SpecialistSummary.profile is invalid: {self.profile!r}.")
        if not isinstance(self.availability, SpecialistAvailability):
            raise ValueError(
                f"SpecialistSummary.availability is invalid: {self.availability!r}."
            )
        for name in ("expertise_count", "assignment_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"SpecialistSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class SpecialistIdentity:
    """The deterministic identity bundle for a specialist.

    ``specialist_id`` is derived from the agent id + profile + schema version.
    Never a UUID, timestamp, runtime state, or randomness.
    """

    specialist_id: str
    agent_id: str
    profile: SpecialistProfile
    schema_version: int = 1


@dataclass(frozen=True)
class Specialist:
    """A complete, immutable representation of a specialized Agent.

    References exactly one Agent and never duplicates Agent state. A Specialist
    describes specialization only — it does not execute work.
    """

    specialist_id: str
    agent_id: str
    profile: SpecialistProfile
    availability: SpecialistAvailability = SpecialistAvailability.AVAILABLE
    expertise: tuple[SpecialistExpertise, ...] = ()
    assignments: tuple[SpecialistAssignment, ...] = ()
    summary: SpecialistSummary = field(default_factory=SpecialistSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.specialist_id


__all__ = [
    "Specialist",
    "SpecialistAssignment",
    "SpecialistAssignmentKind",
    "SpecialistAvailability",
    "SpecialistExpertise",
    "SpecialistIdentity",
    "SpecialistProfile",
    "SpecialistSummary",
]
