"""Orchestration-domain models.

The Orchestration Domain models the semantic coordination of runtime
participants toward a shared outcome. An Orchestration answers one question:

  How are runtime participants semantically coordinated toward a shared outcome?

Orchestration coordinates. It never executes, never schedules, never invokes
agents, and never delivers messages — it models orchestration only. An
Orchestration references a Runtime, a Session, a Workflow, and participating
Agents and Specialists. It owns references only.

Orchestrations reference the runtime and engine domains (runtime, agent,
specialist, delegation, messaging, workflow, session, objective) but own none
of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or randomness.
Stages, states, and policies are descriptive only — they never perform work.
Terminal stages and terminal states are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class OrchestrationState(StrEnum):
    """Descriptive lifecycle state of an orchestration.

    State is descriptive only — it never performs orchestration. Terminal
    states are never regressed.
    """

    CREATED = "created"
    PREPARED = "prepared"
    ACTIVE = "active"
    WAITING = "waiting"
    REVIEWING = "reviewing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OrchestrationPolicy(StrEnum):
    """Semantic orchestration rules.

    Policies are semantic only — they never control execution.
    """

    SERIAL = "serial"
    PARALLEL = "parallel"
    CONSENSUS = "consensus"
    APPROVAL_REQUIRED = "approval_required"
    INDEPENDENT = "independent"


class OrchestrationStageKind(StrEnum):
    """Semantic coordination stage of an orchestration flow.

    Stages describe orchestration — they never perform execution.
    """

    INITIALIZED = "initialized"
    PREPARED = "prepared"
    COORDINATING = "coordinating"
    WAITING = "waiting"
    REVIEWING = "reviewing"
    COMPLETED = "completed"


class OrchestrationParticipantState(StrEnum):
    """Semantic participation state of one participant.

    Participants never execute work — this state is descriptive only.
    """

    INVITED = "invited"
    ACTIVE = "active"
    WAITING = "waiting"
    REVIEWING = "reviewing"
    COMPLETED = "completed"
    WITHDRAWN = "withdrawn"
    FAILED = "failed"


class OrchestrationResponsibilityKind(StrEnum):
    """Kind of engine object an assigned responsibility references."""

    OBJECTIVE = "objective"
    WORKFLOW = "workflow"
    DECISION = "decision"
    STRATEGY = "strategy"
    SESSION = "session"


@dataclass(frozen=True)
class OrchestrationResponsibility:
    """An assigned responsibility of a participant.

    References only — responsibilities never execute work.
    """

    responsibility_id: str
    kind: OrchestrationResponsibilityKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.responsibility_id or not str(self.responsibility_id).strip():
            raise ValueError(
                "OrchestrationResponsibility.responsibility_id is required."
            )
        if not isinstance(self.kind, OrchestrationResponsibilityKind):
            raise ValueError(
                f"OrchestrationResponsibility.kind is invalid: {self.kind!r}."
            )
        if not self.reference or not str(self.reference).strip():
            raise ValueError("OrchestrationResponsibility.reference is required.")


@dataclass(frozen=True)
class OrchestrationParticipant:
    """One runtime participant in an orchestration.

    Participants reference an Agent or Specialist and carry a role, a
    participation state, and assigned responsibilities (references only).
    Participants never execute work.
    """

    participant_id: str
    role: str = "participant"
    participation_state: OrchestrationParticipantState = (
        OrchestrationParticipantState.INVITED
    )
    responsibilities: tuple[OrchestrationResponsibility, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.participant_id or not str(self.participant_id).strip():
            raise ValueError(
                "OrchestrationParticipant.participant_id is required."
            )
        if not self.role or not str(self.role).strip():
            raise ValueError("OrchestrationParticipant.role is required.")
        if not isinstance(self.participation_state, OrchestrationParticipantState):
            raise ValueError(
                f"OrchestrationParticipant.participation_state is invalid: "
                f"{self.participation_state!r}."
            )


@dataclass(frozen=True)
class OrchestrationStage:
    """One semantic coordination stage of an orchestration flow.

    Stages describe orchestration — they never perform execution.
    """

    stage_id: str
    kind: OrchestrationStageKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.stage_id or not str(self.stage_id).strip():
            raise ValueError("OrchestrationStage.stage_id is required.")
        if not isinstance(self.kind, OrchestrationStageKind):
            raise ValueError(
                f"OrchestrationStage.kind is invalid: {self.kind!r}."
            )


@dataclass(frozen=True)
class OrchestrationTransition:
    """Immutable movement between orchestration stages.

    Records the source stage, destination stage, and rationale. Terminal
    stages are never regressed.
    """

    transition_id: str
    source_stage: str
    destination_stage: str
    rationale: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.transition_id or not str(self.transition_id).strip():
            raise ValueError("OrchestrationTransition.transition_id is required.")
        if not self.source_stage or not str(self.source_stage).strip():
            raise ValueError("OrchestrationTransition.source_stage is required.")
        if not self.destination_stage or not str(self.destination_stage).strip():
            raise ValueError(
                "OrchestrationTransition.destination_stage is required."
            )
        if self.source_stage == self.destination_stage:
            raise ValueError(
                "OrchestrationTransition.source_stage must differ from "
                "destination_stage."
            )


@dataclass(frozen=True)
class OrchestrationSummary:
    """Immutable, derived summary of an orchestration.

    Contains only derived orchestration information.
    """

    orchestration_id: str = ""
    participant_count: int = 0
    stage_count: int = 0
    current_stage: str = ""
    current_state: OrchestrationState = OrchestrationState.CREATED
    transition_count: int = 0
    policy: OrchestrationPolicy = OrchestrationPolicy.SERIAL
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.current_state, OrchestrationState):
            raise ValueError(
                f"OrchestrationSummary.current_state is invalid: {self.current_state!r}."
            )
        if not isinstance(self.policy, OrchestrationPolicy):
            raise ValueError(
                f"OrchestrationSummary.policy is invalid: {self.policy!r}."
            )
        for name in ("participant_count", "stage_count", "transition_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"OrchestrationSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class OrchestrationIdentity:
    """The deterministic identity bundle for an orchestration.

    ``orchestration_id`` is derived from the runtime id + workflow id + schema
    version. Never a UUID, timestamp, runtime state, or randomness.
    """

    orchestration_id: str
    runtime_id: str
    workflow_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Orchestration:
    """A complete, immutable representation of one coordinated runtime flow.

    References a Runtime, a Session, a Workflow, and participating Agents and
    Specialists. Orchestration coordinates — it never executes, schedules,
    invokes agents, or delivers messages.
    """

    orchestration_id: str
    runtime_id: str
    workflow_id: str
    session_id: str | None = None
    participants: tuple[OrchestrationParticipant, ...] = ()
    stages: tuple[OrchestrationStage, ...] = ()
    current_stage: str = ""
    transitions: tuple[OrchestrationTransition, ...] = ()
    state: OrchestrationState = OrchestrationState.CREATED
    policy: OrchestrationPolicy = OrchestrationPolicy.SERIAL
    summary: OrchestrationSummary = field(default_factory=OrchestrationSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.orchestration_id


__all__ = [
    "Orchestration",
    "OrchestrationIdentity",
    "OrchestrationParticipant",
    "OrchestrationParticipantState",
    "OrchestrationPolicy",
    "OrchestrationResponsibility",
    "OrchestrationResponsibilityKind",
    "OrchestrationStage",
    "OrchestrationStageKind",
    "OrchestrationState",
    "OrchestrationSummary",
    "OrchestrationTransition",
]
