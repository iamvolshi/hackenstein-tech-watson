"""Coordination-domain models.

The Coordination Domain answers one question:

  "How do multiple engine capabilities relate while pursuing the same
   objective?"

Coordination organizes and synchronizes state — it never performs work, never
schedules work, and never invokes agents. A Coordination represents a shared
objective and groups multiple engine objects (members), each referencing a
Workflow, Plan, Execution, Strategy, Decision, or Assessment.

Coordination references the engine domains (workflow, execution, planning,
strategy, decision, assessment, memory, explanation, investigation) but owns
none of them. Dependencies are semantic — they never schedule execution.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
States are semantic — they never trigger behavior.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class CoordinationState(StrEnum):
    """Semantic state of a coordination or member.

    These are semantic states — they never trigger behavior.
    """

    FORMING = "forming"
    ACTIVE = "active"
    WAITING = "waiting"
    BLOCKED = "blocked"
    COMPLETE = "complete"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CoordinationRole(StrEnum):
    """Semantic role of a member within a coordination."""

    PRIMARY = "primary"
    SUPPORTING = "supporting"
    OBSERVER = "observer"
    DEPENDENT = "dependent"


class CoordinationMemberKind(StrEnum):
    """Kind of engine object a coordination member references."""

    WORKFLOW = "workflow"
    PLAN = "plan"
    EXECUTION = "execution"
    STRATEGY = "strategy"
    DECISION = "decision"
    ASSESSMENT = "assessment"


class CoordinationDependencyKind(StrEnum):
    """Kind of semantic coordination relationship.

    Dependencies never schedule execution.
    """

    REQUIRES = "requires"
    DEPENDS_ON = "depends_on"
    BLOCKED_BY = "blocked_by"
    SYNCHRONIZED_WITH = "synchronized_with"
    INDEPENDENT = "independent"


class CoordinationObjectiveKind(StrEnum):
    """Kind of shared objective a coordination pursues.

    Objectives describe intent only.
    """

    RESOLVE_INVESTIGATION = "resolve_investigation"
    VALIDATE_EVIDENCE = "validate_evidence"
    STRENGTHEN_CONFIDENCE = "strengthen_confidence"
    COMPLETE_WORKFLOW = "complete_workflow"


@dataclass(frozen=True)
class CoordinationObjective:
    """The shared objective of a coordination.

    Objectives describe intent only — they are not executable actions.
    """

    objective_id: str
    kind: CoordinationObjectiveKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.objective_id or not str(self.objective_id).strip():
            raise ValueError("CoordinationObjective.objective_id is required.")
        if not isinstance(self.kind, CoordinationObjectiveKind):
            raise ValueError(
                f"CoordinationObjective.kind is invalid: {self.kind!r}."
            )


@dataclass(frozen=True)
class CoordinationMember:
    """A single engine object participating in a coordination.

    References an engine object (by id) — members own no copies.
    """

    member_id: str
    kind: CoordinationMemberKind
    reference: str
    role: CoordinationRole = CoordinationRole.SUPPORTING
    state: CoordinationState = CoordinationState.FORMING
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.member_id or not str(self.member_id).strip():
            raise ValueError("CoordinationMember.member_id is required.")
        if not isinstance(self.kind, CoordinationMemberKind):
            raise ValueError(f"CoordinationMember.kind is invalid: {self.kind!r}.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("CoordinationMember.reference is required.")
        if not isinstance(self.role, CoordinationRole):
            raise ValueError(f"CoordinationMember.role is invalid: {self.role!r}.")
        if not isinstance(self.state, CoordinationState):
            raise ValueError(f"CoordinationMember.state is invalid: {self.state!r}.")


@dataclass(frozen=True)
class CoordinationDependency:
    """A semantic coordination relationship between two members.

    Reads "source [kind] target" — e.g., member A requires member B.
    Dependencies never schedule execution.
    """

    dependency_id: str
    source_member_id: str
    target_member_id: str
    kind: CoordinationDependencyKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.dependency_id or not str(self.dependency_id).strip():
            raise ValueError("CoordinationDependency.dependency_id is required.")
        if not self.source_member_id or not str(self.source_member_id).strip():
            raise ValueError("CoordinationDependency.source_member_id is required.")
        if not self.target_member_id or not str(self.target_member_id).strip():
            raise ValueError("CoordinationDependency.target_member_id is required.")
        if not isinstance(self.kind, CoordinationDependencyKind):
            raise ValueError(
                f"CoordinationDependency.kind is invalid: {self.kind!r}."
            )


@dataclass(frozen=True)
class CoordinationGroup:
    """The collection of members being coordinated.

    Groups own references only.
    """

    group_id: str
    members: tuple[CoordinationMember, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.group_id or not str(self.group_id).strip():
            raise ValueError("CoordinationGroup.group_id is required.")


@dataclass(frozen=True)
class CoordinationSummary:
    """Immutable, derived summary of a coordination.

    Contains only derived coordination information.
    """

    coordination_id: str = ""
    member_count: int = 0
    completed_members: int = 0
    blocked_members: int = 0
    failed_members: int = 0
    dependency_count: int = 0
    overall_state: CoordinationState = CoordinationState.FORMING
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.overall_state, CoordinationState):
            raise ValueError(
                f"CoordinationSummary.overall_state is invalid: {self.overall_state!r}."
            )
        for name in (
            "member_count",
            "completed_members",
            "blocked_members",
            "failed_members",
            "dependency_count",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"CoordinationSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class CoordinationIdentity:
    """The deterministic identity bundle for a coordination.

    ``coordination_id`` is derived from the objective id + schema version.
    Never a UUID, timestamp, runtime state, or storage id.
    """

    coordination_id: str
    objective_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Coordination:
    """A complete, immutable representation of a shared objective.

    Groups multiple engine objects (members) and models their semantic
    relationships. Coordination models relationships — it never controls them.
    """

    coordination_id: str
    objective: CoordinationObjective
    group: CoordinationGroup
    state: CoordinationState = CoordinationState.FORMING
    dependencies: tuple[CoordinationDependency, ...] = ()
    summary: CoordinationSummary = field(default_factory=CoordinationSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.coordination_id


__all__ = [
    "Coordination",
    "CoordinationDependency",
    "CoordinationDependencyKind",
    "CoordinationGroup",
    "CoordinationIdentity",
    "CoordinationMember",
    "CoordinationMemberKind",
    "CoordinationObjective",
    "CoordinationObjectiveKind",
    "CoordinationRole",
    "CoordinationState",
    "CoordinationSummary",
]
